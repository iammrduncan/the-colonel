---
name: colonel-research-scout
description: >-
  Conducts interactive technical research and corpus source scouting for Phase 3
  and ongoing investigations in The Colonel, covering kernel/inference repos,
  open datasets, CC-BY papers, technical articles, open books/docs, GPU
  pricing/topologies, post-training frameworks, and benchmarks with strict SPDX
  license verification and extensible source-type cataloging. Use when scouting
  new sources, building docs/research/corpus-source-catalog.md, updating
  docs/research-directive.md, or proposing entries in configs/scraping/sources.yaml.
---

# Colonel Research Scout

Run evidence-backed, SPDX-verified technical investigations and corpus source discovery for Phase 3 (`docs/phases/03-implementation-research.md`) and ongoing ecosystem scouting across repositories, open datasets, papers, technical articles/blogs, open books/course notes/docs, GPU compute topologies, post-training frameworks, and evaluation suites.

## When to Use (and When to Hand Off)

- **Use this skill** when the user wants to discover and categorize candidate scraping sources (`docs/research/corpus-source-catalog.md`), audit GitHub repos / HF datasets / `CC-BY-4.0` papers / open articles & docs for SPDX compliance, add newly discovered source kinds, compare GPU/teacher pricing, evaluate sandboxed verifier designs, or track new kernel/inference benchmarks.
- **Hand off instead** when turning open research into an architectural commitment (`colonel-rubber-duck`), running scraping/ingestion/prep pipelines (`colonel-data-curator`), or transitioning phase exit gates (`colonel-phase-planner`).

## Interactive Protocol

Never dump raw web links or add unverified sources to `configs/scraping/sources.yaml`. Every scouted artifact requires verifiable provenance, an explicit corpus contribution rationale (`corpus_role` + `why_included`), and an explicit user check-in before repo mutation.

### Step 1 — Load Research Context & Current Source Registry
1. Read `docs/research-directive.md`, `docs/phases/03-implementation-research.md`, and (if present) `docs/research/corpus-source-catalog.md` to align with open research questions and current coverage gaps.
2. Inspect currently registered scraping sources and SPDX policy:
   ```bash
   PYTHONPATH=src python3 -m the_colonel scrape --dry-run
   ```
3. Load [references/spdx-and-provenance.md](./references/spdx-and-provenance.md) before evaluating any repo, dataset, paper, article, book, or documentation artifact for inclusion.

### Step 2 — Define Research Scope & Questions (Check-In #1)
- Propose a tight scoping brief covering:
  1. **Target Research Track**: Corpus Source Discovery (repos, datasets, papers, technical articles, open books/docs), Literature/Algorithms, GPU & Teacher Pricing/Topology, Post-Training Frameworks, Sandbox/Verifier Tooling, or Benchmarks.
  2. **Specific Falsifiable Question(s) or Coverage Gaps** this scout must answer (linked to `docs/research-directive.md` and hardware/DSL tiers).
  3. **Exclusion Criteria**: Strict SPDX allowlist (`Apache-2.0`, `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `CC-BY-4.0`, `NCSA`), benchmark contamination boundaries, and recency window.
- **Ask the user** to confirm or narrow the scope and specify any priority targets (e.g., specific repos, engineering blogs, open textbooks, `llama.cpp`/P100 kernels, AMD ROCm/Apple Metal/CPU SIMD sources, or budget caps) before searching.

### Step 3 — Execute Evidence-Backed Investigation
For each scouted candidate, collect verifiable facts directly from live sources (**never** guess license strings, star counts, or benchmark numbers; **never** treat search-index summaries as a substitute for inspecting live URLs, raw `LICENSE` files, `README.md`, or repository trees—if live HTTP/API/browser inspection is unavailable, stop and report the block explicitly and mark items `UNVERIFIED`):
- **Repos & Datasets (`github_repo`, `hf_dataset`)**: Exact URL, commit/tag or HF revision, verified SPDX license (both repo-level AND subdirectory/file-header check per [references/spdx-and-provenance.md](./references/spdx-and-provenance.md)), target DSL/hardware, `corpus_role`, `training_stages`, explicit `why_included` rationale, contamination overlap risk, and signal-to-noise ratio.
- **Papers, Technical Articles & Open Books/Docs (`arxiv_paper`, `technical_article`, `open_docs_or_book`)**: Exact URL/arXiv ID, explicit license check (e.g., arXiv `CC-BY-4.0` vs. non-exclusive arXiv license; explicit MIT/Apache/CC-BY repo/site license vs. All Rights Reserved), `corpus_role`, `why_included`, and whether it belongs in the **Approved/Candidate Scrape List** or the **Rejected / Reference-Only Ledger** (copyrighted books, `CC-BY-NC`, `CC-BY-SA`, or non-`CC-BY-4.0` papers must NEVER be scraped—log them as reference-only so they are never re-proposed).
- **New Source Kinds (Extensible Taxonomy)**: If scouting uncovers a legitimately distinct, SPDX-compliant source kind not yet listed in `schemas/provenance_record.schema.json` (`properties.source_type.enum`) or [references/spdx-and-provenance.md](./references/spdx-and-provenance.md) (e.g., `conference_talk_transcript`, `compiler_spec_or_isa_doc`, `course_notebook`), draft the proposed `source_type` / `kind` name, SPDX rule, and required provenance field mapping (`source_uri`, `repo`, `commit_sha`, `file_path`, `content_sha256`) for user approval in Check-In #2.
- **GPU Topologies & Pricing / Frameworks**: Exact provider/framework version, hardware specs, multi-turn RLVR compatibility, and observed failure modes.

### Step 4 — Present Categorized Catalog & Challenge Assumptions (Check-In #2)
Present findings in a crisp, user-revisable matrix split into **(A) Approved / Candidate Scrape List** and **(B) Rejected / Reference-Only Ledger**:
- **Ranked Table**: Candidate | Kind (`source_type`) | Corpus Role (`corpus_role`) | Why Included | Hardware/DSL | Training Stage | Verified SPDX | Contamination Risk | Recommendation (`adopt` / `pilot` / `defer` / `reject`).
- **Explicit Gaps, Caveats & Proposed Taxonomy Extensions**: Highlight any unverified licenses, vendored GPL subtrees, benchmark leakage risks, hardware/DSL coverage blind spots, and any **newly proposed `source_type` / `corpus_role` entries**.
- **Ask the user**:
  1. Which candidates to approve, revise, defer, or move to Reference-Only in `docs/research/corpus-source-catalog.md`?
  2. Which `adopt` / `pilot` candidates should be promoted into `configs/scraping/sources.yaml` (with `tier`, `corpus_role`, `training_stages`, `why_included`, and `enabled: true/false`)?
  3. Approve any newly proposed `source_type` enum additions to `schemas/provenance_record.schema.json`?
  4. Should any findings also update `docs/research-directive.md`, `docs/phases/03-implementation-research.md`, or trigger `colonel-rubber-duck`?

### Step 5 — Apply Approved Updates Cleanly
Only after user confirmation:
1. Update `docs/research/corpus-source-catalog.md` with the approved/revised categorized source tables and the Rejected / Reference-Only Ledger.
2. If a new source kind was approved, synchronize **all four files** together:
   - `schemas/provenance_record.schema.json` (`properties.source_type.enum`)
   - `.agents/skills/colonel-research-scout/references/spdx-and-provenance.md` (source type & tier documentation)
   - `configs/scraping/sources.yaml` (new `kind` + `corpus_role` + `training_stages` + `why_included`)
   - `tests/test_schemas_and_configs.py` (unit test coverage for the new `source_type`)
3. Promote approved scrape sources into `configs/scraping/sources.yaml` with complete fields (`id`, `kind`, `url`, `spdx_license`, `tier`, `corpus_role`, `training_stages`, `dsls`, `enabled`, `why_included`, `notes`) — **never** enable a source whose SPDX license is outside `configs/project.yaml`'s allowlist.
4. Record evidence-backed conclusions in `docs/research-directive.md`, check off completed items in `docs/phases/03-implementation-research.md`, and add primary citations to `paper/references.bib` when requested.

### Step 6 — Validate & Hand Off
Run validation commands and summarize what changed, what was rejected (and why), any new `source_type` entries added, and whether to transition to `colonel-rubber-duck` (to lock an ADR) or `colonel-data-curator` (to scrape/ingest newly approved sources).

## Concrete Repo Touchpoints

- **Corpus Catalog & Phase 3**: `docs/research/corpus-source-catalog.md`, `docs/research-directive.md`, `docs/phases/03-implementation-research.md`
- **Source Registry & Project Policy**: `configs/scraping/sources.yaml`, `configs/project.yaml`, `src/the_colonel/scraping/registry.py`
- **Provenance Contract & Tests**: `schemas/provenance_record.schema.json`, `tests/test_schemas_and_configs.py`
- **CLI Commands**:
  - `PYTHONPATH=src python3 -m the_colonel scrape --dry-run`
  - `PYTHONPATH=src python3 -m the_colonel validate`
- **Progressive Disclosure Reference**: [references/spdx-and-provenance.md](./references/spdx-and-provenance.md)

## Verification & Exit Criteria

1. Every candidate promoted to `configs/scraping/sources.yaml` has a verified SPDX identifier in `configs/project.yaml`'s allowlist, an explicit `corpus_role` and `why_included` rationale, and a contamination-risk note.
2. Every rejected or reference-only source (copyrighted books, non-`CC-BY-4.0` papers, GPL/AGPL repos, unlicensed blogs, or contaminated dumps) is logged in the Rejected / Reference-Only Ledger so nobody re-proposes it later.
3. Any newly introduced `source_type` is synchronized across `schemas/provenance_record.schema.json`, `references/spdx-and-provenance.md`, `configs/scraping/sources.yaml`, and unit tests.
4. All config, schema, and doc edits pass validation:
   ```bash
   PYTHONPATH=src python3 -m the_colonel scrape --dry-run
   PYTHONPATH=src python3 -m the_colonel validate
   bash scripts/check.sh
   ```
