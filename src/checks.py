"""One function per group of the book's check items. Each item records what the book says, the data and formula
used, the result and the verdict. Thresholds the book does not give are marked "구현 기준"."""

import calc

OK, WARN, BAD, UNKNOWN, NA, INFO = "충족", "주의", "위반", "판단 불가", "해당 없음", "정보"
AUTO, PART, MANUAL, NONE = "자동", "일부 자동", "수동 확인", "구현 안 함"
EOK = 1e8


def eok(value):
    return "-" if value is None else f"{value / EOK:,.0f}억"


def pct(value, digits=1):
    return "-" if value is None else f"{value * 100:.{digits}f}%"


def won(value):
    return "-" if value is None else f"{value:,.0f}원"


def item(ident, group, title, book, page, status, data="", formula="", verdict=INFO, result="", table=None, chart=None):
    return dict(id=ident, group=group, title=title, book=book, page=page, status=status, data=data, formula=formula,
                verdict=verdict, result=result, table=table, chart=chart)


def year_of(day):
    return int(day[:4])


class Company:
    """Numbers several items share."""

    def __init__(self, d):
        self.d = d
        self.fy = {year_of(k): v for k, v in d["fy"].items()}
        self.sep = d["separate"]
        self.years = sorted(self.fy)[-4:]
        self.latest_q = max(d["q"])
        self.balance = d["q"][self.latest_q]
        self.price = d["price"][-1]["close"]
        self.price_day = d["price"][-1]["date"]
        shares = d["shares"]
        common, pref = shares.get("common") or {}, shares.get("preferred") or {}
        self.common_out = common["issued"] - (common.get("treasury") or 0)
        self.pref_out = (pref.get("issued") or 0) - (pref.get("treasury") or 0)
        self.shares = self.common_out + self.pref_out  # S-RIM: 자기주식 제외, 우선주 합산
        self.market_cap = self.common_out * self.price + self.pref_out * (d["preferred_price"] or self.price)

    def get(self, year, metric):
        return self.fy.get(year, {}).get(metric)

    def ttm(self, metric):
        values = [self.d["q"][k].get(metric) for k in sorted(self.d["q"])[-4:]]
        return None if len(values) < 4 or None in values else sum(values)

    def series(self, metric, source=None):
        source = source or self.fy
        return [source.get(y, {}).get(metric) for y in self.years]

    def chart(self, title, series, unit="억원", ref=None):
        """series: [(name, [values in won])] over self.years."""
        scale = EOK if unit == "억원" else 1
        return {"kind": "bar", "title": title, "unit": unit, "labels": [str(y) for y in self.years],
                "series": [(n, [None if v is None else v / scale for v in vs]) for n, vs in series], "ref": ref}

    def table(self, rows, head=None):
        return {"head": head or ["항목"] + [str(y) for y in self.years], "rows": rows}


def warning_signs(c):
    d, out = c.d, []
    op, net, sep_op = c.series("op_income"), c.series("net_income"), c.series("op_income", c.sep)
    losses = sum(1 for v in net if v is not None and v < 0)
    out.append(item(
        "C01", "경계 신호", "장기 연속 적자", "장기 연속 적자는 가장 먼저 걸러야 할 신호. 매출이 늘어도 적자가 이어지면 망할 수 있다(디초콜릿)",
        "p.34-41", AUTO, "연결·별도 연간 영업이익, 당기순이익", "최근 4개년 중 적자 연도 수",
        BAD if losses >= 4 else WARN if losses or any(v is not None and v < 0 for v in op + sep_op) else OK,
        f"연결 당기순손실 {losses}개년, 연결 영업손실 {sum(1 for v in op if v is not None and v < 0)}개년, "
        f"별도 영업손실 {sum(1 for v in sep_op if v is not None and v < 0)}개년",
        c.table([["연결 영업이익"] + [eok(v) for v in op], ["연결 당기순이익"] + [eok(v) for v in net],
                 ["별도 영업이익"] + [eok(v) for v in sep_op]]),
        c.chart("영업이익: 연결과 별도", [("연결", op), ("별도", sep_op)])))

    raises = [x for x in d["capital"] if "유상증자" in x["how"]]
    notices = [f for f in d["filings"] if "유상증자" in f["title"] and "종속회사" not in f["title"]]
    decisions = [f for f in notices if "유상증자결정" in f["title"] and "기재정정" not in f["title"]]
    purposes = {"facility": "시설", "business_transfer": "영업양수", "operation": "운영", "debt_repayment": "채무상환", "acquire_other": "타법인 취득", "other": "기타"}
    detail = "; ".join(
        f"{x['date']} {x['method']} " + (f"신주 {x['new_shares'] / x['shares_before'] * 100:.1f}% " if x["new_shares"] and x["shares_before"] else "")
        + ", ".join(f"{purposes[n]}자금 {eok(v)}" for n, v in x["purposes"].items()) for x in d["rights"])
    out.append(item(
        "C02", "경계 신호", "반복되는 유상증자", "유상증자는 대개 악재. 반복되면 경계. 회사 설명과 기사를 믿지 말고 목적을 재무제표로 확인",
        "p.14-22 (하권)", PART, "사업보고서 증자 현황(2022~), 2024년 이후 주요 공시 제목", "유상증자 건수 (구현 기준: 1건 이상 주의). 자금 목적은 공시 원문 확인",
        WARN if raises or notices else OK,
        f"본사 유상증자: 사업보고서 증자 현황 {len(raises)}건, 2024년 이후 결정 공시 {len(decisions)}건 (정정·결과 포함 공시 {len(notices)}건). 종속회사 공시는 제외" + (f". 목적: {detail}" if detail else ""),
        {"head": ["일자", "방식", "주식", "수량", "발행가"],
         "rows": [[x["date"], x["how"], x["kind"], f"{x['quantity']:,.0f}" if x["quantity"] else "-", won(x["price"])] for x in raises]
         + [[f["date"], f["title"], "", "", ""] for f in notices[:8]]} if raises or notices else None))

    changes = [f for f in d["filings"] if any(w in f["title"] for w in ("최대주주변경", "대표이사", "상호변경"))]
    out.append(item(
        "C03", "경계 신호", "잦은 상호·대표·최대주주 변경, 사업목적 추가", "상호·대표·최대주주가 자주 바뀌고 갑자기 사업목적(바이오·에너지·자원개발)을 늘리면 피한다",
        "p.23-33", PART, "2024년 이후 거래소·주요사항 공시 제목", "해당 제목 건수 (구현 기준: 3건 이상 주의). 사업목적 변경은 정관·주총 공시 확인",
        WARN if len(changes) >= 3 else OK, f"{len(changes)}건. 사업목적 추가 여부는 자동 확인하지 않음",
        {"head": ["일자", "공시"], "rows": [[f["date"], f["title"]] for f in changes[:12]]} if changes else None))
    return out


def stability(c):
    b, out = c.balance, []
    ratio = b["current_assets"] / b["current_liabilities"]
    out.append(item(
        "C04", "재무 구조", "자산 = 부채 + 자본, 유동비율", "주식은 자본에 대한 권리. 유동비율이 100% 미만이면 유동성을 의심",
        "p.42-43", AUTO, f"{c.latest_q} 연결 재무상태표", "유동자산 / 유동부채",
        OK if ratio >= 1 else WARN, f"유동비율 {pct(ratio, 0)} (자산 {eok(b.get('assets'))}, 부채 {eok(b.get('liabilities'))}, 자본 {eok(b.get('equity'))})",
        c.table([["유동비율"] + [pct(c.get(y, "current_assets") / c.get(y, "current_liabilities"), 0) for y in c.years]]),
        c.chart("유동비율(%)", [("유동비율", [c.get(y, "current_assets") / c.get(y, "current_liabilities") * 100 for y in c.years])], "%", (100, "100%"))))

    out.append(item(
        "C05", "재무 구조", "손익의 네 단계", "매출총이익 → 영업이익(지속성) → 법인세비용차감전순이익 → 당기순이익 순으로 읽는다",
        "p.64-67", AUTO, "연결 연간 손익계산서", "4개년 추세",
        OK if c.series("op_income")[-1] > max(0, c.series("op_income")[-2]) else WARN,
        f"매출 {eok(c.series('revenue')[0])} → {eok(c.series('revenue')[-1])}, 영업이익 {eok(c.series('op_income')[0])} → {eok(c.series('op_income')[-1])}",
        c.table([[n] + [eok(v) for v in c.series(m)] for n, m in
                 (("매출액", "revenue"), ("매출원가", "cost_of_sales"), ("영업이익", "op_income"), ("법인세차감전순이익", "pretax_income"), ("당기순이익", "net_income"))]),
        c.chart("매출액", [("매출액", c.series("revenue"))])))
    return out


def listing_rules(c):
    d, out = c.d, []
    kosdaq = d["company"]["corp_cls"] == "K"
    market = "코스닥" if kosdaq else "유가증권" if d["company"]["corp_cls"] == "Y" else "기타"
    last = c.years[-1]
    sep_rev = c.sep.get(last, {}).get("revenue")
    floor = (30 if kosdaq else 50) * EOK
    out.append(item(
        "C06", "관리종목·상장폐지", "요건 1: 매출액", "유가증권 50억, 코스닥 30억 미만이면 관리종목, 2년 연속이면 상장폐지 (책 시점)",
        "p.108", AUTO, f"{last} 별도 매출액, 시장 구분({market})", f"별도 매출액 ≥ {floor / EOK:,.0f}억",
        UNKNOWN if sep_rev is None else OK if sep_rev >= floor else BAD, f"별도 매출액 {eok(sep_rev)}. 현행 기준은 상향 중(아래 C11 참고)"))

    streak = 0
    for y in sorted(c.sep):
        value = c.sep[y].get("op_income")
        streak = streak + 1 if value is not None and value < 0 else 0
    out.append(item(
        "C07", "관리종목·상장폐지", "요건 2: 장기 영업손실(별도)", "코스닥만 해당: 4년 연속 관리종목, 5년 연속 폐지(2016.6부터 실질심사). 지주회사는 연결",
        "p.108", AUTO, "별도 연간 영업이익", "최근 연도까지 이어진 영업손실 연수",
        NA if not kosdaq else BAD if streak >= 5 else WARN if streak >= 3 else OK,
        f"{market}시장. 참고: 별도 영업손실 연속 {streak}년",
        c.table([["별도 영업이익"] + [eok(v) for v in c.series("op_income", c.sep)]])))

    ratios = []
    for y in c.years:
        pretax, equity = c.get(y, "pretax_income"), c.get(y, "equity")
        ratios.append(None if pretax is None or not equity else (calc.loss_ratio(pretax, equity), -pretax))
    hits = sum(1 for r in ratios[-3:] if r and r[0] > 0.5 and r[1] >= 10 * EOK)
    out.append(item(
        "C08", "관리종목·상장폐지", "요건 3: 법인세비용차감전계속사업손실", "코스닥만 해당: 손실이 자기자본의 50%를 넘고 10억 이상인 해가 3년 중 2회면 관리종목. 비지배지분 포함",
        "p.108, 하권 p.49", AUTO, "연결 법인세비용차감전순이익, 자본총계", "손실 / 자본총계",
        NA if not kosdaq else BAD if hits >= 2 else WARN if hits else OK, f"{market}시장. 참고: 최근 3년 중 50% 초과 {hits}회",
        c.table([["손실률"] + [pct(r[0]) if r else "-" for r in ratios]])))

    owner, capital = c.balance.get("equity_owner"), c.balance.get("capital_stock")
    ratio = calc.impairment_ratio(capital, owner) if owner is not None and capital else None
    out.append(item(
        "C09", "관리종목·상장폐지", "요건 4: 자본잠식", "자본잠식률 50% 이상이면 관리종목, 전액잠식 또는 50% 2년 연속이면 폐지. 비지배지분은 뺀다",
        "p.108, 하권 p.20-28", AUTO, f"{c.latest_q} 자본금 {eok(capital)}, 지배주주지분 {eok(owner)}", "(자본금 - 지배주주지분) / 자본금",
        UNKNOWN if ratio is None else BAD if ratio >= 0.5 else WARN if ratio > 0 else OK,
        "계산 불가" if ratio is None else "자본잠식 없음 (지배주주지분이 자본금의 " + f"{owner / capital:,.0f}배)" if ratio <= 0 else f"자본잠식률 {pct(ratio)}"))

    ytd = [d["q"][k].get("pretax_income") for k in sorted(d["q"]) if year_of(k) == year_of(c.latest_q)]
    year_loss = max(-sum(v for v in ytd if v is not None), 0)
    base = c.get(year_of(c.latest_q) - 1, "equity")
    out.append(item(
        "C10", "관리종목·상장폐지", "간편 점검: 올해 적자 > 작년 말 자기자본의 1/3", "올해 적자가 작년 말 자기자본의 1/3을 넘으면 계속사업손실률이 50%를 넘는다",
        "하권 p.50", AUTO, f"{year_of(c.latest_q)}년 누적 법인세차감전손익, 전년 말 자본총계", "누적 손실 > 자본총계/3",
        UNKNOWN if not base else BAD if year_loss > base / 3 else OK, f"올해 누적 손실 {eok(year_loss)}, 기준 {eok(base / 3 if base else None)}"))

    out.append(item(
        "C11", "관리종목·상장폐지", "현행 추가: 시가총액 요건 (책에 없음)", "책 이후 제도 변경 참고. 유가증권시장 시가총액 기준 2026.7 300억, 2027.1 500억 예정. 매출 기준도 단계 상향, 반기 완전자본잠식 요건 추가",
        "현행 (2026-12-11 검색, 원문 확인 필요)", PART, "시가총액(보통주+우선주, 자기주식 제외)", "시가총액 ≥ 500억",
        OK if c.market_cap >= 500 * EOK else BAD, f"시가총액 {eok(c.market_cap)}"))

    late = [f for f in d["filings"] if "감사보고서" in f["title"]]
    out.append(item(
        "C12", "관리종목·상장폐지", "아슬아슬한 잠정실적, 감사보고서 제출 지연", "기준을 겨우 넘긴 잠정실적은 감사에서 뒤집히기 쉽다. 감사보고서 지연은 강한 경고(아큐픽스, 자연과환경)",
        "p.110-119, 하권 p.60", PART, "2024년 이후 공시 제목, 요건 대비 여유", "'감사보고서' 관련 공시 유무",
        WARN if any("지연" in f["title"] or "미제출" in f["title"] for f in late) else OK,
        f"감사보고서 지연·미제출 공시 {'있음' if any('지연' in f['title'] or '미제출' in f['title'] for f in late) else '없음'}",
        {"head": ["일자", "공시"], "rows": [[f["date"], f["title"]] for f in late[:6]]} if late else None))

    quarters = [d["q"][k].get("revenue") for k in sorted(d["q"])[-4:]]
    par = capital / ((d["shares"]["common"]["issued"]) + (d["shares"].get("preferred", {}).get("issued") or 0)) if capital else None
    smallest = min(v for v in quarters if v is not None)
    out.append(item(
        "C13", "관리종목·상장폐지", "초보자가 피할 종목", "코스닥 3년 연속 영업손실, 분기 매출 10억 미만, 액면가 이하 주식, 자본잠식 우려 종목",
        "p.125-132", AUTO, "분기 매출, 주가, 자본금 ÷ 발행주식 수(액면가 근사)", "세 가지 중 해당 여부",
        WARN if smallest < 10 * EOK or (par and c.price <= par) or (kosdaq and streak >= 3) else OK,
        f"최근 4개 분기 최소 매출 {eok(smallest)}, 주가 {won(c.price)}, 액면가 근사 {won(par)}"))
    return out


def intent(c):
    d, out = c.d, []
    gap = [(y, c.sep[y]["op_income"], c.get(y, "op_income")) for y in c.years
           if y in c.sep and "op_income" in c.sep[y] and c.get(y, "op_income") is not None]
    flips = [y for y, s, cons in gap if (s < 0) != (cons < 0)]
    out.append(item(
        "C14", "숫자 속 의도", "별도와 연결의 괴리 (올림픽종목)", "자회사에 팔아 별도 이익을 만들면 별도는 흑자, 연결은 적자. 4년마다 흑자 패턴을 의심",
        "p.180-196", AUTO, "연도별 별도·연결 영업이익", "부호가 다른 연도 (구현 기준: 1개라도 있으면 주의)",
        WARN if flips else OK, f"부호가 다른 연도: {', '.join(map(str, flips)) or '없음'}",
        c.table([["별도"] + [eok(v) for v in c.series("op_income", c.sep)], ["연결"] + [eok(v) for v in c.series("op_income")]])))

    shares_of_owner = [None if not c.get(y, "equity") or c.get(y, "equity_owner") is None else c.get(y, "equity_owner") / c.get(y, "equity") for y in c.years]
    out.append(item(
        "C15", "숫자 속 의도", "지배주주 몫으로 보기", "연결은 지분율과 무관하게 자회사를 100% 합산한다. 이익과 순자산은 지배주주순이익·지배주주지분으로 본다",
        "p.140-151", AUTO, "연결 당기순이익·지배주주순이익, 자본총계·지배주주지분", "지배주주 몫 / 전체",
        OK if shares_of_owner[-1] and shares_of_owner[-1] >= 0.8 else WARN,
        f"최근 지배주주지분 비중 {pct(shares_of_owner[-1])}",
        c.table([["당기순이익"] + [eok(v) for v in c.series("net_income")], ["지배주주순이익"] + [eok(v) for v in c.series("net_income_owner")],
                 ["지배주주지분 비중"] + [pct(v) for v in shares_of_owner]])))

    out.append(item("C16", "숫자 속 의도", "연결범위 변동", "매출 증가가 연결범위 변동 때문인지 확인", "p.140-151", MANUAL,
                    verdict=UNKNOWN, result="사업보고서 주석 '연결대상 종속기업의 변동'에서 확인 필요"))
    op_ttm, pre_ttm = c.ttm("op_income"), c.ttm("pretax_income")
    outside = None if op_ttm is None or pre_ttm is None else pre_ttm - op_ttm
    large = outside is not None and abs(outside) > 0.15 * abs(op_ttm)
    quarters = sorted(d["q"])[-4:]
    out.append(item(
        "C17", "숫자 속 의도", "이익에 섞인 일회성 손익", "영업이익은 지속성이 있어 중요하다. 처분이익 등 일회성 이익을 섞으려는 의도를 살핀다",
        "p.64-67, 152-173", PART, "최근 4개 분기 영업이익, 법인세차감전순이익", "영업 밖 손익 = 세전이익 − 영업이익 (구현 기준: 영업이익의 15% 초과면 주의)",
        UNKNOWN if outside is None else WARN if large else OK,
        f"최근 4개 분기 영업이익 {eok(op_ttm)}, 영업 밖 손익 {eok(outside)}. 내역과 처분이익 여부는 주석 확인",
        {"head": ["분기"] + quarters, "rows": [["영업이익"] + [eok(d["q"][k].get("op_income")) for k in quarters],
                                              ["영업 밖 손익"] + [eok(d["q"][k].get("pretax_income", 0) - d["q"][k].get("op_income", 0)) for k in quarters]]}))
    out.append(item("C18", "숫자 속 의도", "특수관계자 거래", "특수관계자 매출 급증은 이익 만들기의 단서(보타바이오)", "p.191-193", MANUAL,
                    verdict=UNKNOWN, result="감사보고서 주석 '특수관계자 거래'에서 확인 필요"))

    spikes, rows = [], []
    for y in sorted({year_of(k) for k in d["q"]}):
        q = [d["q"].get(f"{y}-{m}", {}).get("revenue") for m in ("03-31", "06-30", "09-30", "12-31")]
        if None in q:
            continue
        ratio4 = q[3] / (sum(q[:3]) / 3)
        rows.append([str(y)] + [eok(v) for v in q] + [f"{ratio4:.2f}배"])
        if ratio4 > 1.3:
            spikes.append(y)
    out.append(item(
        "C19", "숫자 속 의도", "4분기 매출 급증", "기준 매출을 채우려 4분기에 갑자기 매출이 늘거나 없던 상품매출이 생긴다(아이메카)",
        "p.200-212", PART, "분기 매출액", "4분기 / 1~3분기 평균 (구현 기준: 1.3배 초과면 주의). 상품매출 구분은 주석 확인",
        WARN if spikes else OK, f"1.3배 초과 연도: {', '.join(map(str, spikes)) or '없음'}",
        {"head": ["연도", "1분기", "2분기", "3분기", "4분기", "4분기/평균"], "rows": rows}))

    y0, y1 = c.years[-2], c.years[-1]
    rev_g = c.get(y1, "revenue") / c.get(y0, "revenue") - 1
    rec_g = c.get(y1, "receivables") / c.get(y0, "receivables") - 1
    latest_rec = c.balance.get("receivables")
    before = f"{year_of(c.latest_q) - 1}{c.latest_q[4:]}"
    q_now, q_old = c.balance, d["q"].get(before, {})
    q_gap = None
    if all(q.get(m) for q in (q_now, q_old) for m in ("revenue", "receivables")):
        q_gap = (q_now["receivables"] / q_old["receivables"]) - (q_now["revenue"] / q_old["revenue"])
    quarter_note = "" if q_gap is None else (
        f" 최근 분기(전년 동기 대비) 매출 {pct(q_now['revenue'] / q_old['revenue'] - 1)}, 매출채권 {pct(q_now['receivables'] / q_old['receivables'] - 1)} 증가")
    out.append(item(
        "C20", "숫자 속 의도", "밀어내기: 매출보다 빠른 매출채권 증가", "할인·결제기한 연장으로 밀어내면 매출보다 매출채권이 많이 는다(경원산업)",
        "p.220-227", AUTO, "연결 매출액, 매출채권", "매출채권 증가율 - 매출 증가율 (구현 기준: 20%p 초과면 주의)",
        WARN if rec_g - rev_g > 0.2 or (q_gap or 0) > 0.2 else OK,
        f"{y1}년 매출 {pct(rev_g)} 증가, 매출채권 {pct(rec_g)} 증가. {c.latest_q} 매출채권 {eok(latest_rec)}." + quarter_note,
        c.table([["매출채권"] + [eok(v) for v in c.series("receivables")],
                 ["매출채권/매출"] + [pct(c.get(y, "receivables") / c.get(y, "revenue")) for y in c.years]])))

    cost = [None if c.get(y, "cost_of_sales") is None else c.get(y, "cost_of_sales") / c.get(y, "revenue") for y in c.years]
    out.append(item(
        "C21", "숫자 속 의도", "원가율 상승·역전", "원가율이 오르거나 원가가 매출을 넘으면 밀어내기·끼어들기를 의심",
        "p.224-226", AUTO, "연결 매출원가, 매출액", "매출원가 / 매출액 (구현 기준: 전년 대비 5%p 상승 또는 100% 이상이면 주의)",
        UNKNOWN if None in cost[-2:] else WARN if cost[-1] - cost[-2] > 0.05 or cost[-1] >= 1 else OK,
        f"원가율 {pct(cost[-2])} → {pct(cost[-1])}",
        c.table([["원가율"] + [pct(v) for v in cost]]),
        c.chart("원가율(%)", [("원가율", [None if v is None else v * 100 for v in cost])], "%")))

    out.append(item("C22", "숫자 속 의도", "대손충당금과 연체 매출채권", "매출채권은 대손충당금과 연체기간별 내역까지 본다", "p.231-234", MANUAL,
                    verdict=UNKNOWN, result="감사보고서 주석 '매출채권'의 손실충당금·연령분석 확인 필요"))
    out.append(item("C23", "숫자 속 의도", "중단사업손익 분리", "중단사업손익은 계속사업과 분리해서 본다", "p.228-230", MANUAL,
                    verdict=UNKNOWN, result="hub 에 중단사업손익 항목이 없음. 손익계산서에서 확인 필요"))

    ocf, net = c.ttm("ocf"), c.ttm("net_income")
    out.append(item(
        "C24", "숫자 속 의도", "이익과 현금흐름의 차이", "이익과 현금흐름이 크게 다르면 이유를 확인", "p.141-144", AUTO,
        "최근 4개 분기 합 영업현금흐름, 당기순이익", "영업현금흐름 < 당기순이익이면 주의 (구현 기준)",
        UNKNOWN if ocf is None or net is None else WARN if ocf < net else OK, f"영업현금흐름 {eok(ocf)}, 당기순이익 {eok(net)}",
        c.table([["영업현금흐름"] + [eok(v) for v in c.series("ocf")], ["당기순이익"] + [eok(v) for v in c.series("net_income")]]),
        c.chart("당기순이익과 영업현금흐름", [("당기순이익", c.series("net_income")), ("영업현금흐름", c.series("ocf"))])))
    return out


def capital_and_audit(c):
    d, out = c.d, []
    common = d["shares"]["common"]
    room = 1 - common["issued"] / common["authorized"] if common.get("authorized") else None
    out.append(item(
        "C25", "증자·감자", "발행 가능 주식 수(수권주식수) 여력", "정관의 발행 가능 주식 수가 모자라면 필요한 증자를 제때 못 한다(삼성엔지니어링)",
        "하권 p.29-34", AUTO, f"{d['shares']['as_of']} 보통주 발행·발행가능 주식 수", "1 - 발행주식 / 발행가능주식 (구현 기준: 20% 미만 주의)",
        UNKNOWN if room is None else WARN if room < 0.2 else OK,
        f"발행 {common['issued']:,.0f}주 / 한도 {common.get('authorized') or 0:,.0f}주, 여력 {pct(room)}. 자기주식 {common.get('treasury') or 0:,.0f}주"))

    cuts = [x for x in d["capital"] if "감자" in x["how"]]
    cut_notices = [f for f in d["filings"] if "감자" in f["title"] and "종속회사" not in f["title"]]
    out.append(item(
        "C26", "증자·감자", "감자 이력", "감자는 자본잠식 해소나 증자 사전작업에 쓰인다. 자본총계는 그대로, 자본금만 줄어든다",
        "하권 p.37-46", AUTO, "증자·감자 현황(2022~), 공시 제목", "감자 건수 (자기주식 소각은 자본금 감자와 구분)",
        WARN if cuts or cut_notices else OK, f"감자 {len(cuts)}건, 감자 공시 {len(cut_notices)}건",
        {"head": ["일자", "내용"], "rows": [[x["date"], x["how"]] for x in cuts] + [[f["date"], f["title"]] for f in cut_notices]}
        if cuts or cut_notices else None))

    audit = sorted(d["audit"], key=lambda a: a["year"])
    rows = [[str(a["year"]), a["auditor"], a["opinion"], (a["emphasis"] or a["special"] or "-")[:200]] for a in audit]
    latest = audit[-1] if audit else None
    clean = latest and "적정" in latest["opinion"] and "부적정" not in latest["opinion"]
    out.append(item(
        "C27", "감사의견", "감사의견 종류", "적정·한정·부적정·의견거절. 의견은 회사가 좋은지가 아니라 재무제표를 믿어도 되는지를 말한다",
        "하권 p.72-106", AUTO, "각 연도 사업보고서의 감사의견", "최근 연도가 적정인가",
        UNKNOWN if not latest else OK if clean else BAD, f"{latest['year']}년 {latest['auditor']} {latest['opinion']}" if latest else "자료 없음",
        {"head": ["사업연도", "감사인", "의견", "강조·특기사항"], "rows": rows}))

    notes = (latest["emphasis"] + latest["special"]) if latest else ""
    going = "계속기업" in notes.replace(" ", "")
    out.append(item(
        "C28", "감사의견", "강조사항과 계속기업 불확실성", "적정의견이어도 계속기업 불확실성이 있으면 위험(책 통계: 그중 평균 17%가 2년 안에 상장폐지)",
        "하권 p.77-83, 111-112", AUTO, "최근 연도 강조사항·특기사항", "'계속기업' 문구 → 위반, 그 밖의 강조사항 → 주의",
        UNKNOWN if not latest else BAD if going else WARN if notes else OK,
        "계속기업 불확실성 있음" if going else notes[:300] or "최근 연도 강조·특기사항 없음"))
    out.append(item(
        "C29", "감사의견", "핵심감사사항 읽기", "감사인이 특히 중요하게 본 항목. 어디에 추정과 판단이 많은지 알 수 있다",
        "하권 p.85-95", AUTO, "최근 연도 핵심감사사항", "원문 표시", INFO, latest["key_matters"] if latest else "-"))
    return out


def valuation(c):
    d, out = c.d, []
    net, equity = c.ttm("net_income_owner"), c.balance["equity_owner"]
    per = c.market_cap / net if net and net > 0 else None
    pbr = c.market_cap / equity
    ocf, rev = c.ttm("ocf"), c.ttm("revenue")
    pcr = c.market_cap / ocf if ocf and ocf > 0 else None
    psr = c.market_cap / rev
    basis = f"시가총액 {eok(c.market_cap)} ({c.price_day} 종가), 최근 4개 분기"
    times = lambda v: "-" if v is None else f"{v:,.1f}배"  # noqa: E731
    for ident, name, book, page, value, formula, data in (
            ("C30", "PER", "원금 회수 연수. 이익은 회계 가정에 따라 변한다", "p.139, 166-170", per, "시가총액 / 지배주주순이익", f"순이익 {eok(net)}"),
            ("C31", "PBR", "순자산 대비 가격. 장부가가 실제 가치와 다를 수 있다", "p.140-141", pbr, "시가총액 / 지배주주지분", f"지분 {eok(equity)}"),
            ("C32", "PCR", "현금흐름 대비 가격. 이익과 차이가 나면 이유를 확인", "p.141-144", pcr, "시가총액 / 영업현금흐름", f"영업현금흐름 {eok(ocf)}"),
            ("C33", "PSR", "이익이 아직 없는 기업에 쓰는 지표", "p.145-146", psr, "시가총액 / 매출액", f"매출 {eok(rev)}")):
        out.append(item(ident, "가치평가 지표", name, book + ". 상대가치법은 비교 대상에 따라 결론이 바뀐다", page, AUTO, basis + ", " + data, formula,
                        INFO, times(value) if value else "계산 불가(분모가 0 이하)"))

    k = d["k"]["5Y"] / 100 if d["k"].get("5Y") else calc.K_BOOK
    past = [c.get(y, "net_income_owner") / ((c.get(y, "equity_owner") + c.get(y - 1, "equity_owner")) / 2) for y in c.years[-3:]
            if c.get(y, "net_income_owner") is not None and c.get(y, "equity_owner") and c.get(y - 1, "equity_owner")]
    by_id = {i["id"]: i for i in out}
    if past:
        fair = calc.roe_by_trend(past)[0] / k if len(past) == 3 else past[-1] / k
        by_id["C31"]["verdict"] = OK if pbr <= fair else WARN
        by_id["C31"]["result"] = (f"PBR {pbr:.1f}배, 과거 실적 ROE 가 정당화하는 PBR(ROE/k) {fair:.1f}배" if fair > 0 else
                                  f"PBR {pbr:.1f}배. 과거 ROE 가 0 이하라 어떤 PBR 도 정당화되지 않는다")
    if per and pcr:
        by_id["C32"]["verdict"] = OK if pcr <= per else WARN
        by_id["C32"]["result"] = f"PCR {pcr:.1f}배, PER {per:.1f}배 (PCR 이 PER 보다 낮으면 이익이 현금으로 들어온다)"
    elif pcr:
        by_id["C32"]["verdict"], by_id["C32"]["result"] = WARN, f"PCR {pcr:.1f}배, 순손실이라 PER 과 비교할 수 없다. 이익과 현금흐름이 다른 이유 확인"
    if per:
        by_id["C33"]["verdict"], by_id["C33"]["result"] = NA, f"PSR {psr:.1f}배. 이익이 있는 회사라 참고만 한다"
    eps0, eps1 = d["eps"].get("current_year_eps"), d["eps"].get("forward_eps")
    growth = (eps1 / eps0 - 1) * 100 if eps0 and eps1 and eps0 > 0 else None
    forward_per = c.price / eps0 if eps0 and eps0 > 0 else None
    peg = calc.pegr(forward_per, growth) if forward_per and growth else None
    out.append(item(
        "C34", "가치평가 지표", "PEGR (성장성 반영)", "PER 60은 이익이 연 60%씩 늘어야 비싸지 않다. 과거의 높은 성장률이 꺾였는지 확인",
        "p.168-170", AUTO, f"올해 EPS 컨센서스 {won(eps0)}, 내년 {won(eps1)} (yfinance, {d['eps'].get('date', '-')})",
        "(주가 / 올해 EPS) / EPS 증가율(%). 1 이하면 비싸지 않음",
        UNKNOWN if peg is None or growth > 100 else OK if peg <= 1 else WARN,
        "계산 불가" if peg is None else f"이익 증가율 {growth:.0f}% 는 전년 이익이 작아서 생긴 값(구현 기준: 100% 초과)이라 판단에 쓰지 않는다. 예상 PER {forward_per:.1f}배" if growth > 100 else f"예상 PER {forward_per:.1f}배, 성장률 {growth:.0f}%, PEGR {peg:.2f}. 한 해 성장률이라 경기 순환 업종은 크게 흔들린다"))

    owner_roe, years = [], c.years[-3:]
    for y in years:
        profit, now, before = c.get(y, "net_income_owner"), c.get(y, "equity_owner"), c.get(y - 1, "equity_owner")
        owner_roe.append(None if profit is None or not now or not before else profit / ((now + before) / 2))
    trend = calc.roe_by_trend(owner_roe) if None not in owner_roe else None
    last_equity = c.get(c.years[-1], "equity_owner")
    consensus = eps0 * c.shares / ((last_equity + equity) / 2) if eps0 else None
    roe, how = (consensus, "컨센서스 EPS 환산") if consensus is not None else trend if trend else (None, "계산 불가")
    out.append(item(
        "C35", "S-RIM", "ROE 추정", "컨센서스 우선. 없으면 추세면 마지막 값, 아니면 3:2:1 가중평균. 예측할 수 없으면 모르는 기업이니 사지 않는다",
        "p.256-260", PART, "지배주주순이익/평균 지배주주지분(3개년), EPS 컨센서스",
        f"컨센서스 환산 ROE = EPS × 주식 수 / 평균(전년 말, {c.latest_q}) 지분 (환산 방식은 구현 기준)",
        UNKNOWN if roe is None else WARN if trend and (consensus is None or trend[0] <= 0 or not 0.5 <= consensus / trend[0] <= 2) else OK,
        f"컨센서스 환산 {pct(consensus)}, 과거 규칙 {pct(trend[0]) if trend else '-'} ({trend[1] if trend else '-'}). 적용: {how}",
        {"head": ["구분"] + [str(y) for y in years], "rows": [["실적 ROE"] + [pct(v) for v in owner_roe]]},
        {"kind": "bar", "title": "ROE(%)와 요구수익률", "unit": "%", "labels": [str(y) for y in years] + (["올해(컨센서스)"] if consensus else []),
         "series": [("ROE", [None if v is None else v * 100 for v in owner_roe] + ([consensus * 100] if consensus else []))],
         "ref": ((d["k"].get("5Y") or calc.K_BOOK * 100), f"요구수익률 k {d['k'].get('5Y') or calc.K_BOOK * 100:.2f}%")}))

    out.append(item(
        "C36", "S-RIM", "요구수익률 k", "CAPM 대신 BBB- 5년 회사채 금리(책 시점 8.05%). 위험한 종목은 할인율을 올리지 말고 제외",
        "p.261-279", AUTO, f"한국신용평가 BBB- 5년 ({d['k'].get('date', '-')})", "k = BBB- 5년 금리", INFO,
        f"현행 k = {pct(k, 2)} (책 {pct(calc.K_BOOK, 2)})"))

    scenarios = (("ω=0.8 매수가격", 0.8), ("ω=0.9 적정가격(1/3 매도)", 0.9), ("영원히 지속, 매도가격", None))
    rows, prices = [], {}
    for roe_name, value in (("컨센서스 환산", consensus), ("과거 규칙", trend[0] if trend else None)):
        for rate_name, rate in (("현행 k", k), ("책 k", calc.K_BOOK)):
            if value is None:
                continue
            line = [calc.srim(equity, value, rate, w) / c.shares for _, w in scenarios]
            rows.append([f"{roe_name} ROE {pct(value)}, {rate_name} {pct(rate, 2)}"] + [won(max(v, 0)) for v in line])
            prices[(roe_name, rate_name)] = line
    main = prices.get(("컨센서스 환산", "현행 k")) or prices.get(("과거 규칙", "현행 k"))
    out.append(item(
        "C37", "S-RIM", "S-RIM 적정주가", "기업가치 = B0 + B0×(ROE−k)/k. 초과이익 감소는 ω/(1+k−ω). ROE < k 면 PBR 1 미만도 비쌀 수 있다",
        "p.220-253, 280-282", AUTO, f"B0 = {c.latest_q} 지배주주지분 {eok(equity)}, 주식 수 {c.shares:,.0f}주 (자기주식 제외, 우선주 합산)",
        "(B0 + B0×(ROE−k)×ω/(1+k−ω)) / 주식 수", INFO if main else UNKNOWN,
        "ROE 가정에 따라 값이 크게 다르다. 표의 네 줄을 함께 본다",
        {"head": ["가정"] + [n for n, _ in scenarios], "rows": rows}))

    verdict, result = UNKNOWN, "ROE 를 추정하지 못함"
    chart = None
    if main and (consensus if consensus is not None else trend[0]) < k:
        verdict = WARN
        result = (f"ROE 가 요구수익률 k {pct(k, 2)} 보다 낮아 초과이익이 없다. 매수·적정·매도 구간을 나눌 수 없다 "
                  f"(초과이익이 지속되면 {won(max(main[2], 0))}, 현재 {won(c.price)})")
    elif main:
        buy, fair, sell = main
        zone = "매수가격 아래" if c.price < buy else "매수~적정 사이" if c.price < fair else "적정~매도 사이" if c.price < sell else "매도가격 위"
        verdict = OK if c.price < buy else WARN
        other = prices.get(("과거 규칙", "현행 k"))
        result = f"현재 {won(c.price)}: {zone} (컨센서스 ROE, 현행 k)."
        if other:
            result += f" 과거 실적 ROE 로 보면 매수 {won(max(other[0], 0))} / 매도 {won(max(other[2], 0))}"
            if c.price >= other[0] and c.price < buy:
                verdict, result = WARN, result + ". 두 가정의 결론이 다르다"
        chart = {"kind": "line", "title": "5년 주가와 S-RIM 가격대(현재 시점 계산값)", "unit": "원",
                 "points": [(p["date"], p["close"]) for p in d["price"]][::5] + [(c.price_day, c.price)],
                 "refs": [(buy, "매수(0.8)"), (fair, "적정(0.9)"), (sell, "매도(지속)")]}
    now_pbr = c.price * c.shares / equity
    result += (f". 지금 주가(PBR {now_pbr:.1f}배)가 정당화되려면 ROE 가 {pct(calc.implied_roe(now_pbr, k, 0.8))}(ω=0.8) / "
               f"{pct(calc.implied_roe(now_pbr, k))}(지속) 이어야 한다")
    levels = {name: line for (name, rate), line in prices.items() if rate == "현행 k"}
    below_k = bool(main) and (consensus if consensus is not None else trend[0]) < k
    out.append(item(
        "C38", "S-RIM", "지금 가격은 어느 구간인가", "예측하지 말고 대응한다. 매수가격보다 싸면 매수, 적정가격에서 1/3, 매도가격에서 1/3 더 매도",
        "p.283-295", AUTO, f"{c.price_day} 종가, C37 의 가격", "주가와 가격대 비교", verdict, result, None, chart))
    out[-1].update(levels=levels, below_k=below_k)

    closes = [p["close"] for p in d["price"]]
    years_held = (len(closes) - 1) / 245
    peak, worst = closes[0], 0
    for v in closes:
        peak = max(peak, v)
        worst = min(worst, v / peak - 1)
    out.append(item(
        "C39", "손실 관리", "기하평균 수익률과 큰 손실", "수익률은 기하평균으로 본다. 50% 손실은 100%를 벌어야 회복. 과거 최고가는 가치가 아니다",
        "p.70-91", AUTO, f"{d['price'][0]['date']} ~ {c.price_day} 종가", "(끝/처음)^(1/년) − 1, 고점 대비 최대 낙폭", WARN if worst <= -0.5 else OK,
        f"연평균(기하) {pct(calc.geometric_return(closes[0], closes[-1], years_held))}, 최대 낙폭 {pct(worst)}, "
        f"고점 대비 현재 {pct(closes[-1] / max(closes) - 1)}"))
    out.append(item("C40", "속지 않기", "회계 추정(감가상각·재고·충당금) 변경", "회계처리는 기업가치를 바꾸지 않는다. 내용연수 변경 등으로 늘린 이익에 속지 않는다",
                    "p.254-255", MANUAL, verdict=UNKNOWN, result="감사보고서 주석의 회계정책·추정 변경 확인 필요"))
    out.append(item("C41", "속지 않기", "상대가치법·DCF·목표주가", "상대가치법과 DCF는 가정에 따라 몇 배씩 달라진다. 목표주가는 주가를 따라 오르기 쉽다. 저자는 쓰지 않는다",
                    "p.149-205", NONE, verdict=NA, result="책이 쓰지 말라고 하므로 구현하지 않음"))
    return out


# 항목마다 "어떻게 판단하는가". 책에 수치가 없는 문턱값은 (구현) 으로 표시
RULES = {
    "C01": "4년 연속 적자 → 위반(피한다). 한 해라도 적자(별도 포함) → 주의, 원인과 회복 여부를 본다. 없으면 충족",
    "C02": "유상증자가 있으면 주의. 자금 목적이 운영·채무상환이면 나쁜 신호, 시설투자면 이익으로 이어지는지 본다. 없으면 충족",
    "C03": "상호·대표·최대주주 변경이 잦으면(구현: 3건 이상) 주의. 정기 인사인지 경영권 변동인지 내용을 읽는다",
    "C04": "유동비율 100% 미만이면 유동성 의심(주의), 이상이면 충족",
    "C05": "영업이익이 흑자이고 전년보다 늘면 충족, 줄거나 적자면 주의. 영업이익(지속성)을 순이익보다 먼저 본다",
    "C06": "시장 기준 매출액 미달이면 관리종목(위반) → 피한다",
    "C07": "코스닥: 4년 연속 영업손실 관리, 5년 폐지. 3년 연속이면 주의. 유가증권은 해당 없음",
    "C08": "코스닥: 손실률 50% 초과가 3년 중 2회면 위반, 1회면 주의. 유가증권은 해당 없음",
    "C09": "잠식률 50% 이상 위반, 0 초과 주의, 잠식 없으면 충족",
    "C10": "올해 누적 손실이 작년 말 자본의 1/3 을 넘으면 위반",
    "C11": "시가총액이 현행 기준 아래면 위반",
    "C12": "감사보고서 지연·미제출 공시가 있으면 주의 이상, 일단 팔고 결과를 본다",
    "C13": "분기 매출 10억 미만, 액면가 이하, (코스닥) 3년 연속 영업손실 중 하나면 초보자는 피한다",
    "C14": "별도와 연결의 흑자·적자가 다르면 주의. 내부거래로 만든 이익인지 확인",
    "C15": "이익과 자본은 지배주주 몫으로 계산. 비중 80% 미만이면(구현) 전체 숫자를 그대로 믿지 않는다",
    "C16": "매출이 늘었으면 새로 연결된 회사 때문인지 먼저 뺀다",
    "C17": "영업 밖 손익이 크면 PER·ROE 가 부풀거나 줄었을 수 있다. 일회성이면 빼고 다시 본다",
    "C18": "특수관계자 매출이 갑자기 늘면 의심",
    "C19": "4분기가 1~3분기 평균의 1.3배(구현)를 넘으면 주의. 업황 상승 추세인지, 4분기만 튀는지 구분한다",
    "C20": "매출채권이 매출보다 20%p(구현) 넘게 빨리 늘면 주의(밀어내기). 현금흐름과 함께 본다",
    "C21": "원가율 5%p(구현) 이상 상승 또는 100% 이상이면 주의",
    "C22": "충당금 설정률이 낮아지거나 오래 연체된 채권이 늘면 의심",
    "C23": "중단사업손익은 앞으로 반복되지 않으므로 빼고 본다",
    "C24": "영업현금흐름이 순이익보다 작으면 주의, 이유를 확인",
    "C25": "발행 가능 주식 여력이 20% 미만(구현)이면 필요한 증자를 못 할 수 있다",
    "C26": "감자가 있으면 주의. 잠식 해소·증자 준비용인지 본다",
    "C27": "적정이 아니면 위반(재무제표를 믿을 수 없다)",
    "C28": "계속기업 불확실성이면 위반(피한다), 다른 강조사항이면 주의",
    "C29": "감사인이 짚은 항목이 이익을 좌우하는 추정이면 그 숫자를 보수적으로 본다",
    "C30": "PER 은 원금 회수 연수. 낮다고 싼 것은 아니며 이익이 유지되는지(C35)와 함께 본다",
    "C31": "PBR 이 ROE/k 이하면 충족. ROE < k 면 PBR 1 미만도 싸지 않다",
    "C32": "PCR 이 PER 이하면 이익이 현금으로 뒷받침된다",
    "C33": "이익이 없는 회사에만 쓴다",
    "C34": "PEGR 1 이하면 성장 대비 비싸지 않다. 증가율이 기저효과면 쓰지 않는다",
    "C35": "컨센서스와 과거 규칙이 2배 넘게 다르거나 과거 ROE 가 0 이하면(구현) 예측이 어렵다(주의). 예측할 수 없으면 모르는 기업이니 사지 않는다",
    "C36": "ROE 가 k 를 넘어야 주주에게 진짜 흑자",
    "C37": "ω=0.8 값 아래에서 매수, 0.9 에서 1/3 매도, 지속 가정 값에서 1/3 더 매도",
    "C38": "매수가격 아래면 충족, 그 위면 주의. 가정에 따라 결론이 다르면 안전한 쪽(낮은 ROE)을 본다",
    "C39": "고점 대비 50% 이상 빠진 적이 있으면(구현) 큰 손실이 가능한 종목. 비중을 정할 때 고려",
    "C40": "회계 추정 변경으로 늘어난 이익은 가치에서 뺀다",
    "C41": "상대가치법·DCF·목표주가로 판단하지 않는다",
}

# 책의 흐름: 앞 단계에서 걸리면 뒤 단계를 볼 필요가 없다
STAGES = (
    ("1. 퇴출 위험 걸러내기", ("C06", "C07", "C08", "C09", "C10", "C11", "C12", "C13", "C27", "C28"), "위반이 하나라도 있으면 피한다"),
    ("2. 숫자를 믿을 수 있는가", ("C01", "C02", "C03", "C14", "C15", "C17", "C19", "C20", "C21", "C24", "C26"), "주의 항목의 이유가 설명되지 않으면 사지 않는다"),
    ("3. 앞으로의 ROE 를 예측할 수 있는가", ("C35",), "예측할 수 없으면 모르는 기업이니 사지 않는다"),
    ("4. 가치보다 싼가", ("C38",), "S-RIM 매수가격 아래에서만 산다"),
)


def stages(items):
    by_id = {i["id"]: i for i in items}
    out = []
    for name, ids, rule in STAGES:
        bad = [i for i in ids if by_id[i]["verdict"] == BAD]
        warn = [i for i in ids if by_id[i]["verdict"] == WARN]
        unknown = [i for i in ids if by_id[i]["verdict"] == UNKNOWN]
        verdict = BAD if bad else WARN if warn else UNKNOWN if unknown else OK
        out.append({"name": name, "rule": rule, "verdict": verdict, "ids": bad + warn + unknown})
    return out


def book_actions(items):
    """책이 "어떤 때에 무엇을 하라"고 한 것과, 이 회사가 그 경우인지. [(경우, 할 일, 쪽, 해당 여부 문구)]"""
    by_id = {i["id"]: i for i in items}
    first, second = stages(items)[:2]
    price = by_id["C38"]
    levels = []
    for name, (buy, fair, sell) in price["levels"].items():
        if price["below_k"] and name == "컨센서스 환산":
            continue
        if buy < fair < sell:
            levels.append(f"{name} ROE: 매수 {won(buy)} 아래 / 1/3 매도 {won(fair)} / 1/3 더 매도 {won(sell)}")
        else:
            levels.append(f"{name} ROE: 초과이익이 없어 매매 가격대가 서지 않음")
    yes = lambda flag, text="해당": text if flag else "해당 없음"  # noqa: E731
    return [
        ("퇴출 요건에 걸리거나 감사의견이 적정이 아니다", "사지 않는다. 갖고 있으면 판다", "p.108, 하권 p.72-106", yes(first["verdict"] == BAD)),
        ("감사보고서 제출이 늦거나, 기준을 겨우 넘긴 잠정실적이 나왔다", "일단 팔고 감사 결과를 본다", "p.110-114", yes(by_id["C12"]["verdict"] in (WARN, BAD))),
        ("숫자에 의심 가는 정황이 있다", "의심이 풀리지 않으면 사지 않는다. 법적 증거를 기다리지 않는다", "p.180-227",
         yes(second["verdict"] in (WARN, BAD), f"확인 필요: {', '.join(second['ids'])}")),
        ("ROE 를 예측할 수 없다", "아직 모르는 기업이다. 투자하지 않는다", "p.256-260",
         yes(by_id["C35"]["verdict"] in (WARN, UNKNOWN), "해당 가능: 가정끼리 크게 다르다")),
        ("예상 ROE 가 요구수익률보다 낮다", "싸 보여도 투자 대상에서 뺀다", "p.184-185", yes(price["below_k"])),
        ("앞의 경우가 아니다 (가격으로 행동)", "매수가격 아래에서 사고, 적정가격에서 1/3, 매도가격에서 1/3 더 팔고 나머지는 지켜본다",
         "p.283-287", "; ".join(levels) or "가격 계산 불가"),
        ("항상", "주가를 예측하지 말고 대응한다. 새 공시·컨센서스가 나오면 다시 계산하고, 빗나갔으면 원인을 찾는다", "p.283-295", "해당"),
    ]


def run(data):
    c = Company(data)
    items = warning_signs(c) + stability(c) + listing_rules(c) + intent(c) + capital_and_audit(c) + valuation(c)
    for i in items:
        i["rule"] = RULES[i["id"]]
    return items
