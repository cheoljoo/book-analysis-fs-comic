"""Formulas of the book. Pure functions; amounts in won, rates as fractions."""

K_BOOK = 0.0805  # BBB- 5년 회사채 금리, 책 시점 (p.275-279)


def geometric_return(start, end, years):
    return (end / start) ** (1 / years) - 1


def impairment_ratio(capital_stock, owner_equity):
    """자본잠식률 = (자본금 - 지배주주지분) / 자본금. 0 이하면 잠식 없음."""
    return (capital_stock - owner_equity) / capital_stock


def loss_ratio(pretax, equity):
    """법인세비용차감전계속사업손실률 = 손실 / 자기자본(비지배지분 포함). 이익이면 0."""
    return max(-pretax, 0) / equity


def roe_by_trend(roes):
    """roes: 오래된 것부터 3개. 계속 오르거나 내리면 마지막 값, 아니면 3:2:1 가중평균 (p.256-260)."""
    old, mid, new = roes
    if old < mid < new or old > mid > new:
        return new, "추세(마지막 값)"
    return (3 * new + 2 * mid + old) / 6, "가중평균(3:2:1)"


def srim(equity, roe, k, omega=None):
    """기업가치. omega=None 이면 초과이익이 영원히 지속 (p.220-253, 280-282)."""
    excess = equity * (roe - k)
    if omega is None:
        return equity + excess / k
    return equity + excess * omega / (1 + k - omega)


def implied_roe(pbr, k, omega=None):
    """지금 PBR 이 정당화되는 ROE (srim 을 거꾸로 푼 값). omega=None 이면 지속."""
    if omega is None:
        return pbr * k
    return k + (pbr - 1) * (1 + k - omega) / omega


def pegr(per, growth_pct):
    """PEGR = PER / 이익성장률(%). 성장률이 0 이하면 계산하지 않는다 (p.168-169)."""
    return per / growth_pct if growth_pct > 0 else None
