import re
from decimal import DecimalException
import sqlite3


def handle_update(update, manager):
    message = update.get("message") if isinstance(update, dict) else None
    if not isinstance(message, dict):
        return {"error": "Unauthorized"}
    sender, chat = message.get("from"), message.get("chat")
    config = manager.config
    if (not isinstance(sender, dict) or not isinstance(chat, dict)
            or type(sender.get("id")) is not int or type(chat.get("id")) is not int
            or sender["id"] != config.owner or chat["id"] != config.chat
            or chat.get("type") != "private"):
        return {"error": "Unauthorized"}
    content = message.get("text")
    if not isinstance(content, str) or len(content) > 200:
        return {"error": "Invalid command"}
    parts = content.split()
    try:
        if parts == ["/status"]:
            return {"environment": "dry-run", "ready": manager.ready}
        if len(parts) == 2 and parts[0] == "/status" and re.fullmatch(r"[0-9]{1,19}", parts[1]):
            row = manager.store.get(str(int(parts[1])))
            return manager.response(row) if row else {"error": "Unknown update ID"}
        update_id = update.get("update_id")
        if (len(parts) == 4 and parts[0] == "/market"
                and type(update_id) is int and 0 <= update_id < 2**63):
            return manager.market(str(update_id), parts[1].upper(), parts[2].upper(), parts[3])
    except (ValueError, DecimalException) as exc:
        return {"error": str(exc) or "Invalid decimal"}
    except sqlite3.Error:
        manager.ready = False
        return {"error": "Storage unavailable"}
    return {"error": "Invalid command"}
