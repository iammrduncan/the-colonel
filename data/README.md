# Data Directory

This directory stores local raw scrapes, community drops from `call-for-data-app`, curated datasets, and Hugging Face Parquet export staging files.

- **Tracked in Git**: Only this `README.md` and small schema-validated fixtures in [`examples/`](examples/).
- **Ignored in Git**: Large raw/curated/Parquet artifacts (`data/raw/`, `data/curated/`, `data/hf_export/`, `*.parquet`, `*.jsonl`, `*.arrow`). All real corpora are published publicly to Hugging Face per [`configs/publishing/huggingface.yaml`](../configs/publishing/huggingface.yaml).

## Validating a Community Drop

```bash
PYTHONPATH=src python3 -m the_colonel ingest data/examples/sample_call_for_data_submission.json
```

> **Note**: `schemas/call_for_data_submission.schema.json` (`v0.1-draft`) is a draft ingestion contract pending verbatim schema reconciliation with the sibling repository `~/github/call-for-data-app`.
