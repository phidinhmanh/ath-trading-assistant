"""Replay versioned, frozen JSON snapshots in exchange-time order."""
import argparse
from dataclasses import replace
import json
import math
import time
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from .alerts import claim, settle
from .config import Config
from .service import Monitor
from .store import Store


def percentile95(samples):
    return sorted(samples)[math.ceil(len(samples) * .95) - 1] if samples else None


def score(records, deliveries, labels, end, position_hours, night_intervals):
    decisions = {r["queue_id"]: r for r in records if r.get("queue_id")}
    events = [dict(decisions[item], at=batch["at"]) for batch in deliveries
              for item in batch["ids"] if item in decisions]
    critical = [r for r in events if r["severity"] == "CRITICAL"]
    eligible = [label for label in labels if label["severity"] == "CRITICAL"]
    lead, used = [], set()
    for label in eligible:
        for i, event in enumerate(critical):
            if (i not in used and event["scope"] == label["scope"] and event["kind"] == label["kind"]
                    and label["window_start"] <= event["at"] <= label["window_end"]):
                lead.append(label["at"] - event["at"])
                used.add(i)
                break
    recovery = [r for r in events if r["action"] == "RECOVERY"]
    false = sum(any(label["scope"] == r["scope"] and label["kind"] == r["kind"]
                    and label["at"] <= r["at"] < label.get("recovered_at", end + 1)
                    for label in labels) for r in recovery)
    position_events = [r for r in events if r["scope"].count(":") == 2]
    return dict(critical_recall=len(used) / len(eligible) if eligible else None,
                alert_lead_time_ms=lead, p95_latency_ms=percentile95([batch["latency"] for batch in deliveries
                                               if batch["latency"] is not None]),
                alerts_per_position_hour=len(position_events) / position_hours if position_hours else None,
                night_interruptions={
                    level: sum(any(start <= batch["at"] < stop for start, stop in night_intervals)
                               and (batch["critical"] == (level == "critical")) for batch in deliveries)
                    for level in ("critical", "ordinary")
                },
                false_recovery_rate=false / len(recovery) if recovery else None,
                unmatched_critical=len(critical) - len(used),
                evidence="simulated Outbox delivery; latency only where replay supplies a transport sample")


def run(fixture, config, *, research=None, benchmark=False):
    if fixture.get("schema") not in (1, 2) or fixture.get("config_version") != config.version:
        raise ValueError("Replay schema or configuration version mismatch")
    if fixture["schema"] == 2 and fixture.get("intelligence_config") != asdict(config.intelligence):
        raise ValueError("Frozen intelligence configuration mismatch")
    if research is not None:
        if research and config.environment != "demo":
            raise ValueError("Intelligence replay P0 requires Demo configuration")
        config = replace(config, intelligence=replace(config.intelligence, enabled=research))
    frames = fixture["snapshots"]
    if any(a["at"] >= b["at"] for a, b in zip(frames, frames[1:])):
        raise ValueError("Replay snapshots must have strictly increasing timestamps")
    with TemporaryDirectory() as folder:
        monitor = Monitor(Store(folder), replace(config, notify=True))
        records, deliveries, observations, runtimes = [], [], [], []
        delay = fixture.get("transport_latency_ms")
        if delay is not None and (type(delay) is not int or delay < 0):
            raise ValueError("Invalid replay transport latency")
        ticks = fixture.get("delivery_ticks", [])
        if any(type(tick) is not int for tick in ticks):
            raise ValueError("Delivery ticks must be integer timestamps")
        by_time = {frame["at"]: frame for frame in frames}
        for now in sorted(set(ticks) | by_time.keys()):
            if now in by_time:
                begun = time.perf_counter()
                records.extend(monitor.apply(by_time[now]))
                if benchmark:
                    runtimes.append((time.perf_counter() - begun) * 1000)
                if config.intelligence.enabled:
                    from .intelligence.engine import read_summary
                    index = next(i for i, frame in enumerate(frames) if frame["at"] == now)
                    end = min(frames[index + 1]["at"], now + config.stale * 1000) if index + 1 < len(frames) else now
                    for position in monitor.read_status()[1].values():
                        summary = read_summary(monitor.store, position, config.intelligence)
                        if summary.get("quality") == "VALID" and end > now:
                            observations.append(dict(start=now, end=end, symbol=position["symbol"], side=position["side"],
                                                     lifecycle=position["id"], regime=summary.get("er", {}).get("regime", "UNKNOWN")))
            while rows := claim(monitor.store, monitor.config, now):
                completed = now + (delay or 0)
                deliveries.append(dict(at=completed, latency=delay,
                                       ids=[r["id"] for r in rows],
                                       critical=any(r["severity"] == "CRITICAL" for r in rows)))
                settle(monitor.store, rows, completed, receipt=str(len(deliveries)))
        with monitor.store.transaction() as db:
            unconfirmed = db.execute(
                "SELECT count(*) FROM outbox WHERE status != 'SENT' AND status != 'SUPERSEDED'"
            ).fetchone()[0]
        with monitor.store.transaction() as db:
            rows = db.execute("SELECT body FROM decisions ORDER BY id").fetchall()
        audit = [json.loads(row["body"]) for row in rows]
        with monitor.store.transaction() as db:
            outbox = [dict(row) for row in db.execute("SELECT * FROM outbox ORDER BY id")]
            exists = db.execute("SELECT 1 FROM sqlite_master WHERE name='research_event'").fetchone()
            research_events = [json.loads(row[0]) for row in db.execute("SELECT body FROM research_event ORDER BY at,id")] if exists else []
    result = dict(decisions=records, audit=audit, outbox=outbox, deliveries=deliveries, undelivered=unconfirmed, metrics=score(
        records, deliveries, fixture.get("labels", []), frames[-1]["at"] if frames else 0,
        fixture.get("position_hours"), fixture.get("night_intervals", []),
    ))
    if fixture["schema"] == 2 or config.intelligence.enabled:
        from .intelligence.evaluation import evaluate_research
        result["research"] = dict(events=research_events,
            evaluation=evaluate_research(research_events, fixture.get("research_labels", []), observations,
                                         fixture.get("research_splits")),
            api_weight=sum(f.get("research", {}).get("weight", 0) for f in frames) if config.intelligence.enabled else 0)
        if benchmark:
            result["research"]["apply_runtime_ms"] = runtimes
    return result


def compare(fixture, config, *, benchmark=False):
    baseline = run(fixture, config, research=False, benchmark=benchmark)
    enhanced = run(fixture, config, research=True, benchmark=benchmark)
    keys = ("decisions", "audit", "outbox", "deliveries", "metrics", "undelivered")
    return dict(baseline_unchanged=all(baseline[key] == enhanced[key] for key in keys),
                baseline=baseline, enhanced=enhanced)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("fixture", type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--benchmark", action="store_true", help="Include nondeterministic runtime measurements")
    args = parser.parse_args()
    config = Config.load(args.config)
    fixture = json.loads(args.fixture.read_text(encoding="utf-8"))
    operation = compare if args.compare else run
    print(json.dumps(operation(fixture, config, benchmark=args.benchmark), ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
