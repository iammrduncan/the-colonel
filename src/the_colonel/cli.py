"""Command-line interface for ``colonel`` / ``python3 -m the_colonel``."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import sys
from collections.abc import Sequence
from pathlib import Path

from the_colonel import __version__
from the_colonel.benchmarks.compare import load_benchmark_result, render_comparison_markdown
from the_colonel.config import find_repo_root, get_spdx_allowlist, load_yaml, validate_all_configs
from the_colonel.data_prep.incremental import PrepConfig, run_incremental_prep
from the_colonel.data_prep.pipeline import (
    format_pipeline_plan,
    load_pipeline_plan,
    validate_pipeline_plan,
)
from the_colonel.eval.gate import (
    evaluate_regression_gate,
    format_gate_report,
    load_eval_suite_config,
)
from the_colonel.phases import format_phases_table, load_phases
from the_colonel.publishing.cards import render_model_card
from the_colonel.publishing.osaid import audit_osaid_readiness, format_osaid_audit
from the_colonel.schemas import validate_all_schemas, validate_json_file
from the_colonel.scraping.call_for_data import ingest_file
from the_colonel.scraping.keirolabs import resolve_keiro_api_key
from the_colonel.scraping.registry import audit_sources, filter_sources, load_sources
from the_colonel.scraping.runner import (
    ScrapeConfig,
    classify_source_route,
    run_scrape,
    summarize_routes,
)
from the_colonel.skills import validate_skills_dir
from the_colonel.training.recipes import (
    estimate_gpu_requirements,
    format_training_summary,
    validate_training_recipe,
)


def _cmd_status(args: argparse.Namespace) -> int:
    root = find_repo_root()
    phases_dir = Path(args.phases_dir) if args.phases_dir else None
    phases, errors = load_phases(phases_dir=phases_dir, repo_root=root)
    print(format_phases_table(phases))
    if errors:
        print("\nPhase parsing errors:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    return 0


def _cmd_validate(_args: argparse.Namespace) -> int:
    root = find_repo_root()
    errors: list[str] = []

    schema_errors = validate_all_schemas(root)
    errors.extend(schema_errors)
    print(f"[{'OK' if not schema_errors else 'FAIL'}] schemas/")

    config_errors = validate_all_configs(root)
    errors.extend(config_errors)
    print(f"[{'OK' if not config_errors else 'FAIL'}] configs/")

    pipeline_errors = validate_pipeline_plan(load_pipeline_plan(repo_root=root), repo_root=root)
    errors.extend(pipeline_errors)
    print(f"[{'OK' if not pipeline_errors else 'FAIL'}] data_prep pipeline")

    for train_rel in ("configs/training/sft_baseline.yaml", "configs/training/rlvr_grpo.yaml"):
        t_path = root / train_rel
        if t_path.is_file():
            t_errs = validate_training_recipe(load_yaml(t_path), repo_root=root)
            errors.extend(f"{train_rel}: {e}" for e in t_errs)
            print(f"[{'OK' if not t_errs else 'FAIL'}] {train_rel}")

    data_dir = root / "data" / "examples"
    data_examples = sorted(data_dir.glob("*.json")) if data_dir.is_dir() else []
    data_errs: list[str] = []
    for path in data_examples:
        res = ingest_file(path, repo_root=root)
        for item in res["errors"]:
            for err in item["errors"]:
                data_errs.append(f"{path.name}[{item['id']}]: {err}")
    errors.extend(data_errs)
    print(f"[{'OK' if not data_errs else 'FAIL'}] data/examples/ ({len(data_examples)} file(s))")

    results_dir = root / "results" / "examples"
    result_examples = sorted(results_dir.glob("*.json")) if results_dir.is_dir() else []
    res_errs: list[str] = []
    for path in result_examples:
        res_errs.extend(validate_json_file(path, "benchmark_result", repo_root=root))
    errors.extend(res_errs)
    res_status = "OK" if not res_errs else "FAIL"
    print(f"[{res_status}] results/examples/ ({len(result_examples)} file(s))")

    phases, phase_errs = load_phases(repo_root=root)
    errors.extend(phase_errs)
    print(f"[{'OK' if not phase_errs else 'FAIL'}] docs/phases/ ({len(phases)} phase file(s))")

    skills, skill_errs = validate_skills_dir(repo_root=root)
    errors.extend(skill_errs)
    print(f"[{'OK' if not skill_errs else 'FAIL'}] .agents/skills/ ({len(skills)} skill(s))")

    if errors:
        print("\nValidation failed:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print("\nAll validation checks passed.")
    return 0


def _cmd_doctor(_args: argparse.Namespace) -> int:
    print(f"The Colonel v{__version__} — Environment Doctor")
    print(f"Python: {sys.version.split()[0]} ({sys.executable})")

    core_modules = ("yaml", "jsonschema")
    optional_modules = (
        "jinja2",
        "requests",
        "torch",
        "triton",
        "datasets",
        "huggingface_hub",
        "vllm",
    )
    binaries = ("git", "podman", "shellcheck", "nvidia-smi", "nvcc", "pdflatex")
    env_vars = (
        "HF_TOKEN",
        "COLONEL_HF_ORG",
        "GITHUB_TOKEN",
        "KEIRO_API_KEY",
        "CALL_FOR_DATA_EXPORT_PATH",
        "WANDB_API_KEY",
    )

    missing_core: list[str] = []
    print("\nCore Python dependencies:")
    for mod in core_modules:
        present = importlib.util.find_spec(mod) is not None
        if not present:
            missing_core.append(mod)
        print(f"  - {mod}: {'OK' if present else 'MISSING'}")

    print("\nOptional Python packages:")
    for mod in optional_modules:
        present = importlib.util.find_spec(mod) is not None
        print(f"  - {mod}: {'installed' if present else 'not installed'}")

    print("\nSystem binaries:")
    for binary in binaries:
        loc = shutil.which(binary)
        print(f"  - {binary}: {loc if loc else 'not found'}")

    print("\nEnvironment variables:")
    for var in env_vars:
        status = "set" if os.environ.get(var) else "unset"
        print(f"  - {var}: {status}")

    return 1 if missing_core else 0


def _parse_id_filters(raw_ids: list[str] | None) -> list[str] | None:
    if not raw_ids:
        return None
    parsed: list[str] = []
    for item in raw_ids:
        for part in item.split(","):
            part = part.strip()
            if part:
                parsed.append(part)
    return parsed or None


def _cmd_scrape(args: argparse.Namespace) -> int:
    root = find_repo_root()
    sources = load_sources(repo_root=root)
    allowlist = get_spdx_allowlist(root)
    violations = audit_sources(sources, allowlist=allowlist, repo_root=root)

    id_filters = _parse_id_filters(getattr(args, "ids", None))
    selected = filter_sources(
        sources,
        enabled_only=True,
        ids=id_filters,
        tier=args.tier,
        kind=args.kind,
        dsl=args.dsl,
        corpus_role=args.role,
    )
    if args.limit is not None and args.limit >= 0:
        selected = selected[: args.limit]

    if violations:
        print("SPDX allowlist violations:", file=sys.stderr)
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        return 1

    if args.run and not args.dry_run:
        out_dir = Path(args.output_dir) if args.output_dir else (root / "data" / "raw")
        cfg = ScrapeConfig(
            output_dir=out_dir,
            doc_backend=args.doc_backend,
            keiro_mode=args.keiro_mode,
            keiro_rps=args.keiro_rps,
            mine_git_history=not args.no_mine_git_history,
            max_commits_per_repo=args.max_commits,
            mine_prs_issues=args.mine_prs_issues,
            max_prs_issues=args.max_prs_issues,
            git_depth=args.git_depth,
            max_files_per_repo=args.max_files,
            max_hf_rows=args.max_hf_rows,
            resolve_doi_oa=not args.no_resolve_doi_oa,
            incremental=not args.full_rescrape,
            track_latest=args.track_latest,
            refresh_docs=args.refresh_docs,
            resume=args.resume,
            workers=args.workers,
        )
        summary = run_scrape(selected, cfg, repo_root=root, allowlist=allowlist)

        mode_label = "INCREMENTAL" if summary["incremental"] else "FULL"
        print(
            f"Scrape Run Complete ({mode_label}, {summary['run_id']}) — "
            f"{summary['completed']} changed, {summary['unchanged']} unchanged, "
            f"{summary['skipped']} skipped, {summary['failed']} failed "
            f"/ {summary['total_sources']} total (elapsed {summary['elapsed_seconds']}s)\n"
        )
        print(
            "| Source ID | Route | Status | Gen | Captured | Diffs | PRs/Issues | Tombstones | Quarantined | Time (s) |"
        )
        print("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
        for item in summary["outcomes"]:
            print(
                f"| `{item['source_id']}` | `{item['route']}` | `{item['status']}` | "
                f"{item['generation']} | {item['captured']} | {item['diffs_captured']} | "
                f"{item['prs_issues_captured']} | {item['tombstones']} | "
                f"{item['quarantined']} | {item['elapsed_seconds']} |"
            )

        print(
            f"\nTotals: captured={summary['total_captured_records']} "
            f"(diffs={summary['total_diffs_captured']}, "
            f"prs_issues={summary['total_prs_issues_captured']}, "
            f"tombstones={summary['total_tombstones']}), "
            f"quarantined={summary['total_quarantined']}, "
            f"keiro_calls={summary['keiro_calls_made']} "
            f"(keirolabs={'enabled' if summary['keirolabs_enabled'] else 'disabled'})"
        )
        print(f"Version ledger: {summary['version_db_path']}")
        if summary.get("delta_index_path"):
            print(f"Delta index: {summary['delta_index_path']}")
        print(f"Manifests directory: {out_dir / 'manifests'}")
        failed_items = [o for o in summary["outcomes"] if o["status"] == "failed"]
        if failed_items:
            print("\nFailed sources:", file=sys.stderr)
            for item in failed_items:
                print(f"  - {item['source_id']}: {item['error']}", file=sys.stderr)
            return 1
        return 0

    mode = "DRY-RUN" if args.dry_run else "PLAN"
    print(f"Scrape Source Registry ({mode}) — {len(selected)} enabled source(s)\n")
    print("| ID | Kind | Route | Tier | Role | SPDX | DSLs | URL |")
    print("|---|---|---|---|---|---|---|---|")
    for src in selected:
        dsl_str = ", ".join(src.dsls)
        role_str = f"`{src.corpus_role}`" if src.corpus_role else "—"
        route = classify_source_route(src)
        print(
            f"| `{src.id}` | `{src.kind}` | `{route}` | `{src.tier}` | {role_str} | "
            f"`{src.spdx_license}` | {dsl_str} | {src.url} |"
        )

    routes = summarize_routes(selected)
    route_str = ", ".join(f"{k}={v}" for k, v in routes.items())
    keiro_status = "configured" if resolve_keiro_api_key() else "unset (set KEIRO_API_KEY)"
    print(f"\nCapture routes: {route_str or 'none'}")
    print(f"KeiroLabs (BrowserFoundry): {keiro_status}")
    print(f"SPDX audit passed against allowlist: {', '.join(allowlist)}")
    return 0


def _cmd_ingest(args: argparse.Namespace) -> int:
    root = find_repo_root()
    input_path = Path(args.path)
    if not input_path.is_file():
        print(f"Input file not found: {input_path}", file=sys.stderr)
        return 1

    result = ingest_file(input_path, repo_root=root)
    print(
        f"Ingested {result['path']}: total={result['total']}, "
        f"accepted={result['accepted']}, rejected={result['rejected']}"
    )

    if args.output and result["provenance_records"]:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8") as handle:
            for rec in result["provenance_records"]:
                handle.write(json.dumps(rec, sort_keys=True) + "\n")
        print(f"Wrote {len(result['provenance_records'])} provenance record(s) to {out_path}")

    if result["errors"]:
        print("\nIngestion validation errors:", file=sys.stderr)
        for item in result["errors"]:
            for err in item["errors"]:
                print(f"  - [{item['id']}] {err}", file=sys.stderr)
        return 1
    return 0


def _cmd_prep(args: argparse.Namespace) -> int:
    root = find_repo_root()
    cfg_path = Path(args.config) if args.config else None
    plan = load_pipeline_plan(path=cfg_path, repo_root=root)
    errors = validate_pipeline_plan(plan, repo_root=root)

    if errors:
        print("Pipeline validation errors:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    if getattr(args, "run", False) and not args.dry_run:
        input_dir = (
            Path(args.input_dir)
            if args.input_dir
            else (root / str(plan.get("input_manifest_dir", "data/raw")))
        )
        output_dir = (
            Path(args.output_dir)
            if args.output_dir
            else (root / str(plan.get("output_dir", "data/curated")))
        )
        bench_dir = Path(args.benchmark_dir) if args.benchmark_dir else None
        decontam_report = Path(args.decontam_report) if args.decontam_report else None
        prep_cfg = PrepConfig(
            input_dir=input_dir,
            output_dir=output_dir,
            pipeline_config_path=cfg_path,
            benchmark_dir=bench_dir,
            decontam_report_path=decontam_report,
            incremental=not args.full_rebuild,
            prefer_deltas=not args.manifests_only,
        )
        summary = run_incremental_prep(prep_cfg, repo_root=root)
        mode_label = "INCREMENTAL" if summary["incremental"] else "FULL REBUILD"
        print(
            f"Data Preparation Complete ({mode_label}, {summary['prep_run_id']}, "
            f"elapsed {summary['elapsed_seconds']}s)\n"
        )
        print(
            f"- Inputs: scanned={summary['inputs_scanned']}, skipped_unchanged={summary['inputs_skipped']}"
        )
        print(
            f"- Records: evaluated={summary['records_evaluated']}, "
            f"skipped_unchanged={summary['records_skipped_unchanged']}"
        )
        print(
            f"- Outcomes: kept={summary['kept']}, superseded={summary['superseded']}, "
            f"tombstoned={summary['tombstoned']}"
        )
        print(
            f"- Drops: license={summary['dropped_license']}, syntax={summary['dropped_syntax']}, "
            f"exact_dup={summary['dropped_exact_dup']}, minhash_dup={summary['dropped_minhash_dup']}, "
            f"contaminated={summary['dropped_contaminated']}"
        )
        print(f"- Splits written: {summary['split_counts']}")
        print(f"- Pipeline fingerprint: `{summary['pipeline_config_sha256'][:16]}`")
        if summary["config_changed_since_last_run"]:
            print(
                "- Note: pipeline config or benchmark index changed since last run; "
                "affected inputs were re-evaluated."
            )
        print(f"- State DB: {summary['state_db_path']}")
        print(f"- Delta output: {summary['delta_output_dir']}")
        print(f"- Decontamination report: {summary['decontamination_report_path']}")
        return 0

    mode = "DRY-RUN" if args.dry_run else "PLAN"
    print(f"Data Preparation Pipeline ({mode})\n")
    print(format_pipeline_plan(plan))
    print("\nPipeline configuration validated.")
    return 0


def _cmd_train(args: argparse.Namespace) -> int:
    root = find_repo_root()
    cfg_path = Path(args.config)
    if not cfg_path.is_file():
        print(f"Training config not found: {cfg_path}", file=sys.stderr)
        return 1

    recipe = load_yaml(cfg_path)
    errors = validate_training_recipe(recipe, repo_root=root)
    estimate = estimate_gpu_requirements(recipe, param_billions=args.params_b)

    mode = "DRY-RUN" if args.dry_run else "PLAN"
    print(f"Post-Training Recipe Summary ({mode})\n")
    print(format_training_summary(recipe, estimate))

    if errors:
        print("\nTraining recipe validation errors:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("\nTraining recipe and sandbox policy validated.")
    return 0


def _cmd_bench(args: argparse.Namespace) -> int:
    root = find_repo_root()
    baseline, b_errs = load_benchmark_result(Path(args.baseline), repo_root=root)
    candidate, c_errs = load_benchmark_result(Path(args.candidate), repo_root=root)
    all_errs = [f"baseline: {e}" for e in b_errs] + [f"candidate: {e}" for e in c_errs]
    if all_errs:
        for err in all_errs:
            print(f"Schema error ({err})", file=sys.stderr)
        return 1

    print(render_comparison_markdown(baseline, candidate))
    return 0


def _cmd_eval(args: argparse.Namespace) -> int:
    root = find_repo_root()
    baseline, b_errs = load_benchmark_result(Path(args.baseline), repo_root=root)
    candidate, c_errs = load_benchmark_result(Path(args.candidate), repo_root=root)
    all_errs = [f"baseline: {e}" for e in b_errs] + [f"candidate: {e}" for e in c_errs]
    if all_errs:
        for err in all_errs:
            print(f"Schema error ({err})", file=sys.stderr)
        return 1

    suite_cfg = load_eval_suite_config(repo_root=root)
    report = evaluate_regression_gate(
        baseline,
        candidate,
        suite_config=suite_cfg,
        allow_synthetic=not args.strict_release,
    )
    print(format_gate_report(report))
    return 0 if report.passed else 1


def _cmd_publish(args: argparse.Namespace) -> int:
    root = find_repo_root()
    if args.render_model_card:
        pub_cfg = load_yaml(root / "configs" / "publishing" / "huggingface.yaml")
        first_model = pub_cfg["models"][0]
        datasets = [d["repo_id"] for d in pub_cfg.get("datasets", [])]
        print(
            render_model_card(
                first_model["repo_id"],
                first_model["base_model"],
                license_id=first_model.get("license", "apache-2.0"),
                datasets=datasets,
            )
        )
        return 0

    audit = audit_osaid_readiness(repo_root=root)
    print(format_osaid_audit(audit))
    return 0 if audit["passed"] else 1


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level ``colonel`` CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="colonel",
        description="The Colonel — Open-source GPU kernel & inference optimization CLI",
    )
    parser.add_argument("--version", action="version", version=f"the-colonel {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="Render phase progress table from docs/phases/*.md")
    p_status.add_argument("--phases-dir", default=None, help="Override path to phases directory")
    p_status.set_defaults(func=_cmd_status)

    p_val = sub.add_parser(
        "validate",
        help="Validate configs, schemas, fixtures, phases, and skills",
    )
    p_val.set_defaults(func=_cmd_validate)

    p_doc = sub.add_parser("doctor", help="Check Python runtime, binaries, GPU tools, and env vars")
    p_doc.set_defaults(func=_cmd_doctor)

    p_scrape = sub.add_parser(
        "scrape",
        help="Inspect enabled scraping sources, audit SPDX allowlist, or execute live capture",
    )
    p_scrape.add_argument(
        "--dry-run",
        action="store_true",
        help="List and audit sources without fetching",
    )
    p_scrape.add_argument(
        "--run",
        action="store_true",
        help="Execute live capture (git clone + evolution mining, KeiroLabs web/DOI, arXiv, HF)",
    )
    p_scrape.add_argument(
        "--id",
        dest="ids",
        action="append",
        default=None,
        help="Filter to specific source ID(s); repeatable or comma-separated",
    )
    p_scrape.add_argument("--tier", default=None, help="Filter by source tier")
    p_scrape.add_argument("--kind", default=None, help="Filter by source kind")
    p_scrape.add_argument("--dsl", default=None, help="Filter by target DSL")
    p_scrape.add_argument("--role", default=None, help="Filter by corpus contribution role")
    p_scrape.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Cap number of selected sources to inspect or capture",
    )
    p_scrape.add_argument(
        "--output-dir",
        default=None,
        help="Output directory for manifests, quarantine logs, and checkpoints (default: data/raw)",
    )
    p_scrape.add_argument(
        "--doc-backend",
        choices=("auto", "keirolabs", "direct"),
        default="auto",
        help="Document extraction backend (auto uses KeiroLabs when KEIRO_API_KEY is set)",
    )
    p_scrape.add_argument(
        "--keiro-mode",
        choices=("standard", "deep"),
        default="deep",
        help="KeiroLabs /api/v2/extract rendering mode (default: deep)",
    )
    p_scrape.add_argument(
        "--keiro-rps",
        type=float,
        default=2.0,
        help="Max KeiroLabs API requests per second (default: 2.0)",
    )
    p_scrape.add_argument(
        "--resume",
        action="store_true",
        help="Resume from scrape_checkpoint.json and skip completed sources",
    )
    p_scrape.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Number of concurrent scraping workers (default: 4)",
    )
    p_scrape.add_argument(
        "--no-mine-git-history",
        action="store_true",
        help="Skip parent_sha -> commit_sha optimization diff mining for git repos",
    )
    p_scrape.add_argument(
        "--max-commits",
        type=int,
        default=50,
        help="Max optimization commits to mine per git repo (default: 50)",
    )
    p_scrape.add_argument(
        "--git-depth",
        type=int,
        default=200,
        help="Shallow clone/fetch depth for git repositories (default: 200)",
    )
    p_scrape.add_argument(
        "--max-files",
        type=int,
        default=None,
        help="Optional cap on snapshot files captured per git repo",
    )
    p_scrape.add_argument(
        "--max-hf-rows",
        type=int,
        default=1000,
        help="Max rows streamed per Hugging Face dataset (default: 1000)",
    )
    p_scrape.add_argument(
        "--no-resolve-doi-oa",
        action="store_true",
        help="Send doi.org URLs directly to KeiroLabs without OpenAlex OA pre-resolution",
    )
    p_scrape.add_argument(
        "--full-rescrape",
        action="store_true",
        help="Bypass incremental version watermarks and capture full snapshots from scratch",
    )
    p_scrape.add_argument(
        "--track-latest",
        action="store_true",
        help="Check remote HEAD (git ls-remote) and mine strictly new changes since last scraped SHA",
    )
    p_scrape.add_argument(
        "--refresh-docs",
        action="store_true",
        help="Probe ETag/Last-Modified for already-scraped web/arXiv/DOI docs and re-extract only if changed",
    )
    p_scrape.add_argument(
        "--mine-prs-issues",
        action="store_true",
        help="Incrementally mine GitHub optimization PRs & issues using ?since= cursors",
    )
    p_scrape.add_argument(
        "--max-prs-issues",
        type=int,
        default=100,
        help="Max PRs/issues fetched per GitHub repo per incremental run (default: 100)",
    )
    p_scrape.set_defaults(func=_cmd_scrape)

    p_ingest = sub.add_parser(
        "ingest",
        help="Validate and normalize a call-for-data-app JSON/JSONL file",
    )
    p_ingest.add_argument("path", help="Path to submission JSON or JSONL file")
    p_ingest.add_argument(
        "--output",
        default=None,
        help="Optional output path for normalized provenance JSONL",
    )
    p_ingest.set_defaults(func=_cmd_ingest)

    p_prep = sub.add_parser(
        "prep",
        help="Validate data preparation pipeline config or run incremental data prep",
    )
    p_prep.add_argument("--dry-run", action="store_true", help="Validate and print pipeline stages")
    p_prep.add_argument(
        "--run",
        action="store_true",
        help="Execute incremental version-tracked data preparation over raw deltas/manifests",
    )
    p_prep.add_argument("--config", default=None, help="Path to pipeline YAML config")
    p_prep.add_argument("--input-dir", default=None, help="Raw manifests/deltas input directory")
    p_prep.add_argument("--output-dir", default=None, help="Curated output directory")
    p_prep.add_argument(
        "--benchmark-dir",
        default=None,
        help="Optional read-only directory of held-out benchmark snippets for decontamination",
    )
    p_prep.add_argument(
        "--decontam-report",
        default=None,
        help="Optional output path for decontamination_report.json",
    )
    p_prep.add_argument(
        "--full-rebuild",
        action="store_true",
        help="Reset incremental prep state and reprocess all raw inputs from scratch",
    )
    p_prep.add_argument(
        "--manifests-only",
        action="store_true",
        help="Read cumulative data/raw/manifests/*.jsonl instead of preferring data/raw/deltas/",
    )
    p_prep.set_defaults(func=_cmd_prep)

    p_train = sub.add_parser("train", help="Validate an SFT or RLVR recipe and estimate GPU sizing")
    p_train.add_argument("--config", required=True, help="Path to SFT or RLVR YAML config")
    p_train.add_argument("--dry-run", action="store_true", help="Validate config and print summary")
    p_train.add_argument(
        "--params-b",
        type=float,
        default=None,
        help="Override model parameter count (billions)",
    )
    p_train.set_defaults(func=_cmd_train)

    p_bench = sub.add_parser(
        "bench",
        help="Compare baseline and candidate benchmark_result JSON files",
    )
    p_bench.add_argument("--baseline", required=True, help="Baseline benchmark_result JSON")
    p_bench.add_argument("--candidate", required=True, help="Candidate benchmark_result JSON")
    p_bench.set_defaults(func=_cmd_bench)

    p_eval = sub.add_parser(
        "eval",
        help="Run regression gate checks comparing baseline vs candidate",
    )
    p_eval.add_argument("--baseline", required=True, help="Baseline benchmark_result JSON")
    p_eval.add_argument("--candidate", required=True, help="Candidate benchmark_result JSON")
    p_eval.add_argument(
        "--strict-release",
        action="store_true",
        help="Reject synthetic fixture artifacts as release evidence",
    )
    p_eval.set_defaults(func=_cmd_eval)

    p_pub = sub.add_parser(
        "publish",
        help="Audit OSAID 1.0 readiness or render Hugging Face Model Card",
    )
    p_pub.add_argument("--audit", action="store_true", help="Run OSAID 1.0 pre-flight audit")
    p_pub.add_argument(
        "--render-model-card",
        action="store_true",
        help="Print sample HF Model Card",
    )
    p_pub.set_defaults(func=_cmd_publish)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning an OS exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
