from edgar_pipeline.edgar_client import EdgarClient


class FakeResp:
    def __init__(self, payload=None, status=200, text=""):
        self._payload, self.status_code, self.text = payload, status, text

    def json(self):
        return self._payload

    def raise_for_status(self):
        raise RuntimeError(self.status_code)


class FakeSession:
    def __init__(self, routes):
        self.routes, self.headers, self.calls = routes, {}, []

    def get(self, url, timeout=None):
        self.calls.append(url)
        return self.routes[url]


SUB_URL = "https://data.sec.gov/submissions/CIK0000000001.json"


def test_recent_filings_filters_forms_and_sends_user_agent():
    session = FakeSession({SUB_URL: FakeResp({
        "name": "Chip Co",
        "filings": {"recent": {
            "form": ["10-K", "4", "10-Q"],
            "accessionNumber": ["0000000001-24-000001", "0000000001-24-000002", "0000000001-24-000003"],
            "filingDate": ["2024-02-01", "2024-02-02", "2024-05-01"],
            "primaryDocument": ["a.htm", "b.htm", "c.htm"],
        }}})})
    client = EdgarClient("Test test@example.com", rps=10000, session=session)
    client.session.headers["User-Agent"] = "Test test@example.com"
    out = client.recent_filings(1, {"10-K", "10-Q"})
    assert [f["form"] for f in out] == ["10-K", "10-Q"]
    assert out[0]["company"] == "Chip Co"


def test_retries_on_429_then_succeeds(monkeypatch):
    monkeypatch.setattr("edgar_pipeline.edgar_client.time.sleep", lambda s: None)
    session = FakeSession({})
    url = "https://www.sec.gov/files/company_tickers.json"
    session.routes = {url: FakeResp(status=429)}
    seq = [FakeResp(status=429), FakeResp({"0": {"ticker": "CHIP", "cik_str": 1}})]
    session.get = lambda u, timeout=None: seq.pop(0)
    client = EdgarClient("Test test@example.com", rps=10000, session=session)
    assert client.ticker_map() == {"CHIP": 1}
