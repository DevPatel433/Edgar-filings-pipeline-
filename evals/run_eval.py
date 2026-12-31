"""Retrieval eval: a question is a hit if any of the top-k citations matches the expected ticker and Item.
Usage: python evals/run_eval.py evals/questions.jsonl --k 5
Set LANGFUSE_* env vars to also log each query as a trace."""
import argparse
import json

from edgar_pipeline.config import settings
from edgar_pipeline.embed import get_embedder
from edgar_pipeline.rag import RagService
from edgar_pipeline.store import Store


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("path")
    parser.add_argument("--k", type=int, default=5)
    args = parser.parse_args()

    rag = RagService(Store(settings.db_path), get_embedder(settings.embed_model), top_k=args.k)
    with open(args.path, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    hits = 0
    for row in rows:
        res = rag.ask(row["question"], k=args.k)
        ok = any(c["ticker"] == row["ticker"] and c["section"] == row["expected_section"] for c in res["citations"])
        hits += ok
        print(json.dumps({"question": row["question"], "hit": ok}))
    print(json.dumps({"n": len(rows), "hit_rate_at_k": round(hits / max(len(rows), 1), 3), "k": args.k}))


if __name__ == "__main__":
    main()
