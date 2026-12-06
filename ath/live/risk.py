"""Classify a finding without treating unavailable data as NORMAL."""
from decimal import Decimal
from .metrics import evaluate, optional

LEVELS = {"NORMAL": 0, "WATCH": 1, "WARNING": 2, "CRITICAL": 3}


def finding(severity, reason, **data):
    return dict(severity=severity, reason=reason, values={
        k: str(v) if isinstance(v, Decimal) else v for k, v in data.items()
    })


def compare(value, threshold, previous, config, *, low=False):
    if value is None or threshold is None:
        return None
    factor = optional(config.thresholds.get("recovery_factor")) or Decimal(".8")
    if previous in ("WARNING", "CRITICAL"):
        threshold = threshold / factor if low and threshold > 0 else threshold * factor
    return "WARNING" if (value <= threshold if low else value >= threshold) else "NORMAL"


def position_findings(position, snapshot, config, previous):
    if position["quality"] != "VALID":
        return {"Monitoring": finding("WARNING", "POSITION_DATA_" + position["quality"])}
    values = evaluate(position, snapshot, config)
    t = config.thresholds
    cover = values["coverage"]
    protection = {
        "FULL": "NORMAL", "PARTIAL": t.get("partial_protection"),
        "NONE": t.get("missing_protection"), "UNKNOWN": None,
    }[cover]
    results = {"Protection": finding(protection, "PROTECTION_" + cover, ratio=values["coverage_ratio"])}
    for kind, value, limit, low in (
        ("Loss", values["r"], -optional(t["loss_r"]) if "loss_r" in t else None, True),
        ("Stop", values["atr_distance"], optional(t.get("stop_atr")), True),
        ("Profit", values["giveback"] if values["giveback_state"] == "ARMED" else None,
         optional(t.get("giveback")), False),
    ):
        severity = compare(value, limit, previous.get(kind), config, low=low)
        reason = kind.upper() + ("_THRESHOLD" if severity else "_UNKNOWN")
        if kind == "Profit" and values["giveback_state"] == "NOT_ARMED":
            severity, reason = "NORMAL", "PROFIT_GIVEBACK_NOT_ARMED"
        results[kind] = finding(severity, reason, value=value, trigger=limit)
    short, long, ewma = (values[k] for k in ("adverse_short", "adverse_long", "ewma"))
    fast = optional(t.get("fast_adverse_return"))
    adverse, volatility = optional(t.get("adverse_return")), optional(t.get("market_ratio"))
    if short is not None and fast is not None and short >= fast:
        severity, reason = "CRITICAL", "ADVERSE_MOVE_FAST"
    elif None in (short, long, ewma, adverse, volatility):
        severity, reason = None, "MARKET_UNKNOWN"
    else:
        factor = (optional(t.get("recovery_factor")) or Decimal(".8")) if previous.get("Market") in (
            "WARNING", "CRITICAL"
        ) else Decimal(1)
        flagged = ewma >= volatility * factor and short >= adverse * factor and long >= adverse * factor
        severity, reason = ("WARNING", "ADVERSE_MOVE_CONFIRMED") if flagged else ("NORMAL", "MARKET_NORMAL")
    results["Market"] = finding(severity, reason, short=short, long=long, ewma=ewma, trigger=adverse)
    if cover == "UNKNOWN":
        results["Monitoring"] = finding("WARNING", "SL_DATA_UNKNOWN")
    else:
        results["Monitoring"] = finding("NORMAL", "POSITION_DATA_VALID")
    return results


def account_findings(snapshot, config):
    account = snapshot.get("account")
    if not isinstance(account, dict):
        return {"Account": finding(None, "ACCOUNT_UNKNOWN")}
    status = account.get("accountStatus")
    ratio = optional(account.get("uniMMR"))
    severity = config.thresholds.get("account_status", {}).get(status)
    limit = optional(config.thresholds.get("unimmr")) if config.unimmr_verified else None
    if ratio is not None and limit is not None and ratio <= limit:
        severity = max((severity or "NORMAL", "WARNING"), key=LEVELS.get)
    return {"Account": finding(severity, "ACCOUNT_STATUS", status=status,
                               unimmr_ratio=ratio if config.unimmr_verified else None,
                               unimmr_raw=account.get("uniMMR"), trigger=limit)}
