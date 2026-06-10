"""Update report.md benchmark tables from notebook execution outputs.

Run after: jupyter nbconvert --to notebook --execute --inplace notebooks/adm_project.ipynb
"""

from __future__ import annotations

import json
from pathlib import Path


NOTEBOOK_PATH = Path("notebooks/adm_project.ipynb")
REPORT_PATH = Path("reports/report.md")
FULL_GRID_MARKER = Path("reports/query_benchmark_full_summary.md")


def _markdown_outputs(nb: dict, cell_id: str) -> list[str]:
    for cell in nb["cells"]:
        if cell.get("id") == cell_id and cell["cell_type"] == "code":
            results = []
            for out in cell.get("outputs", []):
                if out.get("output_type") == "display_data":
                    md = out.get("data", {}).get("text/markdown")
                    if md:
                        results.append("".join(md))
            return results
    return []


def _table_lines(md: str) -> str:
    return "\n".join(l for l in md.splitlines() if l.startswith("|"))


def _compact_db_headers(table: str) -> str:
    """Shorten benchmark headers and remove the redundant winner column."""
    replacements = {
        "MongoDB embedded, ms": "MongoDB, ms",
        "MongoDB in-database, ms": "MongoDB, ms",
        "PostgreSQL Tortoise, ms": "PostgreSQL, ms",
        "Spark DataFrame, ms": "Spark, ms",
    }
    for old, new in replacements.items():
        table = table.replace(old, new)

    lines = []
    for line in table.splitlines():
        if not line.startswith("|"):
            lines.append(line)
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells and cells[-1] == "winner":
            cells = cells[:-1]
        elif cells and cells[-1].lower() in {"mongodb", "postgresql"}:
            cells = cells[:-1]
        elif cells and set(cells[-1]) <= {"-", ":"} and len(cells) == 6:
            cells = cells[:-1]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _split_table_rows(md: str) -> list[list[str]]:
    """Parse simple Markdown table rows into cell values."""
    rows = []
    for line in md.splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells and not all(set(cell) <= {"-", ":"} for cell in cells):
            rows.append(cells)
    return rows


def _compact_graph_table(md: str, query_name: str) -> str:
    """Build a narrow graph benchmark table for one Neo4j query."""
    rows = [row for row in _split_table_rows(md)[1:] if len(row) >= 7 and row[3] == query_name]
    lines = [
        "| users | trips | events/trip | load, ms | query, ms | rows |",
        "| ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        lines.append(f"| {row[0]} | {row[1]} | {row[2]} | {row[4]} | {row[5]} | {row[6]} |")
    return "\n".join(lines)


def _compact_spark_graph_tables(md: str) -> str:
    """Build two narrow Spark graph benchmark tables."""
    rows = _split_table_rows(md)[1:]
    parts = []
    for title, algorithm in [
        ("PageRank top 3 stations:", "pagerank_top_3_stations"),
        ("Station connected components:", "station_connected_components"),
    ]:
        parts.append(title)
        parts.append("")
        parts.append("| users | trips | events/trip | runtime, ms | rows |")
        parts.append("| ---: | ---: | ---: | ---: | ---: |")
        for row in rows:
            if len(row) >= 6 and row[3] == algorithm:
                parts.append(f"| {row[0]} | {row[1]} | {row[2]} | {row[4]} | {row[5]} |")
        parts.append("")
    return "\n".join(parts).strip()


def _replace_table(text: str, anchor_before: str, anchor_after: str, new_table: str, label: str) -> str:
    before_idx = text.find(anchor_before)
    if before_idx == -1:
        print(f"SKIP {label}: anchor not found")
        return text
    after_idx = text.find(anchor_after, before_idx + len(anchor_before))
    if after_idx == -1:
        print(f"SKIP {label}: end anchor not found")
        return text
    section = text[before_idx:after_idx]
    generated_headings = {"PageRank top 3 stations:", "Station connected components:"}
    kept = [
        l
        for l in section.splitlines(keepends=True)
        if not l.lstrip().startswith("|") and l.strip() not in generated_headings
    ]
    new_section = "".join(kept).rstrip("\n") + "\n\n" + new_table + "\n"
    print(f"  updated {label}")
    return text[:before_idx] + new_section + text[after_idx:]


def main() -> None:
    if FULL_GRID_MARKER.exists():
        print(
            "Full-grid report artifacts are present; skip notebook table refresh "
            "to avoid replacing full-grid results with lightweight notebook excerpts."
        )
        return

    nb = json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))
    report = REPORT_PATH.read_text(encoding="utf-8")

    # Cell 183c1e2a: 4 per-query comparison tables (Q1-Q4)
    query_tables = [_table_lines(md) for md in _markdown_outputs(nb, "183c1e2a")]
    query_anchors = [
        ("Measured Query 1 runtimes:\n", "\nConclusion: Query 1", "Query 1 table"),
        ("Measured Query 2 runtimes:\n", "\nConclusion: PostgreSQL is clearly faster", "Query 2 table"),
        ("Measured Query 3 runtimes:\n", "\nConclusion: PostgreSQL wins Query 3", "Query 3 table"),
        ("Measured Query 4 runtimes:\n", "\nConclusion: MongoDB wins Query 4", "Query 4 table"),
    ]
    for table, (ab, aa, lbl) in zip(query_tables, query_anchors):
        if table:
            report = _replace_table(report, ab, aa, _compact_db_headers(table), lbl)

    # Cell f5a2c6b1: Spark Query 2 table (section 6; use spark-query2 cmd as unique anchor)
    spark_q2_mds = _markdown_outputs(nb, "f5a2c6b1")
    if spark_q2_mds:
        report = _replace_table(
            report,
            "--spark-query2 --output-dir data/spark_query2_benchmark\n```\n\nMeasured Query 2 runtimes:\n",
            "\nConclusion: MongoDB is faster in all",
            _compact_db_headers(_table_lines(spark_q2_mds[0])),
            "Spark Query 2 table",
        )

    # Cell 9810df71: Neo4j combined table — split by query name
    neo4j_mds = _markdown_outputs(nb, "9810df71")
    if neo4j_mds:
        report = _replace_table(
            report,
            "Measured graph query runtimes for Query 1, reachable stations",
            "Measured graph query runtimes for Query 2",
            _compact_graph_table(neo4j_mds[0], "reachable_stations_for_user"),
            "Neo4j Q1 table",
        )
        report = _replace_table(
            report,
            "Measured graph query runtimes for Query 2, top 3 stations",
            "\nEfficiency discussion:",
            _compact_graph_table(neo4j_mds[0], "top_3_important_stations_by_degree"),
            "Neo4j Q2 table",
        )

    # Cell 933208c7: Spark graph table
    spark_graph_mds = _markdown_outputs(nb, "933208c7")
    if spark_graph_mds:
        report = _replace_table(
            report,
            "Measured Spark graph runtimes (GraphFrames):",
            "\nEfficiency discussion:",
            _compact_spark_graph_tables(spark_graph_mds[0]),
            "Spark graph table",
        )

    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"Report saved: {REPORT_PATH}")


if __name__ == "__main__":
    main()
