"""Build simple SVG charts from full-grid benchmark JSON artifacts."""

from __future__ import annotations

import html
import json
import math
from collections import defaultdict
from pathlib import Path


REPORTS_DIR = Path("reports")
FIGURES_DIR = REPORTS_DIR / "figures"

QUERY_LABELS = {
    "q1_trips_with_user_and_stations": "Q1 trips + user/stations",
    "q2_user_trip_stats": "Q2 user stats",
    "q3_station_trip_stats": "Q3 station stats",
    "q4_trips_with_error": "Q4 trips with ERROR",
}

GRAPH_LABELS = {
    "reachable_stations_for_user": "GQ1 reachable stations",
    "top_3_important_stations_by_degree": "GQ2 top degree stations",
}

SPARK_GRAPH_LABELS = {
    "pagerank_top_3_stations": "PageRank top 3",
    "station_connected_components": "Connected components",
}


def read_json(path: str) -> list[dict[str, object]]:
    """Read a JSON list from a benchmark artifact.

    Parameters:
        path (str): Relative path to a JSON file.

    Returns:
        list[dict[str, object]]: Parsed benchmark rows.
    """
    return json.loads(Path(path).read_text(encoding="utf-8"))


def average(values: list[float]) -> float:
    """Compute the arithmetic mean for numeric values.

    Parameters:
        values (list[float]): Values to average.

    Returns:
        float: Arithmetic mean.
    """
    return sum(values) / len(values)


def escape(value: object) -> str:
    """Escape a value for SVG text nodes.

    Parameters:
        value (object): Value to render in SVG.

    Returns:
        str: Escaped text.
    """
    return html.escape(str(value), quote=True)


def svg_header(width: int, height: int) -> list[str]:
    """Create a shared SVG header and style block.

    Parameters:
        width (int): SVG width in pixels.
        height (int): SVG height in pixels.

    Returns:
        list[str]: SVG header lines.
    """
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        "<style>",
        "text{font-family:Arial,Helvetica,sans-serif;fill:#202020}",
        ".title{font-size:22px;font-weight:700}",
        ".subtitle{font-size:13px;fill:#555}",
        ".label{font-size:13px}",
        ".small{font-size:12px;fill:#444}",
        ".axis{stroke:#d0d0d0;stroke-width:1}",
        ".grid{stroke:#ececec;stroke-width:1}",
        "</style>",
        '<rect x="0" y="0" width="100%" height="100%" fill="#ffffff"/>',
    ]


def write_svg(path: Path, lines: list[str]) -> None:
    """Write an SVG file.

    Parameters:
        path (Path): Output SVG path.
        lines (list[str]): SVG lines.

    Returns:
        None.
    """
    path.write_text("\n".join([*lines, "</svg>\n"]), encoding="utf-8")


def bar_width(value: float, max_value: float, width: int, use_log: bool) -> float:
    """Convert a value into a bar width.

    Parameters:
        value (float): Measured value.
        max_value (float): Maximum value in the plotted dataset.
        width (int): Available plot width.
        use_log (bool): Use log10 scaling when True.

    Returns:
        float: Width of the rendered bar.
    """
    if use_log:
        return width * (math.log10(value + 1) / math.log10(max_value + 1))
    return width * (value / max_value)


def grouped_bar_chart(
    path: Path,
    title: str,
    subtitle: str,
    categories: list[str],
    series: list[tuple[str, list[float], str]],
    use_log: bool = True,
) -> None:
    """Render a horizontal grouped bar chart.

    Parameters:
        path (Path): Output SVG path.
        title (str): Chart title.
        subtitle (str): Chart subtitle.
        categories (list[str]): Category labels.
        series (list[tuple[str, list[float], str]]): Series name, values, and color.
        use_log (bool): Use log10 scaling when True.

    Returns:
        None.
    """
    width = 980
    left = 245
    right = 260
    top = 86
    row_height = 82
    bar_height = 18
    plot_width = width - left - right
    height = top + len(categories) * row_height + 70
    max_value = max(value for _, values, _ in series for value in values)

    lines = svg_header(width, height)
    lines.extend(
        [
            f'<text x="34" y="34" class="title">{escape(title)}</text>',
            f'<text x="34" y="58" class="subtitle">{escape(subtitle)}</text>',
            f'<line x1="{left}" y1="{top - 18}" x2="{left + plot_width}" '
            f'y2="{top - 18}" class="axis"/>',
        ]
    )

    for i, category in enumerate(categories):
        base_y = top + i * row_height
        lines.append(f'<text x="34" y="{base_y + 22}" class="label">{escape(category)}</text>')
        for j, (name, values, color) in enumerate(series):
            value = values[i]
            y = base_y + 8 + j * 26
            w = bar_width(value, max_value, plot_width, use_log)
            lines.extend(
                [
                    f'<rect x="{left}" y="{y}" width="{w:.1f}" height="{bar_height}" '
                    f'rx="2" fill="{color}"/>',
                    f'<text x="{left + w + 8:.1f}" y="{y + 14}" class="small">'
                    f'{escape(name)}: {value:.2f} ms</text>',
                ]
            )

    legend_y = height - 34
    x = left
    for name, _, color in series:
        lines.extend(
            [
                f'<rect x="{x}" y="{legend_y - 11}" width="14" height="14" fill="{color}"/>',
                f'<text x="{x + 20}" y="{legend_y}" class="small">{escape(name)}</text>',
            ]
        )
        x += 160
    write_svg(path, lines)


def win_chart(path: Path, wins: list[tuple[str, int, int]]) -> None:
    """Render PostgreSQL vs MongoDB win counts by query.

    Parameters:
        path (Path): Output SVG path.
        wins (list[tuple[str, int, int]]): Query label, MongoDB wins, PostgreSQL wins.

    Returns:
        None.
    """
    width = 980
    left = 245
    right = 230
    top = 82
    row_height = 54
    plot_width = width - left - right
    height = top + len(wins) * row_height + 58
    lines = svg_header(width, height)
    lines.extend(
        [
            '<text x="34" y="34" class="title">Full-grid win counts</text>',
            '<text x="34" y="58" class="subtitle">36 scenarios per query; lower query time wins.</text>',
        ]
    )
    for i, (label, mongo_wins, pg_wins) in enumerate(wins):
        y = top + i * row_height
        mongo_w = plot_width * mongo_wins / 36
        pg_w = plot_width * pg_wins / 36
        lines.extend(
            [
                f'<text x="34" y="{y + 20}" class="label">{escape(label)}</text>',
                f'<rect x="{left}" y="{y}" width="{mongo_w:.1f}" height="24" fill="#4c78a8"/>',
                f'<rect x="{left + mongo_w:.1f}" y="{y}" width="{pg_w:.1f}" height="24" fill="#f58518"/>',
                f'<text x="{left + plot_width + 14}" y="{y + 17}" class="small">'
                f'MongoDB {mongo_wins} / PostgreSQL {pg_wins}</text>',
            ]
        )
    lines.extend(
        [
            f'<rect x="{left}" y="{height - 34}" width="14" height="14" fill="#4c78a8"/>',
            f'<text x="{left + 20}" y="{height - 23}" class="small">MongoDB</text>',
            f'<rect x="{left + 130}" y="{height - 34}" width="14" height="14" fill="#f58518"/>',
            f'<text x="{left + 150}" y="{height - 23}" class="small">PostgreSQL</text>',
        ]
    )
    write_svg(path, lines)


def build_db_charts() -> None:
    """Build charts for PostgreSQL vs MongoDB full-grid query benchmarks."""
    rows = read_json("data/query_benchmark_full/query_benchmark_results.json")
    by_key: dict[tuple[str, str], list[float]] = defaultdict(list)
    scenario_results: dict[tuple[int, int, int, str], dict[str, float]] = defaultdict(dict)
    for row in rows:
        query = str(row["query"])
        database = str(row["database"])
        by_key[(query, database)].append(float(row["query_ms"]))
        scenario_key = (
            int(row["users"]),
            int(row["trips"]),
            int(row["events_per_trip"]),
            query,
        )
        scenario_results[scenario_key][database] = float(row["query_ms"])

    categories = [QUERY_LABELS[query] for query in QUERY_LABELS]
    mongo_values = [average(by_key[(query, "mongodb_embedded")]) for query in QUERY_LABELS]
    pg_values = [average(by_key[(query, "postgres_tortoise")]) for query in QUERY_LABELS]
    grouped_bar_chart(
        FIGURES_DIR / "db_query_avg.svg",
        "PostgreSQL vs MongoDB query time",
        "Average over all 36 full-grid scenarios; log-scaled bars, exact ms shown.",
        categories,
        [
            ("MongoDB", mongo_values, "#4c78a8"),
            ("PostgreSQL", pg_values, "#f58518"),
        ],
    )

    wins = []
    for query in QUERY_LABELS:
        mongo_wins = 0
        pg_wins = 0
        for values in (v for k, v in scenario_results.items() if k[3] == query):
            if values["mongodb_embedded"] < values["postgres_tortoise"]:
                mongo_wins += 1
            else:
                pg_wins += 1
        wins.append((QUERY_LABELS[query], mongo_wins, pg_wins))
    win_chart(FIGURES_DIR / "db_query_wins.svg", wins)


def build_spark_query2_chart() -> None:
    """Build chart for MongoDB Query 2 vs Spark DataFrame Query 2."""
    rows = read_json("data/spark_query2_benchmark_full/spark_query2_benchmark_results.json")
    grouped_bar_chart(
        FIGURES_DIR / "spark_query2_avg.svg",
        "MongoDB in-database Query 2 vs Spark DataFrame",
        "Average over all 36 full-grid scenarios; log-scaled bars, exact ms shown.",
        ["Query 2 user trip stats"],
        [
            ("MongoDB", [average([float(row["mongodb_query2_ms"]) for row in rows])], "#4c78a8"),
            ("Spark", [average([float(row["spark_query2_ms"]) for row in rows])], "#54a24b"),
        ],
    )


def build_graph_charts() -> None:
    """Build charts for Neo4j and Spark GraphFrames full-grid benchmarks."""
    graph_rows = read_json("data/graph_query_benchmark_full/graph_query_benchmark_results.json")
    graph_values = [
        average([float(row["query_ms"]) for row in graph_rows if row["query"] == query])
        for query in GRAPH_LABELS
    ]
    grouped_bar_chart(
        FIGURES_DIR / "neo4j_graph_query_avg.svg",
        "Neo4j graph query time",
        "Average over all 36 full-grid scenarios; log-scaled bars, exact ms shown.",
        [GRAPH_LABELS[query] for query in GRAPH_LABELS],
        [("Neo4j", graph_values, "#b279a2")],
    )

    spark_rows = read_json("data/spark_graph_benchmark_full/spark_graph_benchmark_results.json")
    spark_values = [
        average([float(row["runtime_ms"]) for row in spark_rows if row["algorithm"] == algorithm])
        for algorithm in SPARK_GRAPH_LABELS
    ]
    grouped_bar_chart(
        FIGURES_DIR / "spark_graph_avg.svg",
        "Spark GraphFrames runtime",
        "Average over all 36 full-grid scenarios; log-scaled bars, exact ms shown.",
        [SPARK_GRAPH_LABELS[algorithm] for algorithm in SPARK_GRAPH_LABELS],
        [("Spark GraphFrames", spark_values, "#72b7b2")],
    )


def main() -> None:
    """Build all full-grid benchmark charts."""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    build_db_charts()
    build_spark_query2_chart()
    build_graph_charts()
    print(f"Charts written to {FIGURES_DIR}")


if __name__ == "__main__":
    main()
