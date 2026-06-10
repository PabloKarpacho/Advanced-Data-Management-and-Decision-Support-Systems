"""Spark implementations for document and graph-oriented queries."""

from __future__ import annotations

from pathlib import Path
from time import perf_counter

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

GRAPHFRAMES_PACKAGE = "graphframes:graphframes:0.8.4-spark3.5-s_2.12"


def create_spark(app_name: str = "DSS Mobility Project") -> SparkSession:
    """Create a local Spark session for the project scripts."""
    spark = (
        SparkSession.builder.appName(app_name)
        .master("local[*]")
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.driver.memory", "2g")
        .config("spark.executor.memory", "2g")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    spark.sparkContext.setCheckpointDir("/tmp/dss-spark-checkpoints")
    return spark


def create_spark_with_graphframes(app_name: str = "DSS Mobility Project") -> SparkSession:
    """Create a local Spark session configured with the GraphFrames package."""
    spark = (
        SparkSession.builder.appName(app_name)
        .master("local[*]")
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.driver.memory", "2g")
        .config("spark.executor.memory", "2g")
        .config("spark.ui.enabled", "false")
        .config("spark.jars.packages", GRAPHFRAMES_PACKAGE)
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    spark.sparkContext.setCheckpointDir("/tmp/dss-spark-checkpoints")
    return spark


def spark_document_query_2(data_dir: Path) -> dict[str, object]:
    """Run Query 2 on the document JSONL dataset using Spark DataFrames.

    Parameters:
        data_dir (Path): Directory containing mongo_trips.jsonl.

    Returns:
        dict[str, object]: Elapsed time and a small result sample.
    """
    spark = create_spark("DSS Document Query 2")
    started_at = perf_counter()
    trips = spark.read.json(str(data_dir / "mongo_trips.jsonl"))
    result = (
        trips.withColumn(
            "duration_minutes",
            (F.unix_timestamp("end_time") - F.unix_timestamp("start_time")) / F.lit(60),
        )
        .groupBy("user.user_id", "user.name", "user.surname")
        .agg(
            F.count("*").alias("trips_count"),
            F.avg("duration_minutes").alias("avg_duration_minutes"),
        )
        .orderBy("user_id")
    )
    sample = [row.asDict() for row in result.limit(20).collect()]
    elapsed_ms = (perf_counter() - started_at) * 1000
    spark.stop()
    return {"elapsed_ms": round(elapsed_ms, 2), "rows": sample}


def spark_top_stations_by_pagerank(data_dir: Path, iterations: int = 10, damping: float = 0.85) -> dict[str, object]:
    """Compute top station PageRank values using Spark DataFrames.

    Parameters:
        data_dir (Path): Directory containing trips.csv and stations.csv.
        iterations (int): Number of PageRank iterations.
        damping (float): PageRank damping factor.

    Returns:
        dict[str, object]: Elapsed time and top three station rows.
    """
    spark = create_spark("DSS Station PageRank")
    started_at = perf_counter()
    stations = spark.read.option("header", True).csv(str(data_dir / "stations.csv"), inferSchema=True)
    trips = spark.read.option("header", True).csv(str(data_dir / "trips.csv"), inferSchema=True)
    edges = trips.select(
        F.col("start_station_id").alias("src"),
        F.col("end_station_id").alias("dst"),
    ).distinct()
    ranks = stations.select(F.col("station_id").alias("id"), F.lit(1.0).alias("rank"))
    out_degree = edges.groupBy("src").agg(F.count("*").alias("degree"))

    for _ in range(iterations):
        contributions = (
            edges.join(ranks, edges.src == ranks.id)
            .join(out_degree, "src")
            .select(F.col("dst").alias("id"), (F.col("rank") / F.col("degree")).alias("contribution"))
        )
        ranks = (
            stations.select(F.col("station_id").alias("id"))
            .join(contributions.groupBy("id").agg(F.sum("contribution").alias("sum_contribution")), "id", "left")
            .select(
                "id",
                (F.lit(1 - damping) + F.lit(damping) * F.coalesce("sum_contribution", F.lit(0))).alias("rank"),
            )
        ).localCheckpoint(eager=True)

    result = (
        ranks.join(stations, ranks.id == stations.station_id)
        .select("station_id", "name", "city", "rank")
        .orderBy(F.desc("rank"))
        .limit(3)
    )
    rows = [row.asDict() for row in result.collect()]
    elapsed_ms = (perf_counter() - started_at) * 1000
    spark.stop()
    return {"elapsed_ms": round(elapsed_ms, 2), "rows": rows}


def spark_top_stations_pagerank_graphframes(
    data_dir: Path,
    reset_probability: float = 0.15,
    max_iter: int = 10,
) -> dict[str, object]:
    """Find the top-3 stations by PageRank using the GraphFrames library.

    Parameters:
        data_dir (Path): Directory containing trips.csv and stations.csv.
        reset_probability (float): Teleportation probability (1 - damping).
        max_iter (int): Maximum number of PageRank iterations.

    Returns:
        dict[str, object]: Elapsed time and top-3 station rows with pagerank scores.
    """
    from graphframes import GraphFrame  # noqa: PLC0415

    spark = create_spark_with_graphframes("DSS Station PageRank (GraphFrames)")
    started_at = perf_counter()

    stations = spark.read.option("header", True).csv(str(data_dir / "stations.csv"), inferSchema=True)
    trips = spark.read.option("header", True).csv(str(data_dir / "trips.csv"), inferSchema=True)

    vertices = stations.select(F.col("station_id").cast("string").alias("id"), "name", "city")
    edges = trips.select(
        F.col("start_station_id").cast("string").alias("src"),
        F.col("end_station_id").cast("string").alias("dst"),
    ).distinct()

    g = GraphFrame(vertices, edges)
    pr_result = g.pageRank(resetProbability=reset_probability, maxIter=max_iter)

    top3 = (
        pr_result.vertices
        .select("id", "name", "city", "pagerank")
        .orderBy(F.desc("pagerank"))
        .limit(3)
    )
    rows = [row.asDict() for row in top3.collect()]
    elapsed_ms = (perf_counter() - started_at) * 1000
    spark.stop()
    return {"elapsed_ms": round(elapsed_ms, 2), "rows": rows}


def spark_station_components_graphframes(data_dir: Path) -> dict[str, object]:
    """Compute connected components of the station graph using the GraphFrames library.

    Parameters:
        data_dir (Path): Directory containing trips.csv and stations.csv.

    Returns:
        dict[str, object]: Elapsed time and component-size rows ordered by size descending.
    """
    from graphframes import GraphFrame  # noqa: PLC0415

    spark = create_spark_with_graphframes("DSS Station Components (GraphFrames)")
    started_at = perf_counter()

    stations = spark.read.option("header", True).csv(str(data_dir / "stations.csv"), inferSchema=True)
    trips = spark.read.option("header", True).csv(str(data_dir / "trips.csv"), inferSchema=True)

    vertices = stations.select(F.col("station_id").cast("string").alias("id"), "name", "city")
    fwd = trips.select(
        F.col("start_station_id").cast("string").alias("src"),
        F.col("end_station_id").cast("string").alias("dst"),
    )
    # Undirected graph: add reverse edges so components span both directions.
    bwd = fwd.select(F.col("dst").alias("src"), F.col("src").alias("dst"))
    edges = fwd.union(bwd).distinct()

    g = GraphFrame(vertices, edges)
    result = g.connectedComponents()

    component_sizes = (
        result.groupBy("component")
        .agg(F.count("*").alias("stations_count"))
        .orderBy(F.desc("stations_count"))
        .limit(20)
    )
    rows = [row.asDict() for row in component_sizes.collect()]
    elapsed_ms = (perf_counter() - started_at) * 1000
    spark.stop()
    return {"elapsed_ms": round(elapsed_ms, 2), "rows": rows}


def spark_station_components(data_dir: Path, iterations: int = 6) -> dict[str, object]:
    """Compute connected components for the undirected station graph.

    Parameters:
        data_dir (Path): Directory containing trips.csv and stations.csv.
        iterations (int): Number of label-propagation iterations.

    Returns:
        dict[str, object]: Elapsed time and a component-size sample.
    """
    spark = create_spark("DSS Station Components")
    started_at = perf_counter()
    stations = spark.read.option("header", True).csv(str(data_dir / "stations.csv"), inferSchema=True)
    trips = spark.read.option("header", True).csv(str(data_dir / "trips.csv"), inferSchema=True)
    edges = trips.select(
        F.col("start_station_id").alias("src"),
        F.col("end_station_id").alias("dst"),
    )
    undirected_edges = edges.union(edges.select(F.col("dst").alias("src"), F.col("src").alias("dst"))).distinct()
    labels = stations.select(F.col("station_id").alias("id"), F.col("station_id").alias("component"))

    for _ in range(iterations):
        neighbor_labels = (
            undirected_edges.join(labels, undirected_edges.dst == labels.id)
            .select(F.col("src").alias("id"), "component")
            .union(labels)
        )
        labels = neighbor_labels.groupBy("id").agg(F.min("component").alias("component"))
        labels = labels.localCheckpoint(eager=True)

    result = (
        labels.groupBy("component")
        .agg(F.count("*").alias("stations_count"))
        .orderBy(F.desc("stations_count"))
        .limit(20)
    )
    rows = [row.asDict() for row in result.collect()]
    elapsed_ms = (perf_counter() - started_at) * 1000
    spark.stop()
    return {"elapsed_ms": round(elapsed_ms, 2), "rows": rows}
