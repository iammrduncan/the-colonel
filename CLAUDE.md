# The Colonel — Claude & Codex Project Pointer

> **Canonical project rules live in [AGENTS.md](./AGENTS.md).** Read `AGENTS.md` in full before making edits, architecture decisions, or pipeline changes.

## Shared Skills & Rules

- **Project Rules**: [`AGENTS.md`](./AGENTS.md) — mission, non-negotiable invariants (Apache-2.0 / OSAID 1.0, SPDX allowlist, zero benchmark contamination, disaggregated execution sandbox, constant-harness eval), repo map, and CLI conventions.
- **Interactive Skills**: [`.claude/skills/`](./.claude/skills) is a repo-internal relative symlink to [`.agents/skills/`](./.agents/skills) so Antigravity, Claude Code, and Codex share the exact same 7 `colonel-*` skills:
  - `colonel-rubber-duck` — Socratic decision workshops (`docs/rubber-ducking.md`) & ADR minting (`docs/decisions/`).
  - `colonel-research-scout` — Phase 3 literature, repo, dataset, GPU & framework scouting with SPDX verification.
  - `colonel-phase-planner` — 11-phase lifecycle orchestration across `docs/phases/*.md`.
  - `colonel-data-curator` — Scraping, `call-for-data-app` intake, decontamination & HF Parquet/Croissant prep.
  - `colonel-training-ops` — SFT/RLVR recipes, GPU sizing, sandbox verifier & anti-reward-hacking audits.
  - `colonel-eval-harness` — Baseline vs post-trained KernelBench/TritonBench/FlashInfer/serving evals & regression gates.
  - `colonel-release-paper` — `paper/main.tex` table export, OSAID 1.0 audit & HF Model/Dataset Card release prep.

## Essential Commands (Zero-Install Python 3.13)

Use `python3` with `PYTHONPATH=src` (do not assume `python`, `pip`, `uv`, `pytest`, or `nvcc` are installed locally):

```bash
PYTHONPATH=src python3 -m the_colonel status
PYTHONPATH=src python3 -m the_colonel validate
PYTHONPATH=src python3 -m the_colonel doctor
bash scripts/check.sh
```
