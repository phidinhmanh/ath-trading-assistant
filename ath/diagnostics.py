"""Bounded error diagnostics without request headers, locals or URL queries."""
import json
import os
import re
import traceback
from urllib.parse import urlsplit


def redact(value):
    text = str(value)
    for name, secret in os.environ.items():
        if secret and any(part in name.upper() for part in ("TOKEN", "SECRET", "API_KEY", "PASSWORD")):
            text = text.replace(secret, "[REDACTED]")
    text = re.sub(r"bot\d+:[A-Za-z0-9_-]+", "bot[REDACTED]", text)
    text = re.sub(r"(?i)(https?://[^\s?\"'<>]+)\?[^\s\"'<>]*", r"\1?[REDACTED]", text)
    text = re.sub(
        r'''(?ix)(["']?(?:x-mbx-apikey|api[_-]?key|secret|signature|token|authorization)["']?\s*[:=]\s*)
        (?:"[^"]*"|'[^']*'|[^\s,;}]+)''',
        r"\1[REDACTED]", text,
    )
    return text[:3000]


def log_failure(logger, error, *, operation="unknown", environment="unknown"):
    raw = str(error)
    endpoints = []
    for url in re.findall(r"https?://[^\s\"'<>]+", raw):
        try:
            parsed = urlsplit(url)
            endpoints.append(redact(f"{parsed.hostname}{parsed.path}"))
        except ValueError:
            pass
    status = getattr(error, "status_code", None) or getattr(error, "code", None)
    if status is None:
        match = re.search(r"\b([45]\d{2})\b", raw)
        status = match.group(1) if match else None
    frames = traceback.extract_tb(error.__traceback__)[-6:]
    causes = []
    cause = error.__cause__ or error.__context__
    seen = {id(error)}
    while cause is not None and id(cause) not in seen and len(causes) < 3:
        seen.add(id(cause))
        causes.append({"type": type(cause).__name__, "message": redact(cause)})
        cause = cause.__cause__ or cause.__context__
    logger.error("ATH failure: %s", json.dumps({
        "operation": redact(operation), "environment": environment,
        "error_type": type(error).__name__, "http_status_hint": status,
        "endpoints": endpoints, "message": redact(raw), "causes": causes,
        "frames": [f"{frame.filename.rsplit('/', 1)[-1].rsplit(chr(92), 1)[-1]}:{frame.lineno}:{frame.name}"
                   for frame in frames],
    }, ensure_ascii=False))
