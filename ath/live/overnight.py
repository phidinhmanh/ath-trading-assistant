from datetime import datetime, timedelta, timezone
import re
from zoneinfo import ZoneInfo


def owner_timezone(name):
    if name == "UTC":
        return timezone.utc
    if name == "Asia/Bangkok":
        return timezone(timedelta(hours=7))
    offset = re.fullmatch(r"UTC([+-])(0[0-9]|1[0-4]):([0-5][0-9])", name)
    if offset:
        sign, hour, minute = offset.groups()
        return timezone(timedelta(minutes=(int(hour) * 60 + int(minute)) * (1 if sign == "+" else -1)))
    return ZoneInfo(name)


def sleep_period(now, config):
    if config.sleep_start is None:
        return None, None
    local = datetime.fromtimestamp(now / 1000, owner_timezone(config.zone))
    minute = local.hour * 60 + local.minute
    start, end = config.sleep_start, config.sleep_end
    crosses = end < start
    active = (minute >= start or minute < end) if crosses else start <= minute < end
    if active:
        day = local.date() - timedelta(days=int(crosses and minute < end))
        return "sleep", day.isoformat()
    if 0 < (start - minute) % 1440 <= config.pre_sleep_minutes:
        day = local.date() + timedelta(days=int(minute > start))
        return "pre", day.isoformat()
    return "awake", None
