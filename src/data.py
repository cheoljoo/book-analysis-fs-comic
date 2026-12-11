"""All data comes from ~/market-data-hub. Nothing here calls an outside service or touches the database."""

import datetime as dt
import sys
from pathlib import Path

HUB_PATH = Path.home() / "market-data-hub"
sys.path.insert(0, str(HUB_PATH))

from market_data_hub import Hub, filings  # noqa: E402

SINCE = dt.date(2022, 1, 1)
RECENT = dt.date(2024, 1, 1)


def open_hub():
    return Hub("book-analysis-fs-comic", description="책 '만화 재무제표'의 점검 기준을 실제 상장사에 적용하는 분석")


def collect(hub, code, today=None):
    today = today or dt.date.today()
    years = range(today.year - 4, today.year)
    stale = []

    def checked(label, result):
        if result.stale:
            stale.append(label)
        return result.rows

    fin = {"FY": {}, "Q": {}}
    for row in checked("재무제표", hub.financials("KR", code)):
        fin[row["period_type"]].setdefault(row["period_end"], {})[row["metric"]] = row["value"]
    price = checked("주가", hub.price("KR", code))
    shares = filings.shares(hub, code)
    preferred_price = None
    if (shares.get("preferred") or {}).get("issued"):
        preferred_price = checked("우선주 주가", hub.price("KR", code[:5] + "5"))[-1]["close"]
    eps = checked("EPS 컨센서스", hub.series("yahoo_eps", f"{code}.KS", dt.timedelta(days=1)))
    kis = checked("회사채 금리", hub.series("kisrating", "BBB-"))

    capital = {}
    for year in years:
        for c in filings.capital_changes(hub, code, year):
            if c["date"] >= SINCE.isoformat():
                capital[(c["date"], c["how"], c["kind"], c["quantity"])] = c
    listed = filings.filing_list(hub, code, RECENT, today)
    return {
        "code": code,
        "today": today.isoformat(),
        "company": filings.company(hub, code),
        "fy": dict(sorted(fin["FY"].items())),
        "q": dict(sorted(fin["Q"].items())),
        "separate": filings.separate(hub, code, years),
        "price": price,
        "preferred_price": preferred_price,
        "shares": shares,
        "eps": eps[-1] if eps else {},
        "k": kis[-1] if kis else {},
        "audit": filings.audit_opinions(hub, code, years),
        "rights": filings.rights_issues(hub, code, SINCE, today),
        "capital": sorted(capital.values(), key=lambda c: c["date"]),
        "filings": listed["rows"],
        "filings_truncated": listed["truncated"],
        "stale": stale,
    }
