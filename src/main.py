"""uv run python src/main.py 005930 [000660 ...]"""

import datetime as dt
import re
import sys
from pathlib import Path

import checks
import data
import report


def main(codes):
    if not codes or any(not re.fullmatch(r"\d{5}[0-9A-Z]", c) for c in codes):
        sys.exit("사용법: make report CORP='005930 000660'  (6자리 종목코드)")
    hub = data.open_hub()
    today = dt.date.today()
    results = []
    for code in codes:
        collected = data.collect(hub, code, today)
        results.append((collected, checks.run(collected)))
        print(code, collected["company"]["stock_name"], {v: sum(1 for i in results[-1][1] if i["verdict"] == v) for v in report.ICONS})
    out = Path(__file__).resolve().parents[1] / "reports"
    out.mkdir(exist_ok=True)
    path = out / f"report-{'-'.join(codes)}-{today.isoformat()}.html"
    path.write_text(report.render(results, today.isoformat()), encoding="utf-8")
    path.with_suffix(".md").write_text(report.markdown(results, today.isoformat()), encoding="utf-8")
    print(path)
    print(path.with_suffix(".md"))


if __name__ == "__main__":
    main(sys.argv[1:])
