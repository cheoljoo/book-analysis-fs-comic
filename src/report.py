"""One self-contained HTML file: no script, no external resource. Charts are inline SVG with hover titles."""

from html import escape

from checks import book_actions, stages

ICONS = {"충족": "✔", "주의": "▲", "위반": "✖", "판단 불가": "?", "해당 없음": "–", "정보": "ℹ"}
CLASSES = {"충족": "ok", "주의": "warn", "위반": "bad", "판단 불가": "unk", "해당 없음": "na", "정보": "info"}

CSS = """
:root{color-scheme:light dark;--bg:#fff;--card:#fff;--ink:#17181a;--sub:#5f6368;--line:#e3e3e0;--s1:#2a78d6;--s2:#eb6834}
@media (prefers-color-scheme:dark){:root{--bg:#121212;--card:#191919;--ink:#ededed;--sub:#a8a8a8;--line:#333;--s1:#3987e5;--s2:#d95926}}
body{margin:0 auto;max-width:980px;padding:20px;background:var(--bg);color:var(--ink);font:15px/1.6 system-ui,'Noto Sans KR',sans-serif}
h2{margin-top:44px;border-bottom:2px solid var(--line)}h4{margin:0 0 6px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:14px 0}
.scroll{overflow-x:auto}table{border-collapse:collapse;font-size:13px;margin:8px 0;font-variant-numeric:tabular-nums}
th,td{border:1px solid var(--line);padding:4px 8px;text-align:right}th:first-child,td:first-child{text-align:left}
.sub{color:var(--sub);font-size:13px}.v{border-radius:99px;padding:1px 9px;font-size:12px;border:1px solid;white-space:nowrap}
.ok{color:#0a7d33}.warn{color:#a05a00}.bad{color:#c62828}.unk,.na,.info{color:var(--sub)}
@media (prefers-color-scheme:dark){.ok{color:#4cc96f}.warn{color:#f0a742}.bad{color:#ff6b6b}}
svg{width:100%;height:auto;font-size:11px}svg text{fill:var(--sub)}svg .val{fill:var(--ink)}
.legend span{margin-right:14px}.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px}
a{color:var(--s1)}
"""


LEGEND = ("표시: [책] 책이 말하는 내용(풀어 씀) · (구현) 책에 수치가 없어 프로그램이 정한 값 · (현행) 책 이후 제도 · "
          "[AI 의견] 데이터와 책의 기준을 보고 AI 가 판단한 것. 단계 표는 책의 원칙을 AI 가 순서로 묶은 것이다.")
ACTION_GROUPS = (("not_holding", "갖고 있지 않다면"), ("holding", "갖고 있다면"), ("recheck", "언제 다시 볼 것인가"))


def badge(verdict):
    return f'<span class="v {CLASSES[verdict]}">{ICONS[verdict]} {verdict}</span>'


def number(v):
    return f"{v:,.0f}" if abs(v) >= 100 else f"{v:,.1f}"


def bar_chart(chart):
    W, H, left, top, bottom = 720, 230, 8, 22, 22
    values = [v for _, vs in chart["series"] for v in vs if v is not None]
    ref = chart.get("ref")
    values += [ref[0]] if ref else []
    if not values:
        return ""
    high, low = max(values + [0]), min(values + [0])
    span = (high - low) or 1
    y = lambda v: top + (high - v) / span * (H - top - bottom - 10)  # noqa: E731
    slot = (W - left * 2) / len(chart["labels"])
    n = len(chart["series"])
    width = min(46, (slot - 20) / n - 2)
    parts = [f'<line x1="0" x2="{W}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="var(--sub)" stroke-width="1"/>']
    for i, label in enumerate(chart["labels"]):
        start = left + i * slot + (slot - n * (width + 2)) / 2
        for j, (name, vs) in enumerate(chart["series"]):
            v = vs[i]
            if v is None:
                continue
            x, y0, y1 = start + j * (width + 2), y(0), y(v)
            h, r = abs(y1 - y0), min(4, abs(y1 - y0))
            d = (f"M{x:.1f},{y0:.1f}v{-(h - r):.1f}q0,{-r} {r},{-r}h{width - 2 * r:.1f}q{r},0 {r},{r}v{h - r:.1f}z" if v >= 0 else
                 f"M{x:.1f},{y0:.1f}v{h - r:.1f}q0,{r} {r},{r}h{width - 2 * r:.1f}q{r},0 {r},{-r}v{-(h - r):.1f}z")
            parts.append(f'<path d="{d}" fill="var(--s{j + 1})"><title>{escape(label)} {escape(name)}: {number(v)} {chart["unit"]}</title></path>')
            ty = y1 - 4 if v >= 0 else y1 + 12
            parts.append(f'<text class="val" x="{x + width / 2:.1f}" y="{ty:.1f}" text-anchor="middle">{number(v)}</text>')
        parts.append(f'<text x="{left + i * slot + slot / 2:.1f}" y="{H - 4}" text-anchor="middle">{escape(label)}</text>')
    if ref:
        parts.append(f'<line x1="0" x2="{W}" y1="{y(ref[0]):.1f}" y2="{y(ref[0]):.1f}" stroke="var(--ink)" stroke-dasharray="5 4"/>'
                     f'<text class="val" x="{W - 2}" y="{y(ref[0]) - 4:.1f}" text-anchor="end">{escape(ref[1])}</text>')
    legend = "" if n < 2 else '<div class="legend sub">' + "".join(
        f'<span><i style="background:var(--s{j + 1})"></i>{escape(name)}</span>' for j, (name, _) in enumerate(chart["series"])) + "</div>"
    return f'<div class="sub">{escape(chart["title"])} ({chart["unit"]})</div>{legend}<svg viewBox="0 0 {W} {H}" role="img">{"".join(parts)}</svg>'


def line_chart(chart):
    W, H, right, top, bottom = 720, 300, 150, 10, 22
    points, refs = chart["points"], [(v, n) for v, n in chart["refs"] if v > 0]
    high = max([v for _, v in points] + [v for v, _ in refs]) * 1.05
    x = lambda i: i / (len(points) - 1) * (W - right)  # noqa: E731
    y = lambda v: top + (high - v) / high * (H - top - bottom)  # noqa: E731
    parts = [f'<line x1="0" x2="{W - right}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="var(--sub)"/>']
    used = []
    for value, name in sorted(refs, reverse=True):
        label_y = max(y(value) + 4, (used[-1] + 13) if used else 12)  # keep the labels apart
        used.append(label_y)
        parts.append(f'<line x1="0" x2="{W - right}" y1="{y(value):.1f}" y2="{y(value):.1f}" stroke="var(--sub)" stroke-dasharray="5 4"/>'
                     f'<text class="val" x="{W - right + 6}" y="{label_y:.1f}">{escape(name)} {value:,.0f}</text>')
    parts.append('<polyline fill="none" stroke="var(--s1)" stroke-width="2" points="'
                 + " ".join(f"{x(i):.1f},{y(v):.1f}" for i, (_, v) in enumerate(points)) + '"/>')
    step = (W - right) / len(points)
    parts += [f'<rect x="{x(i) - step / 2:.1f}" y="0" width="{step:.2f}" height="{H - bottom}" fill="transparent"><title>{day}: {v:,.0f}원</title></rect>'
              for i, (day, v) in enumerate(points)]
    seen = set()
    for i, (day, _) in enumerate(points):
        if day[:4] not in seen and not (i == 0 and any(d[:4] != day[:4] for d, _ in points[:10])):
            seen.add(day[:4])
            parts.append(f'<text x="{x(i):.1f}" y="{H - 5}">{day[:4]}</text>')
    return f'<div class="sub">{escape(chart["title"])}</div><svg viewBox="0 0 {W} {H}" role="img">{"".join(parts)}</svg>'


def table(t):
    head = "".join(f"<th>{escape(str(h))}</th>" for h in t["head"])
    body = "".join("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in row) + "</tr>" for row in t["rows"])
    return f'<div class="scroll"><table><tr>{head}</tr>{body}</table></div>'


def card(i, code):
    parts = [f'<div class="card" id="{code}-{i["id"]}"><h4>{i["id"]} · {escape(i["title"])} {badge(i["verdict"])}</h4>',
             f'<div><b>책의 내용</b> <span class="sub">({escape(i["page"])})</span><br>{escape(i["book"])}</div>',
             f'<div><b>판단 기준</b> <span class="sub">{"(현행)" if i["id"] == "C11" else "[책]"}</span> {escape(i["rule"])}</div>',
             f'<div class="sub"><b>해 본 것</b> [{i["status"]}] {escape(i["data"])}{" · " + escape(i["formula"]) if i["formula"] else ""}</div>',
             f'<div><b>결과</b> {escape(i["result"])}</div>']
    if i["table"] and i["table"]["rows"]:
        parts.append(table(i["table"]))
    if i["chart"]:
        parts.append(line_chart(i["chart"]) if i["chart"]["kind"] == "line" else bar_chart(i["chart"]))
    return "".join(parts) + "</div>"


def final_html(d, items, judgment):
    """판단 기준(책의 흐름)과 최종 AI 판단."""
    out = [f"<h3>판단 기준과 단계별 결과</h3><p class='sub'>{LEGEND}</p><div class='scroll'><table><tr><th>단계</th><th>판단 기준</th><th>결과</th><th>걸린 항목</th></tr>"]
    out += [f"<tr><td>{s['name']}</td><td style='text-align:left'>{escape(s['rule'])}</td><td>{badge(s['verdict'])}</td><td>"
            + " ".join(f"<a href='#{d['code']}-{i}'>{i}</a>" for i in s["ids"]) + "</td></tr>" for s in stages(items)]
    out.append("</table></div><div class='card'><h4>[책] 어떤 때에 무엇을 하는가</h4><div class='scroll'><table>"
               "<tr><th>이런 때</th><th>할 일</th><th>쪽</th><th>이 회사</th></tr>")
    out += ["<tr>" + "".join(f"<td style='text-align:left'>{escape(v)}</td>" for v in row) + "</tr>" for row in book_actions(items)]
    out.append(f"</table></div></div><div class='card' id='{d['code']}-ai'><h4>[AI 의견] 최종 판단과 다음에 할 일</h4>")
    if not judgment:
        return "".join(out) + "<p class='warn'>▲ 아직 작성하지 않았다.</p></div>"
    if judgment.get("outdated"):
        out.append(f"<p class='warn'>▲ {escape(judgment['outdated'])}</p>")
    out.append(f"<p><b>{escape(judgment['final'])}</b></p><p class='sub'>작성 {escape(judgment['author'])}, {judgment['date']}. "
               "책의 기준과 위 데이터에 근거한 AI 의 의견이며 투자 권유가 아니다.</p>")
    for key, title in (("reasons", "근거"), ("counter", "반대 근거·불확실한 점"), ("check_next", "직접 확인할 것"), ("change_if", "판단이 바뀌는 조건")):
        out.append(f"<b>{title}</b><ul>" + "".join(f"<li>{escape(t)}</li>" for t in judgment.get(key, [])) + "</ul>")
    out.append("<h4>[AI 의견] 다음에 할 일</h4>")
    for key, title in ACTION_GROUPS:
        out.append(f"<b>{title}</b><ul>" + "".join(f"<li>{escape(t)}</li>" for t in judgment.get("actions", {}).get(key, [])) + "</ul>")
    return "".join(out) + "</div>"


def markdown(results, today, judgments):
    """Short result summary for a wiki: the comparison table and the flagged items. The HTML has the rest."""
    cell = lambda t: str(t).replace("|", "/")  # noqa: E731
    names = [d["company"]["stock_name"] for d, _ in results]
    out = [f"# 분석 결과: {', '.join(names)} ({today})", "",
           "책의 점검 기준을 market-data-hub 데이터에 적용한 결과다. 투자 권유가 아니며 '주의·위반'은 점검 항목에 걸렸다는 뜻이다.", "",
           "## 판정 요약", "", "| 회사 | 종가 | " + " | ".join(ICONS) + " |", "|---|---:|" + "---:|" * len(ICONS)]
    for (d, items), name in zip(results, names):
        out.append(f"| {name} ({d['code']}) | {d['price'][-1]['close']:,.0f}원 | " + " | ".join(str(sum(1 for i in items if i["verdict"] == v)) for v in ICONS) + " |")
    out += ["", "## [AI 의견] 최종 판단", "", "| 회사 | 판단 |", "|---|---|"]
    out += [f"| {name} | {cell((judgments.get(d['code']) or {}).get('final', '미작성'))} |" for (d, _), name in zip(results, names)]
    out += ["", "## 항목별 판정", "", "| 항목 | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for row, first in enumerate(results[0][1]):
        out.append(f"| {first['id']} {cell(first['title'])} | " + " | ".join(items[row]["verdict"] for _, items in results) + " |")
    for (d, items), name in zip(results, names):
        out += ["", f"## {name}", "", "### 걸린 항목", ""]
        out += [f"- **{i['id']} {i['title']}** ({i['verdict']}): {i['result']}  \n  판단 기준: {i['rule']}" for i in items if i["verdict"] in ("위반", "주의")] or ["- 없음"]
        out += ["", "### 가치평가", ""]
        out += [f"- {i['id']} {i['title']}: {i['result']}" for i in items if i["id"] in ("C30", "C31", "C35", "C36", "C38")]
        table_ = next((i["table"] for i in items if i["id"] == "C37" and i["table"] and i["table"]["rows"]), None)
        if table_:
            out += ["", "S-RIM 적정주가", "", "| " + " | ".join(table_["head"]) + " |", "|---|" + "---:|" * (len(table_["head"]) - 1)]
            out += ["| " + " | ".join(cell(v) for v in row) + " |" for row in table_["rows"]]
        out += ["", "### 판단 기준과 단계별 결과", "", LEGEND, "", "| 단계 | 판단 기준 | 결과 | 걸린 항목 |", "|---|---|---|---|"]
        out += [f"| {s['name']} | {s['rule']} | {s['verdict']} | {', '.join(s['ids']) or '-'} |" for s in stages(items)]
        judgment = judgments.get(d["code"])
        out += ["", "### [책] 어떤 때에 무엇을 하는가", "", "| 이런 때 | 할 일 | 쪽 | 이 회사 |", "|---|---|---|---|"]
        out += ["| " + " | ".join(cell(v) for v in row) + " |" for row in book_actions(items)]
        out += ["", "### [AI 의견] 최종 판단", ""]
        if not judgment:
            out.append("아직 작성하지 않았다.")
        else:
            if judgment.get("outdated"):
                out += [f"**주의: {judgment['outdated']}**", ""]
            out += [f"**{judgment['final']}**", "", f"작성 {judgment['author']}, {judgment['date']}. AI 의 의견이며 투자 권유가 아니다."]
            for key, title in (("reasons", "근거"), ("counter", "반대 근거·불확실한 점"), ("check_next", "직접 확인할 것"), ("change_if", "판단이 바뀌는 조건")):
                out += ["", f"**{title}**", ""] + [f"- {t}" for t in judgment.get(key, [])]
            out += ["", "### [AI 의견] 다음에 할 일"]
            for key, title in ACTION_GROUPS:
                out += ["", f"**{title}**", ""] + [f"- {t}" for t in judgment.get("actions", {}).get(key, [])]
        if d["stale"]:
            out += ["", f"새로 받지 못해 이전 자료를 쓴 항목: {', '.join(d['stale'])}"]
    return "\n".join(out) + "\n"


def render(results, today, judgments):
    """results: [(data, items)]."""
    names = [d["company"]["stock_name"] for d, _ in results]
    out = ['<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
           f"<title>재무제표 점검: {escape(', '.join(names))}</title><style>{CSS}</style></head><body>",
           "<h1>재무제표 점검 리포트</h1>",
           f"<p>기준 책: 『만화 재무제표 모르면 주식투자 절대로 하지마라』(상·하, 원작 사경인) · 작성 기준일 {today}</p>",
           "<p class='sub'>데이터는 모두 market-data-hub 를 통해 받았다: OpenDART(재무제표·감사의견·주식 수·증자·공시), "
           "Yahoo Finance(주가·EPS 컨센서스), 한국신용평가(BBB- 금리). 투자 권유가 아니며, '위반·주의'는 책의 점검 항목에 걸렸다는 뜻이지 위법 판단이 아니다.</p>",
           "<h2>종합 비교</h2><div class='scroll'><table><tr><th>점검 항목</th>"]
    out += [f"<th><a href='#{d['code']}'>{escape(n)}</a></th>" for (d, _), n in zip(results, names)] + ["</tr>"]
    for row in range(len(results[0][1])):
        first = results[0][1][row]
        out.append(f"<tr><td>{first['id']} {escape(first['title'])}</td>" + "".join(
            f"<td><a href='#{d['code']}-{items[row]['id']}' style='text-decoration:none'>{badge(items[row]['verdict'])}</a></td>" for d, items in results) + "</tr>")
    out.append("</table></div><h3>[AI 의견] 최종 판단</h3><ul>" + "".join(
        f"<li><a href='#{d['code']}-ai'>{escape(n)}</a>: {escape((judgments.get(d['code']) or {}).get('final', '미작성'))}</li>"
        for (d, _), n in zip(results, names)) + "</ul>")
    for (d, items), name in zip(results, names):
        counts = {v: sum(1 for i in items if i["verdict"] == v) for v in ICONS}
        flagged = [i for i in items if i["verdict"] in ("위반", "주의")]
        last = d["price"][-1]
        out.append(f"<h2 id='{d['code']}'>{escape(name)} ({d['code']})</h2>")
        out.append(f"<p>종가 {last['close']:,.0f}원 ({last['date']}) · 최근 분기 {max(d['q'])} · "
                   + " ".join(f"{badge(v)} {n}" for v, n in counts.items() if n) + "</p>")
        if d["stale"]:
            out.append(f"<p class='warn'>▲ 새로 받지 못해 이전 자료를 쓴 항목: {escape(', '.join(d['stale']))}</p>")
        out.append("<div class='card'><b>먼저 볼 항목</b><ul>" + "".join(
            f"<li><a href='#{d['code']}-{i['id']}'>{i['id']} {escape(i['title'])}</a> {badge(i['verdict'])} {escape(i['result'])}</li>" for i in flagged)
            + ("</ul></div>" if flagged else "<li>없음</li></ul></div>"))
        group = None
        for i in items:
            if i["group"] != group:
                group = i["group"]
                out.append(f"<h3>{escape(group)}</h3>")
            out.append(card(i, d["code"]))
        out.append(final_html(d, items, judgments.get(d["code"])))
        out.append("<h3>최근 주요 공시</h3><div class='scroll'><table><tr><th>일자</th><th>공시</th></tr>" + "".join(
            f"<tr><td>{f['date']}</td><td style='text-align:left'><a href='{escape(f['url'])}'>{escape(f['title'])}</a></td></tr>" for f in d["filings"][:15])
            + "</table></div>")
        links = " · ".join(f"<a href='{escape(a['url'])}'>{a['year']}</a>" for a in d["audit"])
        out.append(f"<p class='sub'>원본 확인: 사업보고서 {links}</p>")
    out.append("<h2>이 리포트의 한계</h2><ul>"
               "<li>재무제표 값은 DART 표준계정 기준 자동 추출이다. 중요한 판단 전에는 원문과 대조한다.</li>"
               "<li>주석이 필요한 항목(특수관계자, 대손충당금, 중단사업, 연결범위, 회계추정)은 '판단 불가'로 두었다.</li>"
               "<li>수치 없는 책의 기준에는 '구현 기준'이라고 적은 임의의 문턱값을 썼다.</li>"
               "<li>관리종목·상장폐지 요건은 책 시점 규정이다. 현행 상장규정은 거래소 원문으로 확인한다.</li>"
               "<li>ROE 컨센서스는 EPS 추정치를 환산한 값이라 증권사 ROE 컨센서스와 다를 수 있다. 업황 순환이 큰 회사는 S-RIM 값이 크게 흔들린다.</li></ul></body></html>")
    return "".join(out)
