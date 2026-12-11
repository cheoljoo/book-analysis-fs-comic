"""uv run python src/main.py 005930 [000660 ...]"""

import datetime as dt
import json
import re
import sys
from pathlib import Path

import checks
import data
import report


ROOT = Path(__file__).resolve().parents[1]


def load_judgment(collected):
    """judgments/<code>.json 의 AI 판단. 판단할 때의 분기가 바뀌었거나 주가가 10% 넘게 움직였으면 표시한다."""
    path = ROOT / "judgments" / f"{collected['code']}.json"
    if not path.is_file():
        return None
    judgment = json.loads(path.read_text(encoding="utf-8"))
    price, quarter = collected["price"][-1]["close"], max(collected["q"])
    if quarter != judgment["latest_q"] or abs(price / judgment["price"] - 1) > 0.1:
        judgment["outdated"] = (f"이 판단은 {judgment['latest_q']} 분기, 주가 {judgment['price']:,.0f}원 기준이다. "
                                f"지금은 {quarter}, {price:,.0f}원이라 다시 판단해야 한다.")
    return judgment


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
    judgments = {d["code"]: load_judgment(d) for d, _ in results}
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)
    path = out / f"report-{'-'.join(codes)}-{today.isoformat()}.html"
    path.write_text(report.render(results, today.isoformat(), judgments), encoding="utf-8")
    path.with_suffix(".md").write_text(report.markdown(results, today.isoformat(), judgments), encoding="utf-8")
    print(path)
    print(path.with_suffix(".md"))


if __name__ == "__main__":
    main(sys.argv[1:])
