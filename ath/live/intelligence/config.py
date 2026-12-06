from dataclasses import dataclass, fields
import re
from decimal import Decimal, InvalidOperation

INTERVALS = {"1m": 60000, "5m": 300000, "15m": 900000, "1h": 3600000, "4h": 14400000}


@dataclass(frozen=True)
class IntelligenceConfig:
    enabled: bool = False
    mode: str = "research"
    version: str = "intel-p0-v1"
    atr_period: int = 14
    er_period: int = 20
    er_trend: str = "0.6"
    er_chop: str = "0.3"
    ewma_high: str = "1.5"
    cusum_k: str = "0.5"
    cusum_h: str = "5"
    cusum_recovery: str = "0.5"
    dc_delta: str = "0.005"
    max_candles: int = 100
    research_request_cap: int = 1
    research_weight_cap: int = 2
    research_minute_cap: int = 20
    research_budget_fraction: str = "0.2"

    @classmethod
    def load(cls, data):
        if isinstance(data, cls):
            data = {f.name: getattr(data, f.name) for f in fields(cls)}
        if not isinstance(data, dict) or set(data) - {f.name for f in fields(cls)}:
            raise ValueError("Unknown intelligence configuration fields")
        config = cls(**data)
        if (type(config.enabled) is not bool or config.mode != "research"
                or not re.fullmatch(r"[A-Za-z0-9_.-]+", config.version)):
            raise ValueError("Intelligence supports research mode only")
        bounds = {"atr_period": (2, 99), "er_period": (2, 99), "max_candles": (15, 100),
                  "research_request_cap": (1, 1), "research_weight_cap": (1, 2),
                  "research_minute_cap": (1, 20)}
        for name, (low, high) in bounds.items():
            value = getattr(config, name)
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"Invalid intelligence parameter: {name}")
        if config.max_candles <= max(config.atr_period, config.er_period):
            raise ValueError("Intelligence history must exceed lookback periods")
        try:
            values = {name: Decimal(str(getattr(config, name))) for name in (
                "er_trend", "er_chop", "ewma_high", "cusum_k", "cusum_h",
                "cusum_recovery", "dc_delta", "research_budget_fraction")}
            if any(not v.is_finite() or v <= 0 for v in values.values()):
                raise ValueError("Intelligence parameters must be positive and finite")
            if not (values["er_chop"] < values["er_trend"] <= 1
                    and values["cusum_recovery"] < 1 and values["dc_delta"] < 1
                    and values["research_budget_fraction"] <= Decimal("0.2")):
                raise ValueError("Intelligence parameter outside research bounds")
        except (InvalidOperation, TypeError) as exc:
            raise ValueError("Invalid intelligence decimal parameter") from exc
        return config
