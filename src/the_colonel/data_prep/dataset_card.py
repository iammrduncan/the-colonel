"""Hugging Face Dataset Card (YAML frontmatter + Markdown) generator."""

from __future__ import annotations

from collections.abc import Iterable

import yaml


def render_dataset_card(
    repo_id: str,
    description: str,
    *,
    license_id: str = "apache-2.0",
    source_repos: Iterable[str] = (),
    decontaminated_against: Iterable[str] = (),
    row_count: int | None = None,
    size_category: str = "10K<n<100K",
    croissant_enabled: bool = True,
) -> str:
    """Generate a public Hugging Face Dataset Card with structured YAML metadata."""
    frontmatter: dict[str, object] = {
        "license": license_id.lower(),
        "language": ["en"],
        "task_categories": ["text-generation"],
        "tags": [
            "gpu-kernels",
            "cuda",
            "triton",
            "inference-optimization",
            "the-colonel",
            "osaid-1.0",
        ],
        "size_categories": [size_category],
        "pretty_name": repo_id,
    }
    yaml_header = yaml.safe_dump(frontmatter, sort_keys=False).strip()

    sources_list = list(source_repos)
    decontam_list = list(decontaminated_against)

    lines = [
        "---",
        yaml_header,
        "---",
        "",
        f"# {repo_id}",
        "",
        description.strip(),
        "",
        "## Provenance & Licensing",
        "",
        f"- **License**: `{license_id}`",
        f"- **MLCommons Croissant Metadata**: `{'enabled' if croissant_enabled else 'disabled'}`",
    ]
    if row_count is not None:
        lines.append(f"- **Row Count**: `{row_count}`")
    lines.append("- **Provenance Schema**: `schemas/provenance_record.schema.json`")

    if sources_list:
        lines.extend(["", "### Upstream Open-Source Sources", ""])
        for src in sources_list:
            lines.append(f"- `{src}`")

    if decontam_list:
        lines.extend(["", "## Benchmark Decontamination", ""])
        lines.append(
            "Filtered with exact SHA-256 and 13-gram token overlap checks against:"
        )
        lines.append("")
        for bench in decontam_list:
            lines.append(f"- `{bench}`")

    lines.extend(
        [
            "",
            "## Reproducibility",
            "",
            "Built with [the-colonel](https://github.com/iammrduncan/the-colonel) "
            "under Apache-2.0.",
            "",
        ]
    )
    return "\n".join(lines)
