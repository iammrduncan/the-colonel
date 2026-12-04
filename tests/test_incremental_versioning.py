"""Offline unit tests for incremental versioned scraping and incremental data prep."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from the_colonel.cli import main
from the_colonel.config import find_repo_root, get_spdx_allowlist
from the_colonel.data_prep.incremental import (
    PrepConfig,
    compute_minhash_signature,
    minhash_jaccard,
    run_incremental_prep,
)
from the_colonel.scraping.git_evolution import mine_github_prs_and_issues
from the_colonel.scraping.keirolabs import KeiroLabsClient
from the_colonel.scraping.registry import SourceSpec
from the_colonel.scraping.runner import ScrapeConfig, run_scrape
from the_colonel.scraping.versions import ScrapeVersionStore


def _git(repo: Path, *args: str) -> str:
    env = dict(os.environ)
    env.update(
        {
            "GIT_AUTHOR_NAME": "Colonel Tester",
            "GIT_AUTHOR_EMAIL": "tester@example.com",
            "GIT_COMMITTER_NAME": "Colonel Tester",
            "GIT_COMMITTER_EMAIL": "tester@example.com",
            "GIT_TERMINAL_PROMPT": "0",
        }
    )
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )
    return proc.stdout.decode("utf-8").strip()


class _FakeHTTPResponse:
    def __init__(self, body: bytes, *, status: int = 200, content_type: str = "application/json", url: str = "") -> None:
        self._body = body
        self.status = status
        self.headers = {"Content-Type": content_type}
        self._url = url

    def read(self, n: int = -1) -> bytes:
        return self._body if n < 0 else self._body[:n]

    def geturl(self) -> str:
        return self._url

    def __enter__(self) -> _FakeHTTPResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None


class TestIncrementalScrapingAndPrep(unittest.TestCase):
    def setUp(self) -> None:
        self.root = find_repo_root()
        self.allowlist = get_spdx_allowlist(self.root)

    def _init_git_repo_v1(self, repo_dir: Path) -> str:
        repo_dir.mkdir(parents=True, exist_ok=True)
        _git(repo_dir, "init")
        (repo_dir / "src").mkdir()
        (repo_dir / "src" / "gemm.cu").write_text(
            "// SPDX-License-Identifier: BSD-3-Clause\n"
            "__global__ void sgemm_v1(const float* a, const float* b, float* c, int n) {\n"
            "  int idx = blockIdx.x * blockDim.x + threadIdx.x;\n"
            "  if (idx < n) c[idx] = a[idx] * b[idx];\n"
            "}\n",
            encoding="utf-8",
        )
        (repo_dir / "src" / "unchanged.cu").write_text(
            "// SPDX-License-Identifier: BSD-3-Clause\n"
            "__global__ void rmsnorm_kernel(const float* x, const float* w, float* y, int d) {\n"
            "  float acc = 0.0f;\n"
            "  for (int i = threadIdx.x; i < d; i += blockDim.x) acc += x[i] * x[i];\n"
            "  y[threadIdx.x] = acc * w[threadIdx.x];\n"
            "}\n",
            encoding="utf-8",
        )
        (repo_dir / "src" / "obsolete.cu").write_text(
            "// SPDX-License-Identifier: BSD-3-Clause\n"
            "__global__ void old_softmax_kernel(float* x, int n) {\n"
            "  int i = threadIdx.x;\n"
            "  if (i < n) x[i] = expf(x[i]);\n"
            "}\n",
            encoding="utf-8",
        )
        (repo_dir / "README.md").write_text(
            "# Demo Kernel Suite\nCUDA kernels for Blackwell and Hopper GPUs.\n",
            encoding="utf-8",
        )
        _git(repo_dir, "add", ".")
        _git(repo_dir, "commit", "-m", "Initial baseline kernels")
        return _git(repo_dir, "rev-parse", "HEAD")

    def _advance_git_repo_v2(self, repo_dir: Path) -> str:
        (repo_dir / "src" / "gemm.cu").write_text(
            "// SPDX-License-Identifier: BSD-3-Clause\n"
            "__global__ void sgemm_tma_v2(const float4* a, const float4* b, float* c, int n) {\n"
            "  __shared__ float smem[32][33];\n"
            "  int idx = blockIdx.x * blockDim.x + threadIdx.x;\n"
            "  smem[threadIdx.y][threadIdx.x] = (idx < n) ? a[idx].x * b[idx].x : 0.0f;\n"
            "  __syncthreads();\n"
            "  if (idx < n) c[idx] = smem[threadIdx.y][threadIdx.x];\n"
            "}\n",
            encoding="utf-8",
        )
        (repo_dir / "src" / "new_flash_attn.cu").write_text(
            "// SPDX-License-Identifier: BSD-3-Clause\n"
            "__global__ void flash_attn_sm121(const float* q, const float* k, const float* v, float* o) {\n"
            "  __shared__ float tile_q[64];\n"
            "  tile_q[threadIdx.x] = q[threadIdx.x] * k[threadIdx.x];\n"
            "  __syncthreads();\n"
            "  o[threadIdx.x] = tile_q[threadIdx.x] + v[threadIdx.x];\n"
            "}\n",
            encoding="utf-8",
        )
        (repo_dir / "src" / "obsolete.cu").unlink()
        _git(repo_dir, "add", "-A")
        _git(
            repo_dir,
            "commit",
            "-m",
            "Optimize warp-specialized TMA GEMM shared memory bank conflicts (#77)",
        )
        return _git(repo_dir, "rev-parse", "HEAD")

    def test_incremental_git_delta_and_end_to_end_incremental_prep(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            raw_dir = tmp_path / "raw"
            curated_dir = tmp_path / "curated"
            bench_dir = tmp_path / "benchmarks"
            bench_dir.mkdir()
            (bench_dir / "KernelBench.py").write_text(
                "def kernelbench_leaked_attention_reference_impl(q, k, v, scale_val, mask_tensor):\n"
                "    scores = torch.matmul(q, k.transpose(-2, -1)) * scale_val\n"
                "    probs = torch.softmax(scores + mask_tensor, dim=-1)\n"
                "    return torch.matmul(probs, v)\n",
                encoding="utf-8",
            )

            # Create local git repo directly inside _git_cache so clone_or_fetch_repo works offline
            repo_dir = raw_dir / "_git_cache" / "demo-cuda"
            c1 = self._init_git_repo_v1(repo_dir)

            src_v1 = SourceSpec(
                id="demo-cuda",
                kind="github_repo",
                url="https://github.com/example/demo-cuda",
                spdx_license="BSD-3-Clause",
                tier="tier1_gold",
                enabled=True,
                dsls=("cuda",),
                corpus_role="production_kernels",
                training_stages=("sft_foundation", "rlvr_task_pool"),
                commit_sha=c1,
            )

            # Run 1: initial full capture (gen 1)
            s1 = run_scrape(
                [src_v1],
                ScrapeConfig(output_dir=raw_dir, incremental=True, workers=1, run_id="run-v1"),
                repo_root=self.root,
                allowlist=self.allowlist,
            )
            self.assertEqual(s1["completed"], 1)
            self.assertEqual(s1["unchanged"], 0)
            self.assertEqual(s1["total_captured_records"], 4)

            # Run 2: same commit -> 100% unchanged, 0 delta records!
            s2 = run_scrape(
                [src_v1],
                ScrapeConfig(output_dir=raw_dir, incremental=True, workers=1, run_id="run-v2-noop"),
                repo_root=self.root,
                allowlist=self.allowlist,
            )
            self.assertEqual(s2["completed"], 0)
            self.assertEqual(s2["unchanged"], 1)
            self.assertEqual(s2["total_captured_records"], 0)
            self.assertEqual(s2["delta_index_path"], "")

            # Prep Run 1: processes run-v1 delta only
            p1 = run_incremental_prep(
                PrepConfig(
                    input_dir=raw_dir,
                    output_dir=curated_dir,
                    benchmark_dir=bench_dir,
                    incremental=True,
                    prep_run_id="prep-v1",
                ),
                repo_root=self.root,
                allowlist=self.allowlist,
            )
            self.assertEqual(p1["inputs_scanned"], 1)
            self.assertEqual(p1["inputs_skipped"], 0)
            self.assertEqual(p1["kept"], 4)
            self.assertTrue(p1["decontamination_verified"])

            # Prep Run 2 (no new scraper deltas) -> skips input file completely!
            p2 = run_incremental_prep(
                PrepConfig(
                    input_dir=raw_dir,
                    output_dir=curated_dir,
                    benchmark_dir=bench_dir,
                    incremental=True,
                    prep_run_id="prep-v2-noop",
                ),
                repo_root=self.root,
                allowlist=self.allowlist,
            )
            self.assertEqual(p2["inputs_scanned"], 0)
            self.assertEqual(p2["inputs_skipped"], 1)
            self.assertEqual(p2["records_evaluated"], 0)
            self.assertEqual(p2["kept"], 0)

            # Advance upstream repo to c2 (modify gemm.cu, add new_flash_attn.cu, delete obsolete.cu)
            c2 = self._advance_git_repo_v2(repo_dir)
            src_v2 = SourceSpec(
                id="demo-cuda",
                kind="github_repo",
                url="https://github.com/example/demo-cuda",
                spdx_license="BSD-3-Clause",
                tier="tier1_gold",
                enabled=True,
                dsls=("cuda",),
                corpus_role="production_kernels",
                training_stages=("sft_foundation", "rlvr_task_pool"),
                commit_sha=c2,
            )

            # Run 3: captures STRICTLY delta between c1 and c2 (2 changed/added files + 1 diff + 1 tombstone)
            s3 = run_scrape(
                [src_v2],
                ScrapeConfig(output_dir=raw_dir, incremental=True, workers=1, run_id="run-v3-delta"),
                repo_root=self.root,
                allowlist=self.allowlist,
            )
            self.assertEqual(s3["completed"], 1)
            self.assertEqual(s3["total_captured_records"], 3)  # gemm.cu (mod), new_flash_attn.cu (add), diff c2
            self.assertEqual(s3["total_diffs_captured"], 1)
            self.assertEqual(s3["total_tombstones"], 1)

            delta3_path = raw_dir / "deltas" / "run-v3-delta" / "demo-cuda.delta.jsonl"
            delta3_rows = [json.loads(line) for line in delta3_path.read_text(encoding="utf-8").splitlines()]
            snap_files_v3 = {
                r["provenance"]["file_path"]: r["change_type"]
                for r in delta3_rows
                if r["record_kind"] == "snapshot_file"
            }
            self.assertEqual(
                snap_files_v3,
                {"src/gemm.cu": "modified", "src/new_flash_attn.cu": "added"},
            )
            # Unchanged files must NOT appear in v3 delta!
            self.assertNotIn("src/unchanged.cu", snap_files_v3)
            self.assertNotIn("README.md", snap_files_v3)

            tombstones_v3 = [r for r in delta3_rows if r["record_kind"] == "tombstone"]
            self.assertEqual(len(tombstones_v3), 1)
            self.assertEqual(tombstones_v3[0]["file_path"], "src/obsolete.cu")

            # Also inject a synthetic extra delta containing: exact dup, MinHash near-dup, syntax error, and leaked KernelBench item!
            extra_delta = raw_dir / "deltas" / "run-v3-delta" / "extra-quality-tests.delta.jsonl"
            v1_unchanged_text = (repo_dir / "src" / "unchanged.cu").read_text(encoding="utf-8")
            long_clean = " ".join(f"tok_{i}" for i in range(60))
            long_near_dup = " ".join(f"tok_{i}" for i in range(58)) + " tok_extra_a tok_extra_b"
            sig_a = compute_minhash_signature(long_clean)
            sig_b = compute_minhash_signature(long_near_dup)
            assert sig_a is not None and sig_b is not None
            self.assertGreaterEqual(minhash_jaccard(sig_a, sig_b), 0.85)

            def _mk_rec(rid: str, logical: str, fp: str, body: str) -> dict[str, object]:
                return {
                    "record_kind": "snapshot_file",
                    "logical_id": logical,
                    "change_type": "added",
                    "source_id": "extra-src",
                    "training_stages": ["sft_foundation"],
                    "dsls": ["python"],
                    "content": body,
                    "provenance": {
                        "record_id": rid,
                        "source_type": "github_repo",
                        "source_uri": f"https://github.com/example/extra/blob/{c2}/{fp}",
                        "repo": "example/extra",
                        "commit_sha": c2,
                        "file_path": fp,
                        "spdx_license": "MIT",
                        "source_tier": "tier2_community",
                        "collected_at": "2026-12-04T01:30:00Z",
                        "content_sha256": "a" * 64,
                        "decontaminated": False,
                    },
                }

            extra_rows = [
                _mk_rec("extra:exactdup", "extra:file:exactdup.cu", "exactdup.cu", v1_unchanged_text),
                _mk_rec("extra:badsyntax", "extra:file:broken.py", "broken.py", "def broken(:\n    pass\n"),
                _mk_rec(
                    "extra:leaked",
                    "extra:file:leaked.py",
                    "leaked.py",
                    "def kernelbench_leaked_attention_reference_impl(q, k, v, scale_val, mask_tensor):\n"
                    "    scores = torch.matmul(q, k.transpose(-2, -1)) * scale_val\n"
                    "    probs = torch.softmax(scores + mask_tensor, dim=-1)\n"
                    "    return torch.matmul(probs, v)\n",
                ),
                _mk_rec("extra:base_long", "extra:file:base_long.md", "base_long.md", long_clean),
                _mk_rec("extra:near_dup", "extra:file:near_dup.md", "near_dup.md", long_near_dup),
            ]
            extra_delta.write_text(
                "\n".join(json.dumps(r) for r in extra_rows) + "\n",
                encoding="utf-8",
            )

            # Prep Run 3: skips run-v1, scans ONLY run-v3-delta!
            p3 = run_incremental_prep(
                PrepConfig(
                    input_dir=raw_dir,
                    output_dir=curated_dir,
                    benchmark_dir=bench_dir,
                    incremental=True,
                    prep_run_id="prep-v3",
                ),
                repo_root=self.root,
                allowlist=self.allowlist,
            )
            self.assertEqual(p3["inputs_skipped"], 1)  # run-v1 skipped!
            self.assertEqual(p3["inputs_scanned"], 2)  # demo-cuda + extra-quality-tests deltas
            self.assertEqual(p3["superseded"], 1)  # gemm.cu modified
            self.assertEqual(p3["tombstoned"], 1)  # obsolete.cu deleted
            self.assertEqual(p3["dropped_exact_dup"], 1)  # matched v1 unchanged.cu in SQLite!
            self.assertEqual(p3["dropped_syntax"], 1)  # broken.py
            self.assertEqual(p3["dropped_contaminated"], 1)  # KernelBench leak
            self.assertEqual(p3["dropped_minhash_dup"], 1)  # near_dup matched base_long via LSH!
            self.assertEqual(p3["kept"], 4)  # gemm.cu v2 + new_flash_attn.cu + diff c2 + base_long.md
            self.assertEqual(p3["split_counts"]["sft_traces"], 1)
            self.assertTrue((curated_dir / "deltas" / "prep-v3" / "tombstones.jsonl").is_file())

            # CLI integration check for `colonel prep --run` (no-op incremental pass)
            buf_out, buf_err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
                rc = main(
                    [
                        "prep",
                        "--run",
                        "--input-dir",
                        str(raw_dir),
                        "--output-dir",
                        str(curated_dir),
                        "--benchmark-dir",
                        str(bench_dir),
                    ]
                )
            self.assertEqual(rc, 0, msg=buf_err.getvalue())
            self.assertIn("INCREMENTAL", buf_out.getvalue())
            self.assertIn("skipped_unchanged=3", buf_out.getvalue())

    def test_incremental_prs_issues_keirolabs_docs_and_hf_offsets(self) -> None:
        # 1. Incremental GitHub PR & issue mining with ?since= cursor
        repo_src = SourceSpec(
            id="demo-gh-prs",
            kind="github_repo",
            url="https://github.com/example/demo-cuda",
            spdx_license="Apache-2.0",
            tier="tier1_gold",
            enabled=True,
            dsls=("cuda",),
            corpus_role="production_kernels",
            commit_sha="b" * 40,
        )
        batch1 = [
            {
                "number": 10,
                "title": "Optimize fused FlashAttention kernel",
                "body": "Achieves 1.8x speedup on H100.",
                "state": "closed",
                "updated_at": "2026-12-01T10:00:00Z",
                "labels": [{"name": "perf"}],
                "pull_request": {"url": "https://api.github.com/repos/example/demo-cuda/pulls/10"},
                "html_url": "https://github.com/example/demo-cuda/pull/10",
            },
            {
                "number": 11,
                "title": "Triton warp occupancy issue",
                "body": "Register spill lowers occupancy on sm_90a.",
                "state": "open",
                "updated_at": "2026-12-02T10:00:00Z",
                "labels": [{"name": "kernel"}],
                "html_url": "https://github.com/example/demo-cuda/issues/11",
            },
        ]
        with mock.patch(
            "urllib.request.urlopen",
            return_value=_FakeHTTPResponse(json.dumps(batch1).encode("utf-8")),
        ):
            recs1, quar1, tracked1, cursor1 = mine_github_prs_and_issues(
                repo_src, allowlist=self.allowlist
            )
        self.assertEqual(quar1, [])
        self.assertEqual(len(recs1), 2)
        self.assertEqual(cursor1, "2026-12-02T10:00:00Z")

        # Run 2 passes since_iso=cursor1; PR #10 unchanged (skipped), Issue #11 updated, PR #12 new!
        seen_map = {(t, n): (u, d) for t, n, u, d in tracked1}
        batch2 = [
            batch1[0],  # exact same PR #10 -> must be skipped
            {
                **batch1[1],
                "body": "Register spill fixed by limiting maxrregcount=64 (+22% speedup).",
                "updated_at": "2026-12-03T12:00:00Z",
            },
            {
                "number": 12,
                "title": "Add NVFP4 block-scaled GEMM kernel",
                "body": "2.4x faster on DGX Spark GB10.",
                "state": "open",
                "updated_at": "2026-12-03T15:00:00Z",
                "labels": [{"name": "cuda"}],
                "pull_request": {"url": "https://api.github.com/repos/example/demo-cuda/pulls/12"},
                "html_url": "https://github.com/example/demo-cuda/pull/12",
            },
        ]
        captured_urls: list[str] = []

        def _fake_open(req: object, timeout: int = 30) -> _FakeHTTPResponse:
            captured_urls.append(str(getattr(req, "full_url", "")))
            return _FakeHTTPResponse(json.dumps(batch2).encode("utf-8"))

        with mock.patch("urllib.request.urlopen", side_effect=_fake_open):
            recs2, quar2, _tracked2, cursor2 = mine_github_prs_and_issues(
                repo_src, since_iso=cursor1, seen_items=seen_map, allowlist=self.allowlist
            )
        self.assertEqual(quar2, [])
        self.assertIn("since=2026-12-02T10%3A00%3A00Z", captured_urls[0])
        self.assertEqual(cursor2, "2026-12-03T15:00:00Z")
        by_num = {r["item_number"]: r["change_type"] for r in recs2}
        self.assertEqual(by_num, {11: "modified", 12: "added"})

        # 2. Incremental KeiroLabs web doc: 0 calls when unchanged, re-extract only on change!
        doi_src = SourceSpec(
            id="paper-versioned-doc",
            kind="open_access_paper",
            url="https://doi.org/10.1145/9999999",
            spdx_license="CC-BY-4.0",
            tier="tier4_literature",
            enabled=True,
            dsls=("cuda",),
            corpus_role="hw_architecture_theory",
        )
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "raw"
            client1 = KeiroLabsClient("keiro_test_1234567890", rate_limit_rps=0.0)
            resp_v1 = _FakeHTTPResponse(
                json.dumps({"results": [{"url": doi_src.url, "title": "V1", "content": "# V1 Paper"}]}).encode("utf-8")
            )
            with mock.patch("urllib.request.urlopen", return_value=resp_v1):
                r1 = run_scrape(
                    [doi_src],
                    ScrapeConfig(
                        output_dir=out_dir,
                        doc_backend="keirolabs",
                        resolve_doi_oa=False,
                        incremental=True,
                        workers=1,
                        run_id="doc-v1",
                    ),
                    repo_root=self.root,
                    allowlist=self.allowlist,
                    keiro_client=client1,
                )
            self.assertEqual(r1["completed"], 1)
            self.assertEqual(r1["keiro_calls_made"], 1)

            # Re-run without --refresh-docs -> unchanged, 0 KeiroLabs calls!
            client2 = KeiroLabsClient("keiro_test_1234567890", rate_limit_rps=0.0)
            r2 = run_scrape(
                [doi_src],
                ScrapeConfig(
                    output_dir=out_dir,
                    doc_backend="keirolabs",
                    resolve_doi_oa=False,
                    incremental=True,
                    refresh_docs=False,
                    workers=1,
                    run_id="doc-v2-skip",
                ),
                repo_root=self.root,
                allowlist=self.allowlist,
                keiro_client=client2,
            )
            self.assertEqual(r2["unchanged"], 1)
            self.assertEqual(r2["keiro_calls_made"], 0)

            # Re-run with --refresh-docs when HEAD probe says 304 Not Modified -> 0 KeiroLabs calls!
            client3 = KeiroLabsClient("keiro_test_1234567890", rate_limit_rps=0.0)
            with mock.patch(
                "the_colonel.scraping.runner.probe_http_version",
                return_value={"probed": True, "not_modified": True, "etag": '"v1"', "last_modified": ""},
            ):
                r3 = run_scrape(
                    [doi_src],
                    ScrapeConfig(
                        output_dir=out_dir,
                        doc_backend="keirolabs",
                        resolve_doi_oa=False,
                        incremental=True,
                        refresh_docs=True,
                        workers=1,
                        run_id="doc-v3-304",
                    ),
                    repo_root=self.root,
                    allowlist=self.allowlist,
                    keiro_client=client3,
                )
            self.assertEqual(r3["unchanged"], 1)
            self.assertEqual(r3["keiro_calls_made"], 0)

            # Re-run with --refresh-docs when content actually changed -> emits gen=2 modified delta!
            client4 = KeiroLabsClient("keiro_test_1234567890", rate_limit_rps=0.0)
            resp_v2 = _FakeHTTPResponse(
                json.dumps({"results": [{"url": doi_src.url, "title": "V2", "content": "# V2 Updated Paper"}]}).encode("utf-8")
            )
            with (
                mock.patch(
                    "the_colonel.scraping.runner.probe_http_version",
                    return_value={"probed": True, "not_modified": False, "etag": '"v2"', "last_modified": ""},
                ),
                mock.patch("urllib.request.urlopen", return_value=resp_v2),
            ):
                r4 = run_scrape(
                    [doi_src],
                    ScrapeConfig(
                        output_dir=out_dir,
                        doc_backend="keirolabs",
                        resolve_doi_oa=False,
                        incremental=True,
                        refresh_docs=True,
                        workers=1,
                        run_id="doc-v4-updated",
                    ),
                    repo_root=self.root,
                    allowlist=self.allowlist,
                    keiro_client=client4,
                )
            self.assertEqual(r4["completed"], 1)
            self.assertEqual(r4["keiro_calls_made"], 1)
            self.assertEqual(r4["outcomes"][0]["generation"], 2)

            # 3. Incremental HF dataset row tailing
            hf_src = SourceSpec(
                id="hf-tail-demo",
                kind="hf_dataset",
                url="https://huggingface.co/datasets/acme/tail-demo",
                spdx_license="Apache-2.0",
                tier="tier2_community",
                enabled=True,
                dsls=("triton",),
                corpus_role="production_kernels",
                commit_sha="c" * 40,
            )
            splits_b = json.dumps({"splits": [{"config": "default", "split": "train"}]}).encode("utf-8")
            rows_b1 = json.dumps(
                {
                    "rows": [
                        {"row_idx": 0, "row": {"code": "k0"}},
                        {"row_idx": 1, "row": {"code": "k1"}},
                    ]
                }
            ).encode("utf-8")
            rows_b2 = json.dumps(
                {
                    "rows": [
                        {"row_idx": 2, "row": {"code": "k2"}},
                    ]
                }
            ).encode("utf-8")
            hf_urls: list[str] = []

            def _hf_get(url: str, **kwargs: object) -> tuple[bytes, str, str]:
                hf_urls.append(url)
                if "/splits?" in url:
                    return splits_b, "application/json", url
                if "offset=0" in url:
                    return rows_b1, "application/json", url
                return rows_b2, "application/json", url

            with mock.patch("the_colonel.scraping.fetchers._http_get_bytes", side_effect=_hf_get):
                hf_r1 = run_scrape(
                    [hf_src],
                    ScrapeConfig(
                        output_dir=out_dir,
                        incremental=True,
                        max_hf_rows=2,
                        workers=1,
                        run_id="hf-v1",
                    ),
                    repo_root=self.root,
                    allowlist=self.allowlist,
                )
                hf_r2 = run_scrape(
                    [hf_src],
                    ScrapeConfig(
                        output_dir=out_dir,
                        incremental=True,
                        track_latest=True,
                        max_hf_rows=2,
                        workers=1,
                        run_id="hf-v2",
                    ),
                    repo_root=self.root,
                    allowlist=self.allowlist,
                )
            self.assertEqual(hf_r1["total_captured_records"], 2)
            self.assertEqual(hf_r2["total_captured_records"], 1)
            self.assertTrue(any("offset=2" in u for u in hf_urls))

            with ScrapeVersionStore(out_dir / "state" / "scrape_versions.sqlite") as store:
                st = store.get_source_state("hf-tail-demo")
                assert st is not None
                self.assertEqual(st.get_hf_watermarks(), {"default/train": 3})


if __name__ == "__main__":
    unittest.main()
