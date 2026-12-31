"""Usage:
  python -m edgar_pipeline.cli backfill [--tickers AAPL MSFT] [--max-per-company N]
  python -m edgar_pipeline.cli poll
  python -m edgar_pipeline.cli ask "What supply risks does Apple disclose?"
"""
import argparse
import json

from .config import settings
from .edgar_client import EdgarClient
from .embed import get_embedder
from .ingest import backfill, poll
from .logging_setup import setup_logging
from .rag import RagService
from .store import Store


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="edgar-pipeline")
    sub = parser.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("backfill")
    b.add_argument("--tickers", nargs="+", default=list(settings.watchlist))
    b.add_argument("--max-per-company", type=int, default=None)

    p = sub.add_parser("poll")
    p.add_argument("--tickers", nargs="+", default=list(settings.watchlist))

    a = sub.add_parser("ask")
    a.add_argument("question")
    a.add_argument("-k", type=int, default=5)

    args = parser.parse_args(argv)
    setup_logging()
    store = Store(settings.db_path)
    embedder = get_embedder(settings.embed_model)

    if args.cmd == "backfill":
        client = EdgarClient(settings.user_agent, rps=settings.sec_rps)
        n = backfill(client, store, embedder, args.tickers, settings.forms, settings.raw_dir,
                     args.max_per_company, settings.chunk_size, settings.chunk_overlap)
        print(json.dumps({"new_filings": n}))
    elif args.cmd == "poll":
        client = EdgarClient(settings.user_agent, rps=settings.sec_rps)
        n = poll(client, store, embedder, args.tickers, settings.forms, settings.raw_dir,
                 settings.chunk_size, settings.chunk_overlap)
        print(json.dumps({"new_filings": n}))
    elif args.cmd == "ask":
        print(json.dumps(RagService(store, embedder).ask(args.question, k=args.k), indent=2))


if __name__ == "__main__":
    main()
