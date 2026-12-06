"""Evaluate research detections against adverse-price labels, never SL/account labels."""
DETECTIONS = {"CUSUM_PRESSURE", "DC_ADVERSE_REVERSAL"}


def evaluate_research(events, labels, observations, splits=None):
    evaluation = splits.get("evaluation", []) if splits else None
    if splits:
        ranges = []
        for partition in ("calibration", "evaluation"):
            for start, end in splits.get(partition, []):
                if type(start) is not int or type(end) is not int or start >= end:
                    raise ValueError("Invalid research partition interval")
                ranges.append((start, end))
        ranges.sort()
        if any(a[1] > b[0] for a, b in zip(ranges, ranges[1:])):
            raise ValueError("Research calibration/evaluation intervals overlap")
    if evaluation is not None:
        events = [e for e in events if any(start <= e.get("observed_at", e["at"]) < end for start, end in evaluation)]
        labels = [l for l in labels if any(start <= l["at"] < end for start, end in evaluation)]
        observations = [dict(o, start=max(o["start"], start), end=min(o["end"], end))
                        for o in observations for start, end in evaluation
                        if max(o["start"], start) < min(o["end"], end)]
    eligible = [label for label in labels if label.get("kind") == "ADVERSE_PRICE_MOVE"
                and label.get("split") == "evaluation"]
    online = [e for e in events if e["kind"] in DETECTIONS and not e.get("historical")]
    hours = sum((o["end"] - o["start"]) / 3600000 for o in observations)

    def identity(item):
        return str(item["lifecycle"]), item["symbol"], item["side"]

    def score(selected):
        used, lead, duplicates, false = set(), [], 0, 0
        for event in sorted(selected, key=lambda e: (e.get("observed_at", e["at"]), e["id"])):
            detected_at = event.get("observed_at", event["at"])
            candidates = [i for i, label in enumerate(eligible) if identity(label) == identity(event)
                          and label["window_start"] <= detected_at <= label["window_end"]]
            match = next((i for i in candidates if i not in used), None)
            if match is not None:
                used.add(match)
                lead.append(eligible[match]["at"] - detected_at)
            elif candidates:
                duplicates += 1
            else:
                false += 1
        return dict(recall=len(used) / len(eligible) if eligible else None,
                    matched=len(used), false_positives=false if eligible else None,
                    duplicate_detections=duplicates, lead_time_ms=lead,
                    raw_detection_count=len(selected),
                    deduplicated_detection_count=len(used) + false if eligible else None,
                    events_per_position_hour=(len(used) + false) / hours if hours and eligible else None)

    groups = {}
    for item in observations:
        key = f"{item['symbol']}:{item['side']}:{item['regime']}"
        groups.setdefault(key, dict(position_hours=0, research_events=0))
        groups[key]["position_hours"] += (item["end"] - item["start"]) / 3600000
    for event in events:
        key = f"{event['symbol']}:{event['side']}:{event.get('regime', 'UNKNOWN')}"
        groups.setdefault(key, dict(position_hours=0, research_events=0))["research_events"] += 1
    for group in groups.values():
        group["events_per_position_hour"] = (group["research_events"] / group["position_hours"]
                                              if group["position_hours"] else None)
    sides = {side: sum(label["side"] == side for label in eligible) for side in ("LONG", "SHORT")}
    enough = (bool(splits and splits.get("calibration") and splits.get("evaluation"))
              and len(eligible) >= 30 and min(sides.values()) >= 10
              and len({l["symbol"] for l in eligible}) >= 3
              and len({l.get("regime") for l in eligible} - {None, "UNKNOWN"}) >= 2 and hours >= 100)
    return dict(status="DESCRIPTIVE_ONLY" if enough else "INSUFFICIENT_DATA", partitioned=bool(splits),
                labels=len(eligible), position_hours=hours, by_group=groups,
                historical_events=sum(bool(e.get("historical")) for e in events),
                cusum=score([e for e in online if e["algorithm"] == "cusum"]),
                dc=score([e for e in online if e["algorithm"] == "dc"]), union=score(online),
                note="Synthetic fixtures validate logic only; no operational threshold approval or forecast.")
