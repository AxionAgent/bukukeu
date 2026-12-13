"""Ratio metrics from extracted fields (pure functions)."""


def _ratio(num, den):
    return round(num / den, 4) if num is not None and den else None


def compute_metrics(f, comparatives=None, months=None):
    # period-consistent: flow values (revenue/profit) annualized to 12 months,
    # stock denominators (assets/equity) averaged with prior-column comparative.
    comparatives = comparatives or {}
    months = months or 12
    factor = 12 / months

    def avg(key):
        end, prior = f.get(key), comparatives.get(key)
        return (end + prior) / 2 if end is not None and prior is not None else end

    avg_assets, avg_equity = avg("total_assets"), avg("equity")
    net, rev = f.get("net_income"), f.get("revenue")
    ann_net = net * factor if net is not None else None
    ann_rev = rev * factor if rev is not None else None
    # negative/zero equity (or assets) makes return/leverage ratios meaningless -> n/a
    roe_den = avg_equity if avg_equity and avg_equity > 0 else None
    ast_den = avg_assets if avg_assets and avg_assets > 0 else None
    eq_end = f.get("equity") if f.get("equity") and f.get("equity") > 0 else None
    assets, liab, eqv = f.get("total_assets"), f.get("total_liabilities"), f.get("equity")
    balance_diff = assets - liab - eqv if None not in (assets, liab, eqv) else None
    balance_ok = None if balance_diff is None else abs(balance_diff) <= max(1.0, 0.005 * abs(assets))
    _prev_rev, _prev_net = comparatives.get("revenue"), comparatives.get("net_income")
    _ca, _cl = f.get("current_assets"), f.get("current_liabilities")
    return {
        "net_margin": _ratio(net, rev),
        "gross_margin": _ratio(f.get("gross_profit"), rev),
        "operating_margin": _ratio(f.get("operating_income"), rev),
        "roa": _ratio(ann_net, ast_den),
        "roe": _ratio(ann_net, roe_den),
        "liabilities_to_equity": _ratio(liab, eq_end),
        "asset_turnover": _ratio(ann_rev, ast_den),
        "roa_period": _ratio(net, ast_den),
        "roe_period": _ratio(net, roe_den),
        "asset_turnover_period": _ratio(rev, ast_den),
        "avg_total_assets": avg_assets,
        "avg_equity": avg_equity,
        "annualized_net_income": ann_net,
        "annualized_revenue": ann_rev,
        "period_months": months,
        "annualization_factor": round(factor, 4),
        "balance_diff": balance_diff,
        "balance_ok": balance_ok,
        "revenue_growth": _ratio(rev - _prev_rev, _prev_rev) if rev is not None and _prev_rev and _prev_rev > 0 else None,
        "net_income_growth": _ratio(net - _prev_net, _prev_net) if net is not None and _prev_net and _prev_net > 0 else None,
        "current_ratio": _ratio(_ca, _cl) if _cl and _cl > 0 else None,
    }
