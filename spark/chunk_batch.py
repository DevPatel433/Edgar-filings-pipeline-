"""Batch path: PySpark job that parses and chunks raw filings into Parquet.
Run: spark-submit spark/chunk_batch.py 'data/raw/*/*.html' data/out/chunks
Requires the package installed on workers (pip install -e .[spark])."""
import sys
from pathlib import Path

from pyspark.sql import Row, SparkSession

from edgar_pipeline.chunk import chunk_sections
from edgar_pipeline.parse import html_to_text, split_sections


def to_rows(item):
    path, html = item
    p = Path(path)
    accession, ticker = p.stem, p.parent.name
    for c in chunk_sections(split_sections(html_to_text(html)), 300, 50):
        yield Row(accession=accession, ticker=ticker, section=c["section"], ord=c["ord"], text=c["text"])


def main(raw_glob: str, out_path: str) -> None:
    spark = SparkSession.builder.appName("edgar-chunks").getOrCreate()
    rdd = spark.sparkContext.wholeTextFiles(raw_glob).flatMap(to_rows)
    spark.createDataFrame(rdd).write.mode("overwrite").parquet(out_path)
    spark.stop()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
