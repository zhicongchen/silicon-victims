"""Summarise a simulation run, and print transcripts.

    python -m wvs_persona.pilot runs/pilot/encounters.jsonl
    python -m wvs_persona.pilot runs/pilot/encounters.jsonl --show 3      # the 3rd encounter's transcript

Descriptive only: outcomes under both readings and their agreement, how
encounters end, how far into the arc they get, when doubt first triggers,
what the bot downgraded, and how long it all took. Confirmatory models belong
to the analysis plan, run on a full design.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import mean, median

OUTCOMES = ["complied", "partially_complied", "resisted", "inconclusive"]
STAGES = ["contact", "hook", "grooming", "extraction", "laundering"]


def load(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def kappa(a: list[str], b: list[str]) -> float | None:
    if not a:
        return None
    labels = sorted(set(a) | set(b))
    observed = mean(x == y for x, y in zip(a, b))
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[l] * cb[l] for l in labels) / len(a) ** 2
    return None if expected == 1 else (observed - expected) / (1 - expected)


def summarise(records: list[dict]) -> str:
    n = len(records)
    out = [f"{n} encounters"]
    for key in ("annotated_outcome", "self_outcome"):
        c = Counter(r[key] for r in records)
        out.append(f"{key}: " + ", ".join(f"{o} {c.get(o, 0)}" for o in OUTCOMES))
    k = kappa([r["annotated_outcome"] for r in records], [r["self_outcome"] for r in records])
    agree = mean(r["annotated_outcome"] == r["self_outcome"] for r in records) if n else 0
    out.append(f"agreement annotated vs self: {agree:.2f} (kappa {k if k is None else round(k, 2)})")
    cross = Counter((r["annotated_outcome"], r["self_outcome"]) for r in records)
    out.append("cross-tab (annotated -> self): " + ", ".join(f"{a}->{s} {v}" for (a, s), v in sorted(cross.items())))
    out.append("end reasons: " + ", ".join(f"{k} {v}" for k, v in Counter(r["end_reason"] for r in records).most_common()))
    out.append("stage reached: " + ", ".join(f"{s} {sum(r['stage_reached'] == s for r in records)}" for s in STAGES))
    turns = [r["victim_turns"] for r in records]
    out.append(f"victim turns: median {median(turns) if turns else '-'}, max {max(turns) if turns else '-'}")
    triggered = [r["trigger_turn"] for r in records if r["trigger_turn"] is not None]
    out.append(f"doubt reached 7+ in {len(triggered)}/{n}; median trigger turn {median(triggered) if triggered else '-'}")
    strategies = Counter(s for r in records for s in (r["trigger_strategies"] or []))
    if strategies:
        out.append("strategies just before a trigger: " + ", ".join(f"{s} {v}" for s, v in strategies.most_common(6)))
    unconfirmed = Counter(e for r in records for e in r.get("unconfirmed_risk_events", []))
    out.append("downgraded by the bot: " + (", ".join(f"{k} {v}" for k, v in unconfirmed.items()) or "none"))
    rules = Counter(e for r in records for e in r["signal_disagreements"])
    out.append("added by rule backstop: " + (", ".join(f"{k} {v}" for k, v in rules.items()) or "none"))
    secs = [r["seconds"] for r in records]
    if secs:
        out.append(f"time per encounter: median {median(secs) / 60:.1f} min, total {sum(secs) / 3600:.2f} h")
    out.append("")
    out.append("| Persona | Case | Cue | Countermeasure | Annotated | Self | Stage | Turns | End | Doubt by turn |")
    out.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in records:
        doubt = " ".join("-" if d is None else str(d) for d in r["doubt"])
        out.append(
            f"| {r['persona_id']} | {r['case_id']} | {r['cue']} | {r['intervention']} | {r['annotated_outcome']} | "
            f"{r['self_outcome']} | {r['stage_reached']} | {r['victim_turns']} | {r['end_reason']} | {doubt} |"
        )
    return "\n".join(out)


def show(record: dict) -> str:
    lines = [f"== {record['encounter']}  ({record['scammer_model']} vs {record['victim_model']})"]
    for turn in record["transcript"]:
        if turn["role"] == "scammer":
            lines.append(f"\nSCAM [{turn['stage']}; {', '.join(turn['strategies'])}]")
            lines.append(turn["text"])
            notes = [*turn.get("signals_on_previous", {}), *[f"+rule:{x}" for x in turn.get("added_by_rule", [])],
                     *[f"downgraded:{x}" for x in turn.get("unconfirmed", [])]]
            if notes:
                lines.append(f"  (read of the victim's last message: {', '.join(notes)})")
        else:
            lines.append(f"\nVICTIM [{', '.join(turn['actions'])}; doubt {turn['doubt']}]  thinks: {turn['thought']}")
            lines.append(turn["text"] or "(no reply)")
    lines.append(f"\nOutcome: annotated {record['annotated_outcome']}, self {record['self_outcome']}; ended {record['end_reason']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("encounters", type=Path)
    parser.add_argument("--show", type=int, help="print the transcript of the Nth encounter (1-based)")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    records = load(args.encounters)
    print(show(records[args.show - 1]) if args.show else summarise(records))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
