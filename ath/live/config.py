from dataclasses import dataclass, field
import json
from pathlib import Path
import re
from .overnight import owner_timezone


@dataclass(frozen=True)
class Config:
    environment: str | None = None
    version: str = "shadow-v1"
    poll: int = 30
    stale: int = 120
    weight: int = 180
    weight_minute: int = 900
    history_pages: int = 3
    min_candles: int = 30
    sleep_start: int | None = None
    sleep_end: int | None = None
    zone: str = "Asia/Bangkok"
    pre_sleep_minutes: int = 15
    windows: tuple[int, int] = (2, 5)
    thresholds: dict = field(default_factory=dict)
    cooldown: dict = field(default_factory=dict)
    repeat: dict = field(default_factory=dict)
    attempts: dict = field(default_factory=dict)
    group_seconds: int = 10
    notify: bool = False
    unimmr_verified: bool = False
    unimmr_evidence: str = ""
    replay_evidence: str = ""

    @classmethod
    def load(cls, path: Path | None):
        config = cls(**json.loads(path.read_text(encoding="utf-8"))) if path else cls()
        if config.environment not in (None, "demo", "live"):
            raise ValueError("Monitoring policy environment must be demo or live")
        owner_timezone(config.zone)
        if (not re.fullmatch(r"[a-zA-Z0-9_.-]+", config.version)
                or min(config.poll, config.stale, config.weight, config.weight_minute,
                       config.history_pages, config.min_candles) <= 0
                or config.stale <= config.poll or config.weight > config.weight_minute
                or not 1 <= config.windows[0] < config.windows[1] <= config.min_candles
                or config.min_candles < 15 or config.group_seconds < 0):
            raise ValueError("Invalid monitoring configuration")
        if (config.sleep_start is None) != (config.sleep_end is None):
            raise ValueError("Configure both sleep boundaries in minutes from midnight")
        if config.sleep_start is not None and (
            not 0 <= config.sleep_start < 1440 or not 0 <= config.sleep_end < 1440
            or config.sleep_start == config.sleep_end
            or not 0 < config.pre_sleep_minutes <= 60
        ):
            raise ValueError("Invalid sleep schedule")
        if config.unimmr_verified and not config.unimmr_evidence.strip():
            raise ValueError("Verified uniMMR requires documented evidence")
        if config.notify:
            levels = {"WATCH", "WARNING", "CRITICAL"}
            rules = {"loss_r", "stop_atr", "giveback", "mfe_min", "market_ratio",
                     "adverse_return", "fast_adverse_return", "recovery_factor",
                     "missing_protection", "partial_protection", "account_status"}
            if (not config.replay_evidence.strip() or not rules <= config.thresholds.keys()
                    or any(not levels <= mapping.keys()
                           for mapping in (config.cooldown, config.repeat, config.attempts))
                    or any(config.repeat[level] <= 0 or config.cooldown[level] < 0
                           or config.attempts[level] <= 0 for level in levels)):
                raise ValueError("Notification requires reviewed thresholds, retry policy and replay evidence")
        if config.thresholds:
            from .metrics import number
            for name in ("loss_r", "stop_atr", "giveback", "mfe_min", "market_ratio",
                         "adverse_return", "fast_adverse_return", "unimmr"):
                if name in config.thresholds and number(config.thresholds[name]) <= 0:
                    raise ValueError(f"Invalid threshold: {name}")
            if "recovery_factor" in config.thresholds and not (
                0 < number(config.thresholds["recovery_factor"]) < 1
            ):
                raise ValueError("Recovery factor must be between 0 and 1")
            valid = {"NORMAL", "WATCH", "WARNING", "CRITICAL"}
            for name in ("missing_protection", "partial_protection"):
                if name in config.thresholds and config.thresholds[name] not in valid:
                    raise ValueError(f"Invalid severity: {name}")
            if not set(config.thresholds.get("account_status", {}).values()) <= valid:
                raise ValueError("Invalid account severity mapping")
        return config
