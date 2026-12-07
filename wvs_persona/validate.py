"""Check the persona pipeline against WVS's own published distributions.

Three checks, none of which calls a model:

1. Harmonisation. For a set of items, the share of each answer computed from
   the Stata files is compared with the TOTAL column of the official WVS
   results volume for that country. This tests that codes are read with the
   right labels - the Singapore label table does not load in pandas, so its
   country-specific codes were mapped by hand - and that weighting matches
   WVS's own (the volumes' shares are reproduced weighted, or unweighted).
2. Raw-data contradictions the profile renderer has to resolve.
3. Profile hygiene: no unrendered placeholders, no empty profiles.

    python -m wvs_persona.validate
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

from .build import OUT, RAW, SOURCES, _ensure_extracted, read_jsonl

RESULTS = {
    "HK": RAW / "F00011918-World_Values_Survey_Wave_7_2017-2020_Hong_Kong_SAR_v3.0.pdf",
    "SG": RAW / "F00011395-World_Values_Survey_Wave_7_2017-2020_Singapore_v3.0.pdf",
}

ITEMS = ["Q46", "Q57", "Q69", "Q71", "Q78", "Q207", "Q260", "Q272", "Q273", "Q279", "Q286", "Q288", "Q289", "Q290"]

# Singapore's country-specific codes, worded as in its results volume.
SG_LABELS = {
    "Q272": {
        1240: "English", 2810: "Malay; Malaysian", 2870: "Standard Chinese; Mandarin; Putonghua; Guoyu",
        4190: "Tamil", 9000: "Other", 9060: "Other Chinese dialects",
    },
    "Q290": {
        702001: "SG: Caucasian white", 702003: "SG: South Asian Indian, Pakistan, etc.", 702004: "SG: Chinese",
        702006: "SG: Malay", 702008: "SG: Eurasian", 702999: "SG: Others",
    },
}

_NUMBER = re.compile(r"^(-|\d+(\.\d+)?)$")


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", text.lower()).split())


def _tokens(text: str) -> set[str]:
    return {t for t in re.sub(r"[^a-z0-9 ]+", " ", text.lower()).split() if len(t) > 2}


def published_totals(pdf_text: str, code: str) -> dict[str, float]:
    """Option label -> TOTAL % for one question in a results volume."""
    m = re.search(rf"^{code}- ", pdf_text, flags=re.M)
    if not m:
        return {}
    lines = [l.strip() for l in pdf_text[m.end():].split("\n")]
    i = lines.index("TOTAL") if "TOTAL" in lines[:12] else 0
    # The first option label is the first non-number followed by a number.
    while i + 1 < len(lines) and not (not _NUMBER.match(lines[i]) and _NUMBER.match(lines[i + 1])):
        i += 1
    totals: dict[str, float] = {}
    label: list[str] = []
    while i < len(lines):
        line = lines[i]
        if line.startswith("(N)"):
            break
        if _NUMBER.match(line):
            if label:
                totals[" ".join(label)] = 0.0 if line == "-" else float(line)
                label = []
            i += 1
            while i < len(lines) and _NUMBER.match(lines[i]):
                i += 1  # the subgroup columns
            continue
        label.append(line)
        i += 1
    return totals


def match_label(ours: str, published: list[str]) -> str | None:
    exact = [p for p in published if _norm(p) == _norm(ours)]
    if exact:
        return exact[0]
    mine = _tokens(ours)
    scored = sorted(
        ((len(mine & _tokens(p)) / max(len(mine | _tokens(p)), 1), p) for p in published),
        reverse=True,
    )
    if scored and scored[0][0] >= 0.5 and (len(scored) == 1 or scored[1][0] < scored[0][0]):
        return scored[0][1]
    return None


def harmonisation() -> pd.DataFrame:
    import fitz

    hk_source = next(s for s in SOURCES if s.country == "HK")
    _ensure_extracted(hk_source)
    with pd.io.stata.StataReader(hk_source.path) as reader:
        frame = reader.read(convert_categoricals=False)
        label_sets = dict(zip(frame.columns, reader._lbllist))
        value_labels = reader.value_labels()
    master = {code: value_labels.get(label_sets.get(code), {}) for code in ITEMS}

    rows = []
    for source in SOURCES:
        _ensure_extracted(source)
        data = pd.read_stata(source.path, convert_categoricals=False)
        text = "\n".join(page.get_text() for page in fitz.open(RESULTS[source.country]))
        for code in ITEMS:
            published = published_totals(text, code)
            labels = SG_LABELS.get(code) if source.country == "SG" and code in SG_LABELS else master[code]
            values = data[code]
            weights = data["W_WEIGHT"]
            for value, ours in labels.items():
                if not 0 <= value < 2_000_000_000:
                    continue  # missing-value labels
                target = match_label(str(ours), list(published))
                if target is None:
                    continue
                share_w = float(weights[values == value].sum() / weights.sum() * 100)
                share_u = float((values == value).mean() * 100)
                rows.append(
                    {
                        "country": source.country, "item": code, "code": value, "label": target,
                        "published": published[target], "weighted": round(share_w, 2), "unweighted": round(share_u, 2),
                    }
                )
    df = pd.DataFrame(rows)
    df["diff_weighted"] = (df["weighted"] - df["published"]).abs().round(2)
    df["diff_unweighted"] = (df["unweighted"] - df["published"]).abs().round(2)
    return df


def contradictions(personas: list[dict]) -> dict[str, int]:
    checks = {
        "lives alone but with parents": lambda p: p["items"].get("Q270") == 1 and (p["items"].get("Q271") or 1) != 1,
        "retired under 40": lambda p: p["items"].get("Q279") == 4 and (p["demographics"]["age"] or 99) < 40,
        "student aged 60+": lambda p: p["items"].get("Q279") == 6 and (p["demographics"]["age"] or 0) >= 60,
        "no stated age": lambda p: p["demographics"]["age"] is None,
    }
    return {name: sum(1 for p in personas if test(p)) for name, test in checks.items()}


def hygiene(personas: list[dict]) -> dict[str, int]:
    bad = re.compile(r"\bNone\b|[{}\[\]]|  ")
    return {
        "profiles with placeholders or double spaces": sum(1 for p in personas if bad.search(p["profile"])),
        "profiles under 400 characters": sum(1 for p in personas if len(p["profile"]) < 400),
        "personas missing a bot band": sum(1 for p in personas if None in p["bot_profile"].values()),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--personas", type=Path, default=OUT / "personas.jsonl")
    parser.add_argument("--out", type=Path, default=OUT / "validate")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args.out.mkdir(parents=True, exist_ok=True)

    table = harmonisation()
    table.to_csv(args.out / "harmonisation.csv", index=False)
    summary = table.groupby(["country", "item"]).agg(
        options=("code", "count"), max_diff_weighted=("diff_weighted", "max"), max_diff_unweighted=("diff_unweighted", "max")
    )
    print("== Harmonisation against the WVS results volumes (percentage points)")
    print(summary.to_string())
    print(
        f"\n{len(table)} option shares compared; largest gap weighted {table['diff_weighted'].max():.2f}, "
        f"unweighted {table['diff_unweighted'].max():.2f}."
    )
    known = table[(table.country == "HK") & (table.item == "Q289") & (table.code == 9)]
    if not known.empty and known["diff_weighted"].max() > 0.1:
        print(
            "Known WVS documentation conflict: HK Q289 code 9 is 'Other' in the data file but the "
            "results volume reports the same 0.7% as 'Other Christian'; build.religion_label "
            "describes those personas neutrally."
        )

    personas = read_jsonl(args.personas)
    print("\n== Raw-data contradictions the renderer resolves")
    for name, n in contradictions(personas).items():
        print(f"  {name}: {n}")
    print("\n== Profile hygiene")
    for name, n in hygiene(personas).items():
        print(f"  {name}: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
