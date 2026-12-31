"""Minimal SEC EDGAR client: rate-limited, retried, with the required User-Agent."""
import logging
import threading
import time

import requests

log = logging.getLogger(__name__)

RETRYABLE = {429, 500, 502, 503, 504}


class EdgarClient:
    SEC = "https://www.sec.gov"
    DATA = "https://data.sec.gov"

    def __init__(self, user_agent: str, rps: float = 8.0, session=None, max_retries: int = 4):
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": user_agent, "Accept-Encoding": "gzip, deflate"})
        self.min_interval = 1.0 / rps
        self.max_retries = max_retries
        self._lock = threading.Lock()
        self._last = 0.0

    def _throttle(self) -> None:
        with self._lock:
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()

    def _get(self, url: str):
        for attempt in range(self.max_retries):
            self._throttle()
            resp = self.session.get(url, timeout=30)
            if resp.status_code == 200:
                return resp
            if resp.status_code in RETRYABLE:
                delay = 2 ** attempt
                log.warning("retryable status", extra={"url": url, "status": resp.status_code, "delay_s": delay})
                time.sleep(delay)
                continue
            resp.raise_for_status()
        raise RuntimeError(f"gave up after {self.max_retries} attempts: {url}")

    def ticker_map(self) -> dict:
        """Ticker -> CIK integer."""
        data = self._get(f"{self.SEC}/files/company_tickers.json").json()
        return {row["ticker"].upper(): int(row["cik_str"]) for row in data.values()}

    def submissions(self, cik: int) -> dict:
        return self._get(f"{self.DATA}/submissions/CIK{cik:010d}.json").json()

    def recent_filings(self, cik: int, forms) -> list:
        sub = self.submissions(cik)
        recent = sub["filings"]["recent"]
        out = []
        for i, form in enumerate(recent["form"]):
            if form.upper() in forms:
                out.append({
                    "cik": cik,
                    "company": sub.get("name", ""),
                    "form": form,
                    "accession": recent["accessionNumber"][i],
                    "filing_date": recent["filingDate"][i],
                    "primary_doc": recent["primaryDocument"][i],
                })
        return out

    def fetch_document(self, filing: dict) -> str:
        acc_nodash = filing["accession"].replace("-", "")
        url = f"{self.SEC}/Archives/edgar/data/{filing['cik']}/{acc_nodash}/{filing['primary_doc']}"
        return self._get(url).text

    def latest_atom(self, form: str, count: int = 40) -> str:
        url = (f"{self.SEC}/cgi-bin/browse-edgar?action=getcurrent"
               f"&type={form}&count={count}&output=atom")
        return self._get(url).text
