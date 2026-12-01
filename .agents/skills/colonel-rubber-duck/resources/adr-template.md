# ADR-NNNN: <Short Imperative Decision Title>

- **Status**: `accepted` | `proposed` | `superseded` (by ADR-XXXX)
- **Date**: `YYYY-MM-DD`
- **Decision ID**: `D<N>` (or `custom`)
- **Affected Phases**: `phase-0X`, `phase-0Y`
- **Affected Files**: `configs/...`, `schemas/...`, `docs/...`

## Context

State the concrete technical, scientific, or operational problem forcing this decision in 3–6 sentences. Cite exact constraints (hardware, budget, licensing, sibling repos like `call-for-data-app`, or experimental evidence).

## Options Considered

| Option | Summary | Pros | Cons / Failure Modes |
| :--- | :--- | :--- | :--- |
| **Option A (Chosen)** | ... | ... | ... |
| **Option B** | ... | ... | ... |
| **Option C** | ... | ... | ... |

## Decision

State unambiguously what we are adopting **and** what we are explicitly deferring or rejecting.

## Consequences & Tradeoffs

- **Positive**: ...
- **Negative / Accepted Cost**: ...
- **Follow-Up Work**:
  - [ ] Update `<config or schema path>`
  - [ ] Update `<phase doc>`

## Revisit Trigger

Define the concrete observable signal (benchmark delta, cost overrun, schema break in `call-for-data-app`, or sandbox failure rate) that requires reopening this ADR.
