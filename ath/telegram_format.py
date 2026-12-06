"""Telegram monospace formatting without HTML or Markdown interpolation."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re

from telegram import MessageEntity
from telegram.error import BadRequest

# Telegram's native confetti and thumbs-down message effects.
PROFIT_EFFECT_ID = "5046509860389126442"
LOSS_EFFECT_ID = "5104858069142078462"

# AttractivePack animated Telegram emoji, ordered by visible digit 0–9.
PNL_DIGITS = {
    "+": (
        "5208656339080856543", "5210692956738044010", "5208547521789444613", "5208463799991943286",
        "5211028659971834630", "5208924164651498682", "5208665216778256885", "5211004238787787776",
        "5210992964498636479", "5208598086439419671",
    ),
    "-": (
        "5208541663454052543", "5211001739116821449", "5208437149719871602", "5208597815856478780",
        "5208888696811569698", "5210945621074132482", "5208725775817130065", "5208860620610352914",
        "5208430780283370683", "5211112274395151687",
    ),
}
PNL_AMOUNT = re.compile(r"\bPnL:?[ \t]+(?P<amount>[+\-][0-9]+(?:\.[0-9]{1,2})?)(?=[ \t]+USDT\b)")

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


def pnl_badge(value):
    """Render direction from the original PnL, then format the amount."""
    if value is None:
        return "⚪", "N/A"
    try:
        pnl = Decimal(str(value))
        if not pnl.is_finite():
            return "⚪", "N/A"
        shown = pnl.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return "⚪", "N/A"
    if not pnl:
        return "⚪", "0.00"
    return ("🟢" if pnl > 0 else "🔴"), f"{shown:+.2f}"


def _mono_spans(text):
    return [MessageEntity(MessageEntity.CODE, match.start(), len(match.group()))
            for match in VALUES.finditer(text)
            if not match.group().lower().startswith(("http://", "https://"))]


def mono_entities(text):
    return MessageEntity.adjust_message_entities_to_utf_16(text, _mono_spans(text))


def colored_pnl(text):
    parts, spans, amounts = [], [], []
    cursor, offset = 0, 0
    for match in PNL_AMOUNT.finditer(text):
        start, end = match.span("amount")
        prefix = text[cursor:start]
        parts.append(prefix)
        offset += len(prefix)
        amount_start = offset
        amount = match["amount"]
        palette = PNL_DIGITS[amount[0]]
        for char in amount:
            if char in "0123456789":
                # A keycap is a valid fallback emoji and still displays the correct digit.
                glyph = char + "\ufe0f\u20e3"
                spans.append(MessageEntity(MessageEntity.CUSTOM_EMOJI, offset, len(glyph),
                                           custom_emoji_id=palette[int(char)]))
            else:
                glyph = char
            parts.append(glyph)
            offset += len(glyph)
        amounts.append((amount_start, offset))
        cursor = end
    if not spans:
        return text, []
    rendered = "".join(parts) + text[cursor:]
    spans.extend(span for span in _mono_spans(rendered)
                 if not any(span.offset < end and span.offset + span.length > start for start, end in amounts))
    spans.sort(key=lambda span: span.offset)
    return rendered, MessageEntity.adjust_message_entities_to_utf_16(rendered, spans)


async def _send_formatted(send, text, *, private, **kwargs):
    text = round_display_numbers(text)
    if private:
        rendered, spans = colored_pnl(text)
        if spans:
            try:
                return await send(rendered, entities=spans, **kwargs)
            except BadRequest as exc:
                error = str(exc).lower()
                if not any(word in error for word in ("emoji", "premium", "entities", "entity")):
                    raise
    return await send(text, entities=mono_entities(text), **kwargs)


async def reply_mono(message, text, **kwargs):
    private = getattr(getattr(message, "chat", None), "type", None) == "private"
    return await _send_formatted(message.reply_text, text, private=private, **kwargs)


async def reply_pnl_mono(message, text, pnl, **kwargs):
    direction, _ = pnl_badge(pnl)
    effect = {"🟢": PROFIT_EFFECT_ID, "🔴": LOSS_EFFECT_ID}.get(direction)
    if effect is None or getattr(getattr(message, "chat", None), "type", None) != "private":
        return await reply_mono(message, text, **kwargs)
    try:
        return await reply_mono(message, text, message_effect_id=effect, **kwargs)
    except BadRequest as exc:
        if "effect" not in str(exc).lower():
            raise
        # A Telegram rejection is definitive; keep the PnL reply usable without the effect.
        return await reply_mono(message, text, **kwargs)


async def edit_mono(query, text, **kwargs):
    private = getattr(getattr(query.message, "chat", None), "type", None) == "private"
    return await _send_formatted(query.edit_message_text, text, private=private, **kwargs)

