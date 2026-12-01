---
name: colonel-research-scout
description: >-
  Conducts interactive technical research and scouting for Phase 3 and ongoing
  investigations in The Colonel, covering literature, kernel/inference repos,
  open datasets, GPU pricing/topologies, post-training frameworks, and benchmarks
  with strict SPDX license verification. Use when scouting new sources, updating
  docs/research-directive.md, or proposing entries in configs/scraping/sources.yaml.
---

# Colonel Research Scout

Run evidence-backed, SPDX-verified technical investigations for Phase 3 (`docs/phases/03-implementation-research.md`) and ongoing ecosystem scouting across literature, repositories, datasets, GPU compute topologies, post-training frameworks, and evaluation suites.

## When to Use (and When to Hand Off)

- **Use this skill** when the user wants to research SOTA post-training methods (SFT/RLVR/GRPO/Dr. GRPO/DAPO), audit candidate GitHub repos or HF datasets for scraping, compare GPU cloud/local pricing (H100/H200/B200, DGX Spark, legacy P100), evaluate sandboxed verifier designs, or track new kernel/inference benchmarks.
- **Hand off instead** when turning open research into an architectural commitment (`colonel-rubber-duck`), running data ingestion/prep pipelines (`colonel-data-curator`), or transitioning phase exit gates (`colonel-phase-planner`).

## Interactive Protocol

Never dump raw web links or add unverified repos to `configs/scraping/sources.yaml`. Every scouted artifact requires verifiable provenance and an explicit user check-in before repo mutation.

### Step 1 — Load Research Context & Current Source Registry
1. Read `docs/research-directive.md` and `docs/phases/03-implementation-research.md` to align with open research questions and hypotheses.
2. Inspect currently registered scraping sources and SPDX policy:
   ```bash
   PYTHONPATH=src python3 -m the_colonel scrape --dry-run
   ```
3. Load [references/spdx-and-provenance.md](./references/spdx-and-provenance.md) before evaluating any repo, dataset, or paper artifact for inclusion.

### Step 2 — Define Research Scope & Questions (Check-In #1)
- Propose a tight scoping brief covering:
  1. **Target Research Track**: Literature/Algorithms, Candidate Data Sources (repos/datasets), GPU Pricing & Topology, Post-Training Frameworks, Sandbox/Verifier Tooling, or Benchmarks.
  2. **Specific Falsifiable Question(s)** this scout must answer (linked to `docs/research-directive.md`).
  3. **Exclusion Criteria**: Strict SPDX allowlist (`Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `CC-BY-4.0`, `NCSA`), benchmark contamination boundaries, and recency window.
- **Ask the user** to confirm or narrow the scope and specify any priority targets (e.g., specific repos, `llama.cpp`/P100 kernels, Blackwell SM100 libraries, or budget caps) before searching.

### Step 3 — Execute Evidence-Backed Investigation
For each scouted candidate, collect verifiable facts (never guess license strings, star counts, or benchmark numbers; explicitly mark anything unverified as `UNVERIFIED`):
- **Repos & Datasets**: Exact URL, commit/tag or HF revision, verified SPDX license (both repo-level AND file/subdirectory header check per [references/spdx-and-provenance.md](./references/spdx-and-provenance.md)), target DSL/hardware (`cuda`, `triton`, `cutlass`, `cute`, `thunderkittens`, `vllm`, `sglang`, `llama_cpp`, etc.), contamination overlap risk with KernelBench/TritonBench/FlashInfer-Bench/EvalPlus/LiveCodeBench, and estimated signal-to-noise ratio.
- **Papers & Frameworks**: Exact title/venue/year, core technique, verifiable hardware/compute cost, multi-turn RLVR compatibility, and failure modes observed in practice.
- **GPU Topologies & Pricing**: Provider/local pool, GPU model & SM arch, interconnect (NVLink/InfiniBand/PCIe), VRAM, hourly/spot cost, and whether it fits training vs disaggregated verification.

### Step 4 — Present Ranked Synthesis & Challenge Assumptions (Check-In #2)
Present findings in a crisp decision-ready matrix:
- **Ranked Table**: Candidate | Category | Verified SPDX | Target DSL/Arch | Key Signal / Risk | Recommendation (`adopt` / `pilot` / `defer` / `reject`).
- **Explicit Gaps & Caveats**: List any unverified licenses, vendored GPL subtrees, or potential benchmark leakage.
- **Ask the user**:
  1. Which `adopt` / `pilot` candidates should be added to `configs/scraping/sources.yaml` (with `tier` and `enabled: true/false`)?
  2. Which findings should update `docs/research-directive.md` or `docs/phases/03-implementation-research.md`?
  3. Does any finding trigger a formal decision in `colonel-rubber-duck`?

### Step 5 — Apply Approved Updates Cleanly
Only after user confirmation:
1. Add approved data sources to `configs/scraping/sources.yaml` with complete fields (`id`, `kind`, `url`, `spdx_license`, `tier`, `enabled`) — **never** add a source whose SPDX license is outside `configs/project.yaml`'s allowlist.
2. Record evidence-backed conclusions, updated hypotheses, or new open questions in `docs/research-directive.md` and/or check off completed items in `docs/phases/03-implementation-research.md`.
3. Add any new primary literature citations to `paper/references.bib` only if explicitly requested by the user.

### Step 6 — Validate & Hand Off
Run validation commands and summarize what changed, what was rejected (and why), and whether to transition to `colonel-rubber-duck` (to lock in an ADR) or `colonel-data-curator` (to ingest newly approved sources).

## Concrete Repo Touchpoints

- **Research Charter & Phase 3**: `docs/research-directive.md`, `docs/phases/03-implementation-research.md`
- **Source Registry & Project Policy**: `configs/scraping/sources.yaml`, `configs/project.yaml`
- **Provenance Contract**: `schemas/provenance_record.schema.json`
- **CLI Commands**:
  - `PYTHONPATH=src python3 -m the_colonel scrape --dry-run`
  - `PYTHONPATH=src python3 -m the_colonel validate`
- **Progressive Disclosure Reference**: [references/spdx-and-provenance.md](./references/spdx-and-provenance.md)

## Verification & Exit Criteria

1. Every candidate recommended for scraping has a verified SPDX identifier in `configs/project.yaml`'s allowlist and an explicit contamination-risk note.
2. Any rejected source (e.g., GPL/AGPL, unlicensed, proprietary, or benchmark-contaminated) is explicitly documented so nobody re-proposes it later.
3. All config and doc edits pass validation:
   ```bash
   PYTHONPATH=src python3 -m the_colonel scrape --dry-run
   PYTHONPATH=src python3 -m the_colonel validate
   bash scripts/check.sh
   ```
