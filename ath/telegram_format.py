"""Telegram monospace formatting without HTML or Markdown interpolation."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re

from telegram import MessageEntity

VALUES = re.compile(
    r"https?://[^\s<]+"
    r"|(?<![\w.])(?:"
    r"ath-[0-9a-f]{20}(?:-(?:sl|tp))?(?![\w-])"
    r"|[0-9a-f]{12,64}(?![\w-])"
    r"|\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})?)?"
    r"|\d{1,3}:\d{2}(?::\d{2})?(?!\w)"
    r"|(?<=Segment ID: )\d+\.\d+"
    r"|(?P<sign>[+\-−]?)(?P<currency>\$?)"
    r"(?P<number>(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][+\-]?\d+)?)"
    r"(?P<unit>%|ms|[smhdx×])?(?!\w)"
    r")",
    re.IGNORECASE,
)


def _round_match(match):
    raw = match["number"]
    if raw is None:
        return match[0]
    scientific = "e" in raw.lower()
    if not scientific and len(raw.partition(".")[2]) <= 2:
        return match[0]
    try:
        value = Decimal(raw.replace(",", ""))
        rounded = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return match[0]
    display = format(rounded, ",.2f" if "," in raw else ".2f")
    if scientific and rounded == value:
        display = display.rstrip("0").rstrip(".")
    return f"{match['sign']}{match['currency']}{display}{match['unit'] or ''}"


def round_display_numbers(text):
    # Keep literal command examples copyable with their original parameters.
    return "\n".join(line if line.lstrip().startswith("/") else VALUES.sub(_round_match, line)
                     for line in text.split("\n"))


def mono_entities(text):
    spans = [MessageEntity(MessageEntity.CODE, match.start(), len(match.group()))
             for match in VALUES.finditer(text)
             if not match.group().lower().startswith(("http://", "https://"))]
    return MessageEntity.adjust_message_entities_to_utf_16(text, spans)


async def reply_mono(message, text, **kwargs):
    text = round_display_numbers(text)
    return await message.reply_text(text, entities=mono_entities(text), **kwargs)


async def edit_mono(query, text, **kwargs):
    text = round_display_numbers(text)
    return await query.edit_message_text(text, entities=mono_entities(text), **kwargs)

