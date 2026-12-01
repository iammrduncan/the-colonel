# Benchmark & Evaluation Results

This directory holds standardized constant-harness benchmark JSON artifacts conforming to [`schemas/benchmark_result.schema.json`](../schemas/benchmark_result.schema.json).

- [`examples/baseline_sample.json`](examples/baseline_sample.json) and [`examples/post_trained_sample.json`](examples/post_trained_sample.json) are **clearly labeled synthetic fixtures** (`"synthetic_fixture": true`) used exclusively to test CLI comparisons, regression gates, and LaTeX table generation. They are **not** experimental measurements.
- Real experimental runs belong in `results/runs/` and must set `"synthetic_fixture": false` (or omit the field).

## Usage Examples

```bash
# Baseline vs candidate Markdown delta table
PYTHONPATH=src python3 -m the_colonel bench \
  --baseline results/examples/baseline_sample.json \
  --candidate results/examples/post_trained_sample.json

# Regression gate evaluation
PYTHONPATH=src python3 -m the_colonel eval \
  --baseline results/examples/baseline_sample.json \
  --candidate results/examples/post_trained_sample.json

# Export LaTeX table for paper/main.tex
PYTHONPATH=src python3 paper/scripts/export_tables.py \
  --baseline results/examples/baseline_sample.json \
  --candidate results/examples/post_trained_sample.json \
  --out paper/tables/benchmark_comparison.tex
```
