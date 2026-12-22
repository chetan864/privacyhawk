"""Lakehouse tables.

  /path/to/delta_table  or  delta:s3://bucket/table   Delta Lake tables (current version only, so old files
                                                      that the log has removed are not counted). Local, S3, Azure
                                                      and GCS paths through delta-rs.   (privacyhawk[delta])
  spark:db.table, spark:db.*, spark:*                 Tables in the Spark catalog (Hive metastore, Unity Catalog,
                                                      Glue) from the active SparkSession, so it runs inside a
                                                      Databricks, EMR or Synapse notebook or spark-submit job.
                                                                                        (privacyhawk[spark])
"""
from pathlib import Path

from ..model import Table, safe_target


class DeltaReader:
    name = "delta"
    priority = 20  # before the folder reader, so a Delta folder is read as one table

    def can_open(self, target):
        if target.startswith("delta:"):
            return True
        return "://" not in target and (Path(target) / "_delta_log").is_dir()

    def open(self, target, open_any=None):
        try:
            from deltalake import DeltaTable
        except ImportError as e:
            raise RuntimeError("Delta tables need deltalake: pip install privacyhawk[delta]") from e
        path = target[len("delta:"):] if target.startswith("delta:") else target
        dt = DeltaTable(path)
        ds = dt.to_pyarrow_dataset()
        cols = ds.schema.names

        def rows(limit):
            n = 0
            for batch in ds.to_batches(batch_size=1000):
                for rec in batch.to_pylist():
                    if limit is not None and n >= limit:
                        return
                    n += 1
                    yield tuple("" if rec.get(c) is None else rec.get(c) for c in cols)

        label = safe_target(path) if "://" in path else Path(path).name
        return [Table(label, "", cols, rows, meta={"path": path, "delta_version": dt.version()})]


class SparkReader:
    name = "spark"
    priority = 10

    def can_open(self, target):
        return target.startswith("spark:")

    def open(self, target, open_any=None):
        try:
            from pyspark.sql import SparkSession
        except ImportError as e:
            raise RuntimeError("Spark tables need pyspark: pip install privacyhawk[spark]") from e
        spark = SparkSession.builder.appName("privacyhawk").getOrCreate()
        spec = target[len("spark:"):] or "*"
        db, _, tb = spec.rpartition(".") if "." in spec else ("*", "", spec)
        dbs = [d.name for d in spark.catalog.listDatabases()] if db in ("", "*") else [db]
        tables = []
        for d in dbs:
            for t in spark.catalog.listTables(d):
                if tb not in ("", "*") and t.name != tb:
                    continue
                if getattr(t, "isTemporary", False):
                    continue
                name = f"{d}.{t.name}"
                df = spark.table(name)
                cols = df.columns

                def rows(limit, name=name):
                    frame = spark.table(name)
                    if limit is not None:
                        frame = frame.limit(int(limit))
                    for r in frame.toLocalIterator():
                        yield tuple("" if v is None else v for v in r)

                def sampler(n, seed, name=name):
                    frame = spark.table(name)
                    total = frame.count()   # Delta and Parquet answer this from metadata
                    if total > n:
                        frame = frame.sample(withReplacement=False, fraction=min(1.0, 2.0 * n / total), seed=seed)
                    for r in frame.limit(int(n)).toLocalIterator():
                        yield tuple("" if v is None else v for v in r)

                tables.append(Table("spark", name, cols, rows, sampler=sampler,
                                    meta={"dialect": "spark", "relation": name, "spark_table": name}))
        return tables
