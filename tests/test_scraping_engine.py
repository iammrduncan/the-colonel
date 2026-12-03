"""Offline unit tests for the Phase 04 scraping engine, git evolution miner, and KeiroLabs client."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import tarfile
import tempfile
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest import mock

from the_colonel.cli import main
from the_colonel.config import find_repo_root, get_spdx_allowlist
from the_colonel.schemas import validate_instance
from the_colonel.scraping.fetchers import (
    extract_arxiv_id,
    fetch_arxiv_source,
    fetch_hf_dataset_source,
    fetch_web_document,
    parse_hf_dataset_repo_id,
)
from the_colonel.scraping.git_evolution import (
    extract_repo_snapshot,
    mine_optimization_commits,
)
from the_colonel.scraping.hygiene import scan_file_license, scrub_secrets_and_pii
from the_colonel.scraping.keirolabs import (
    DEFAULT_KEIRO_EXTRACT_URL,
    KeiroExtractResult,
    KeiroLabsClient,
    KeiroLabsError,
    parse_keiro_extract_payload,
    resolve_keiro_extract_url,
)
from the_colonel.scraping.registry import (
    SourceSpec,
    filter_sources,
    glob_match,
    load_sources,
    matches_source_globs,
)
from the_colonel.scraping.runner import (
    ScrapeConfig,
    classify_source_route,
    run_scrape,
    summarize_routes,
)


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


class TestRegistryAndHygiene(unittest.TestCase):
    def setUp(self) -> None:
        self.root = find_repo_root()
        self.allowlist = get_spdx_allowlist(self.root)

    def test_real_sources_yaml_metadata_and_routes(self) -> None:
        sources = load_sources(repo_root=self.root)
        enabled = filter_sources(sources, enabled_only=True)
        self.assertGreaterEqual(len(enabled), 600)

        pinned = [s for s in enabled if s.commit_sha]
        with_exc = [s for s in enabled if s.exclude_globs]
        with_inc = [s for s in enabled if s.include_globs]
        self.assertGreaterEqual(len(pinned), 450)
        self.assertGreaterEqual(len(with_exc), 250)
        self.assertGreaterEqual(len(with_inc), 60)

        routes = summarize_routes(enabled)
        self.assertEqual(sum(routes.values()), len(enabled))
        self.assertGreater(routes["git"], 400)
        self.assertGreater(routes["arxiv"], 100)
        self.assertGreater(routes["web_keirolabs"], 40)
        self.assertGreater(routes["hf_dataset"], 20)
        self.assertEqual(routes["call_for_data"], 1)

        # HF Space routes to git clone, HF Dataset routes to hf_dataset
        space = filter_sources(enabled, ids=["hf-ultrascale-playbook"])[0]
        self.assertEqual(classify_source_route(space), "git")

    def test_glob_matching_rules(self) -> None:
        self.assertTrue(glob_match("kernel.cu", "**/*.cu"))
        self.assertTrue(glob_match("src/cuda/kernel.cu", "**/*.cu"))
        self.assertTrue(glob_match("src/sub/file.cu", "src/**"))
        self.assertTrue(glob_match("third_party/foo/bar.c", "third_party/"))
        self.assertTrue(glob_match("Content/intro.tex", "Content/**/*.tex"))
        self.assertTrue(glob_match("Content/ch1/sec1.tex", "Content/**/*.tex"))
        self.assertTrue(glob_match("README.md", "README.md"))
        self.assertFalse(glob_match("third_party/README.md", "README.md"))

        # Exclude always wins over include
        self.assertFalse(
            matches_source_globs(
                "_includes/nav.md",
                include_globs=("*.md",),
                exclude_globs=("_includes/**",),
            )
        )
        self.assertTrue(
            matches_source_globs(
                "chapters/01.md",
                include_globs=("*.md",),
                exclude_globs=("_includes/**",),
            )
        )

    def test_spdx_header_scanner_and_secret_scrubber(self) -> None:
        llvm_ok = scan_file_license(
            "// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception\nint main() {}\n",
            repo_spdx="Apache-2.0",
            allowlist=self.allowlist,
        )
        self.assertTrue(llvm_ok.allowed)
        self.assertEqual(llvm_ok.effective_spdx, "Apache-2.0")

        dual_ok = scan_file_license(
            "// SPDX-License-Identifier: MIT OR GPL-2.0-only\n",
            repo_spdx="MIT",
            allowlist=self.allowlist,
        )
        self.assertTrue(dual_ok.allowed)
        self.assertEqual(dual_ok.effective_spdx, "MIT")

        gpl_bad = scan_file_license(
            "// SPDX-License-Identifier: GPL-3.0-only\n",
            repo_spdx="MIT",
            allowlist=self.allowlist,
        )
        self.assertFalse(gpl_bad.allowed)

        and_bad = scan_file_license(
            "// SPDX-License-Identifier: Apache-2.0 AND GPL-2.0-only\n",
            repo_spdx="Apache-2.0",
            allowlist=self.allowlist,
        )
        self.assertFalse(and_bad.allowed)

        vendored_gpl = scan_file_license(
            "/* Licensed under the GNU General Public License v3 */\n",
            repo_spdx="Apache-2.0",
            allowlist=self.allowlist,
        )
        self.assertFalse(vendored_gpl.allowed)
        self.assertEqual(vendored_gpl.reason, "copyleft_gpl_header")

        nvidia_prop = scan_file_license(
            "// NVIDIA PROPRIETARY AND CONFIDENTIAL\n",
            repo_spdx="BSD-3-Clause",
            allowlist=self.allowlist,
        )
        self.assertFalse(nvidia_prop.allowed)

        bsd_inherited = scan_file_license(
            "// Copyright (c) 2026 Acme Corp. All rights reserved.\n__global__ void k() {}\n",
            repo_spdx="BSD-3-Clause",
            allowlist=self.allowlist,
        )
        self.assertTrue(bsd_inherited.allowed)

        dirty = (
            "key=keiro_abc1234567890abcdef1234\n"
            "gh=ghp_1234567890abcdefghijklmnop\n"
            "hf=hf_1234567890abcdefghijklmnop\n"
            "path=/home/shannon/secret/repo\n"
            "mail=dev@example.org\n"
            '{"type": "redacted_thinking", "data": "xyz"}\n'
        )
        scrub = scrub_secrets_and_pii(dirty)
        self.assertNotIn("keiro_abc1234567890", scrub.text)
        self.assertNotIn("ghp_1234567890", scrub.text)
        self.assertNotIn("hf_1234567890", scrub.text)
        self.assertNotIn("/home/shannon/", scrub.text)
        self.assertNotIn("dev@example.org", scrub.text)
        self.assertGreaterEqual(scrub.total_redactions, 5)
        self.assertTrue(scrub.closed_thinking_detected)


class TestGitEvolutionMiner(unittest.TestCase):
    def setUp(self) -> None:
        self.root = find_repo_root()
        self.allowlist = get_spdx_allowlist(self.root)

    def _build_temp_repo(self, repo_dir: Path) -> tuple[str, str]:
        repo_dir.mkdir(parents=True, exist_ok=True)
        _git(repo_dir, "init")
        (repo_dir / "src").mkdir()
        (repo_dir / "third_party").mkdir()

        (repo_dir / "src" / "gemm.cu").write_text(
            "// SPDX-License-Identifier: BSD-3-Clause\n"
            "__global__ void sgemm_naive(float* a, float* b, float* c) { c[0] = a[0] * b[0]; }\n",
            encoding="utf-8",
        )
        (repo_dir / "src" / "vendored_gpl.cu").write_text(
            "/* GNU General Public License v3 */\n__global__ void bad() {}\n",
            encoding="utf-8",
        )
        (repo_dir / "third_party" / "ignored.cu").write_text(
            "__global__ void ignored() {}\n",
            encoding="utf-8",
        )
        (repo_dir / "README.md").write_text(
            "# Demo Repo\nToken: keiro_testtoken0123456789abcdef\n",
            encoding="utf-8",
        )
        _git(repo_dir, "add", ".")
        _git(repo_dir, "commit", "-m", "Initial baseline kernel")
        c1 = _git(repo_dir, "rev-parse", "HEAD")

        (repo_dir / "src" / "gemm.cu").write_text(
            "// SPDX-License-Identifier: BSD-3-Clause\n"
            "__global__ void sgemm_tiled(float4* a, float4* b, float* c) {\n"
            "  __shared__ float tile[32][33];\n"
            "  tile[threadIdx.y][threadIdx.x] = a[0].x * b[0].x;\n"
            "  __syncthreads();\n"
            "  c[0] = tile[0][0];\n"
            "}\n",
            encoding="utf-8",
        )
        _git(repo_dir, "add", "src/gemm.cu")
        _git(
            repo_dir,
            "commit",
            "-m",
            "Optimize SGEMM with vectorized float4 loads and shared memory bank conflict padding (#42)",
        )
        c2 = _git(repo_dir, "rev-parse", "HEAD")

        (repo_dir / "README.md").write_text("# Demo Repo\nFixed typo.\n", encoding="utf-8")
        _git(repo_dir, "add", "README.md")
        _git(repo_dir, "commit", "-m", "Fix typo in README")
        return c1, c2

    def test_snapshot_and_optimization_commit_mining(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp) / "demo"
            c1, c2 = self._build_temp_repo(repo_dir)
            tip = _git(repo_dir, "rev-parse", "HEAD")

            source = SourceSpec(
                id="demo-cuda-repo",
                kind="github_repo",
                url="https://github.com/example/demo-cuda",
                spdx_license="BSD-3-Clause",
                tier="tier1_gold",
                enabled=True,
                dsls=("cuda",),
                corpus_role="production_kernels",
                training_stages=("sft_foundation", "rlvr_task_pool"),
                commit_sha=tip,
                exclude_globs=("third_party/**",),
            )

            records, quarantine = extract_repo_snapshot(
                repo_dir, source, allowlist=self.allowlist
            )
            paths = {r["provenance"]["file_path"] for r in records}
            self.assertEqual(paths, {"src/gemm.cu", "README.md"})
            self.assertEqual(len(quarantine), 1)
            self.assertEqual(quarantine[0]["reason"], "spdx_rejected")
            self.assertEqual(quarantine[0]["file_path"], "src/vendored_gpl.cu")

            for rec in records:
                self.assertEqual(
                    validate_instance(rec["provenance"], "provenance_record", repo_root=self.root),
                    [],
                )

            diffs, diff_quar = mine_optimization_commits(
                repo_dir, source, allowlist=self.allowlist
            )
            self.assertEqual(diff_quar, [])
            self.assertEqual(len(diffs), 1)
            diff_rec = diffs[0]
            self.assertEqual(diff_rec["provenance"]["commit_sha"], c2)
            self.assertEqual(diff_rec["provenance"]["parent_sha"], c1)
            self.assertEqual(
                diff_rec["provenance"]["pr_url"],
                "https://github.com/example/demo-cuda/pull/42",
            )
            self.assertEqual(
                diff_rec["provenance"]["corpus_role"],
                "optimization_evolution_diffs",
            )
            self.assertEqual(
                validate_instance(diff_rec["provenance"], "provenance_record", repo_root=self.root),
                [],
            )


class TestKeiroLabsAndFetchers(unittest.TestCase):
    def setUp(self) -> None:
        self.root = find_repo_root()
        self.allowlist = get_spdx_allowlist(self.root)

    def test_keirolabs_request_parsing_retry_and_credit_error(self) -> None:
        self.assertEqual(resolve_keiro_extract_url("https://api.keirolabs.cloud"), DEFAULT_KEIRO_EXTRACT_URL)
        client = KeiroLabsClient(
            "keiro_dummy_key_1234567890",
            mode="deep",
            backoff_seconds=0.1,
            rate_limit_rps=0.0,
        )
        req = client.build_request("https://doi.org/10.1145/3773772")
        self.assertEqual(req.full_url, DEFAULT_KEIRO_EXTRACT_URL)
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(req.headers["Authorization"], "Bearer keiro_dummy_key_1234567890")
        self.assertEqual(
            json.loads(req.data.decode("utf-8")),  # type: ignore[union-attr]
            {"url": "https://doi.org/10.1145/3773772", "mode": "deep"},
        )

        # Response shape variants
        r1 = parse_keiro_extract_payload(
            "https://example.org/p",
            {"results": [{"url": "https://example.org/final", "title": "Paper", "content": "# Hello"}]},
        )
        self.assertEqual(r1.resolved_url, "https://example.org/final")
        self.assertEqual(r1.content, "# Hello")

        r2 = parse_keiro_extract_payload("https://example.org/p", {"data": {"markdown": "MD body"}})
        self.assertEqual(r2.content, "MD body")

        with self.assertRaises(KeiroLabsError):
            parse_keiro_extract_payload("https://example.org/p", {"results": [{"content": ""}]})

        # Retry on HTTP 429 then succeed
        err_429 = urllib.error.HTTPError(
            DEFAULT_KEIRO_EXTRACT_URL, 429, "Too Many Requests", {}, io.BytesIO(b"rate limit")
        )
        ok_resp = _FakeHTTPResponse(
            json.dumps({"results": [{"content": "# Extracted Paper", "title": "Title"}]}).encode("utf-8")
        )
        with mock.patch("urllib.request.urlopen", side_effect=[err_429, ok_resp]), mock.patch("time.sleep"):
            res = client.extract("https://doi.org/10.1145/3773772")
        self.assertEqual(res.content, "# Extracted Paper")
        self.assertEqual(client.calls_made, 2)

        # Fail fast on HTTP 402 (credits exhausted)
        err_402 = urllib.error.HTTPError(
            DEFAULT_KEIRO_EXTRACT_URL, 402, "Payment Required", {}, io.BytesIO(b"no credits")
        )
        with mock.patch("urllib.request.urlopen", side_effect=[err_402]) as m_open:
            with self.assertRaises(KeiroLabsError) as ctx:
                client.extract("https://doi.org/10.1145/3773772")
            self.assertEqual(ctx.exception.status_code, 402)
            self.assertFalse(ctx.exception.retryable)
            self.assertEqual(m_open.call_count, 1)

    def test_arxiv_latex_and_keirolabs_fallback(self) -> None:
        self.assertEqual(extract_arxiv_id("https://arxiv.org/abs/2501.12345v2"), "2501.12345v2")
        self.assertEqual(parse_hf_dataset_repo_id("https://huggingface.co/datasets/org/ds"), ("dataset", "org/ds"))

        src = SourceSpec(
            id="paper-demo-arxiv",
            kind="arxiv_paper",
            url="https://arxiv.org/abs/2501.12345",
            spdx_license="CC-BY-4.0",
            tier="tier4_literature",
            enabled=True,
            dsls=("cuda",),
            corpus_role="hw_architecture_theory",
        )

        # Build in-memory tar.gz with main.tex
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tf:
            tex_bytes = b"\\section{Warp Specialization}\nFast TMA kernel.\n"
            info = tarfile.TarInfo("main.tex")
            info.size = len(tex_bytes)
            tf.addfile(info, io.BytesIO(tex_bytes))

        with mock.patch(
            "the_colonel.scraping.fetchers._http_get_bytes",
            return_value=(buf.getvalue(), "application/x-gzip", "https://export.arxiv.org/e-print/2501.12345"),
        ):
            recs, quar = fetch_arxiv_source(src, allowlist=self.allowlist)
        self.assertEqual(quar, [])
        self.assertEqual(len(recs), 1)
        self.assertIn("Warp Specialization", recs[0]["content"])
        self.assertEqual(
            validate_instance(recs[0]["provenance"], "provenance_record", repo_root=self.root),
            [],
        )

        # Fallback to KeiroLabs when direct e-print fails
        fake_keiro = mock.MagicMock(spec=KeiroLabsClient)
        fake_keiro.extract.return_value = KeiroExtractResult(
            url="https://arxiv.org/html/2501.12345",
            resolved_url="https://arxiv.org/html/2501.12345",
            title="Warp Spec",
            content="# Warp Specialization\nMarkdown fallback.",
        )
        with mock.patch(
            "the_colonel.scraping.fetchers._http_get_bytes",
            side_effect=urllib.error.URLError("blocked"),
        ):
            recs2, quar2 = fetch_arxiv_source(
                src, doc_backend="auto", keiro_client=fake_keiro, allowlist=self.allowlist
            )
        self.assertEqual(quar2, [])
        self.assertEqual(len(recs2), 1)
        self.assertEqual(recs2[0]["metadata"]["fetcher"], "keirolabs")

    def test_web_doi_via_keirolabs_zip_and_hf_fetchers(self) -> None:
        doi_src = SourceSpec(
            id="paper-mooncake-tos",
            kind="open_access_paper",
            url="https://doi.org/10.1145/3773772",
            spdx_license="CC-BY-4.0",
            tier="tier4_literature",
            enabled=True,
            dsls=("vllm",),
            corpus_role="serving_and_quantization",
        )
        fake_keiro = mock.MagicMock(spec=KeiroLabsClient)
        fake_keiro.extract.return_value = KeiroExtractResult(
            url="https://dl.acm.org/doi/10.1145/3773772",
            resolved_url="https://dl.acm.org/doi/10.1145/3773772",
            title="Mooncake",
            content="# Mooncake Disaggregated KV-Cache\nArchitecture details.",
        )
        with mock.patch(
            "the_colonel.scraping.fetchers.resolve_openalex_oa_url",
            return_value="https://dl.acm.org/doi/pdf/10.1145/3773772",
        ):
            recs, quar = fetch_web_document(
                doi_src, doc_backend="auto", keiro_client=fake_keiro, allowlist=self.allowlist
            )
        self.assertEqual(quar, [])
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["title"], "Mooncake")
        fake_keiro.extract.assert_called_once_with("https://dl.acm.org/doi/pdf/10.1145/3773772")

        # Static ISA XML zip archive
        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w") as zf:
            zf.writestr("rdna4/isa.xml", "<isa><op>v_wmma_f32_16x16x16_f16</op></isa>")
        zip_src = SourceSpec(
            id="amd-gpu-mr-isa-xml",
            kind="isa_or_hw_spec",
            url="https://gpuopen.com/download/AMD_GPU_MR_ISA_XML.zip",
            spdx_license="MIT",
            tier="tier4_literature",
            enabled=True,
            dsls=("hip",),
            corpus_role="hw_architecture_theory",
        )
        with mock.patch(
            "the_colonel.scraping.fetchers._http_get_bytes",
            return_value=(zip_buf.getvalue(), "application/zip", zip_src.url),
        ):
            z_recs, z_quar = fetch_web_document(zip_src, allowlist=self.allowlist)
        self.assertEqual(z_quar, [])
        self.assertEqual(len(z_recs), 1)
        self.assertIn("v_wmma_f32_16x16x16_f16", z_recs[0]["content"])

        # HF Datasets Server reader
        hf_src = SourceSpec(
            id="hf-demo-kernels",
            kind="hf_dataset",
            url="https://huggingface.co/datasets/acme/demo-kernels",
            spdx_license="Apache-2.0",
            tier="tier2_community",
            enabled=True,
            dsls=("triton",),
            corpus_role="production_kernels",
            commit_sha="a" * 40,
        )
        splits_json = json.dumps({"splits": [{"config": "default", "split": "train"}]}).encode("utf-8")
        rows_json = json.dumps(
            {"rows": [{"row_idx": 0, "row": {"prompt": "Write softmax", "code": "@triton.jit\ndef k(): pass"}}]}
        ).encode("utf-8")
        with mock.patch(
            "the_colonel.scraping.fetchers._http_get_bytes",
            side_effect=[
                (splits_json, "application/json", "https://datasets-server.huggingface.co/splits"),
                (rows_json, "application/json", "https://datasets-server.huggingface.co/rows"),
            ],
        ):
            hf_recs, hf_quar = fetch_hf_dataset_source(hf_src, max_rows=10, allowlist=self.allowlist)
        self.assertEqual(hf_quar, [])
        self.assertEqual(len(hf_recs), 1)
        self.assertEqual(
            validate_instance(hf_recs[0]["provenance"], "provenance_record", repo_root=self.root),
            [],
        )


class TestRunnerAndCLI(unittest.TestCase):
    def setUp(self) -> None:
        self.root = find_repo_root()
        self.allowlist = get_spdx_allowlist(self.root)

    def test_resumable_runner_checkpoint_and_cli_filters(self) -> None:
        doi_src = SourceSpec(
            id="paper-demo-doi",
            kind="open_access_paper",
            url="https://doi.org/10.1145/1234567",
            spdx_license="CC-BY-4.0",
            tier="tier4_literature",
            enabled=True,
            dsls=("cuda",),
            corpus_role="hw_architecture_theory",
        )
        fake_keiro = KeiroLabsClient("keiro_dummy_key_1234567890", rate_limit_rps=0.0)
        ok_resp = _FakeHTTPResponse(
            json.dumps(
                {"results": [{"url": doi_src.url, "title": "Demo", "content": "# GPU Memory Hierarchy\nBody."}]}
            ).encode("utf-8")
        )

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "raw"
            cfg = ScrapeConfig(
                output_dir=out_dir,
                doc_backend="keirolabs",
                resolve_doi_oa=False,
                resume=True,
                workers=1,
            )
            with mock.patch("urllib.request.urlopen", return_value=ok_resp):
                summary1 = run_scrape(
                    [doi_src], cfg, repo_root=self.root, allowlist=self.allowlist, keiro_client=fake_keiro
                )
            self.assertEqual(summary1["completed"], 1)
            self.assertEqual(summary1["failed"], 0)
            self.assertEqual(summary1["keiro_calls_made"], 1)
            self.assertTrue((out_dir / "manifests" / "paper-demo-doi.jsonl").is_file())
            self.assertTrue((out_dir / "state" / "scrape_checkpoint.json").is_file())

            # Second run with resume=True skips already-completed source with 0 API calls
            fake_keiro_2 = KeiroLabsClient("keiro_dummy_key_1234567890", rate_limit_rps=0.0)
            summary2 = run_scrape(
                [doi_src], cfg, repo_root=self.root, allowlist=self.allowlist, keiro_client=fake_keiro_2
            )
            self.assertEqual(summary2["skipped"], 1)
            self.assertEqual(summary2["keiro_calls_made"], 0)

        # CLI dry-run with --id filter and doctor showing KEIRO_API_KEY
        buf_out, buf_err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
            rc = main(["scrape", "--dry-run", "--id", "flash-attention,paper-mooncake-tos"])
        self.assertEqual(rc, 0, msg=buf_err.getvalue())
        self.assertIn("2 enabled source(s)", buf_out.getvalue())
        self.assertIn("KeiroLabs (BrowserFoundry):", buf_out.getvalue())

        doc_out = io.StringIO()
        with contextlib.redirect_stdout(doc_out):
            rc_doc = main(["doctor"])
        self.assertEqual(rc_doc, 0)
        self.assertIn("KEIRO_API_KEY", doc_out.getvalue())


if __name__ == "__main__":
    unittest.main()
