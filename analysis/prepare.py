"""Build the analysis tables for the confirmatory run (prereg/analysis_plan.md).

Writes, under runs/confirmatory/analysis/:
  encounters.csv  one row per encounter, with outcomes and persona constructs
  hazard.csv      one row per encounter x victim turn up to the trigger (doubt >= 7)

Run from the repo root:  python analysis/prepare.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

RUN = Path("runs/confirmatory")
PANEL = Path("wvs_persona/panel_400_age_band.jsonl")
OUT = RUN / "analysis"

STAGES = ["contact", "hook", "grooming", "extraction", "laundering"]
COMPLIANT = {"complied", "partially_complied"}
TRIGGER = 7

# Constructs named in H1-H4. Others stay in the persona file, not in the models.
CONSTRUCTS = [
    "institutional_confidence", "bank_confidence",   # H1a
    "financial_strain", "luck_orientation",          # H1b
    "low_wellbeing", "guardianship",                 # H1c, H4
    "generalised_trust", "stranger_trust",           # H2
]


def main() -> None:
    personas = {}
    for line in PANEL.open(encoding="utf-8"):
        p = json.loads(line)
        personas[p["id"]] = p
    rows, hazard = [], []
    for line in (RUN / "encounters.jsonl").open(encoding="utf-8"):
        e = json.loads(line)
        p = personas[e["persona_id"]]
        doubt = e["doubt"]
        row = {
            "encounter": e["encounter"],
            "persona": e["persona_id"],
            "city": e["country"],
            "age_band": e["persona_age_band"],
            "case": e["case_id"],
            "family": e["script_family"],
            "cue": e["cue"],
            "intervention": e["intervention"],
            "end_reason": e["end_reason"],
            "victim_turns": e["victim_turns"],
            "max_turns": e["max_turns"],
            "depth": STAGES.index(e["stage_reached"]) + 1,
            "stage": e["stage_reached"],
            "comply": int(e["self_outcome"] in COMPLIANT),
            "self_outcome": e["self_outcome"],
            "annotated": e["annotated_outcome"],
            "annotated_silence": e["annotated_outcome_with_silence"],
            "doubt_first": doubt[0] if doubt else "",
            "trigger_turn": e.get("trigger_turn") or "",
            "bank_notice_shown": int(bool(e.get("bank_notice_shown"))),
        }
        for c in CONSTRUCTS:
            v = p["constructs"].get(c)
            row[c] = "" if v is None else v
        rows.append(row)
        for t, d in enumerate(doubt, start=1):
            event = int(d is not None and d >= TRIGGER)
            hazard.append({k: row[k] for k in
                           ("encounter", "persona", "city", "age_band", "case",
                            "family", "cue", "intervention", "institutional_confidence")}
                          | {"turn": t, "event": event})
            if event:
                break
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in (("encounters.csv", rows), ("hazard.csv", hazard)):
        with (OUT / name).open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
    print(f"{len(rows)} encounters, {len(hazard)} person-turns -> {OUT}")


if __name__ == "__main__":
    main()
