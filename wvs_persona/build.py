"""Build victim personas from WVS Wave 7 respondents in Hong Kong and Singapore.

One persona is one real respondent. Their joint pattern of answers is kept
intact rather than recombined, which is the standard defence of survey-anchored
("silicon sample") personas: a model conditioned on a real person's answers
reproduces subgroup patterns better than one conditioned on demographics alone.

    python -m wvs_persona.build                     # every respondent
    python -m wvs_persona.build --panel 200         # + a weighted panel of 200
    python -m wvs_persona.build --panel 160 --stratify age_band

Writes `wvs_persona/personas.jsonl` (all respondents) and, with --panel,
`wvs_persona/panel_<n>[_<stratum>].jsonl`.

Reads the Stata releases, not the CSVs: the Stata files carry value labels and
load with coherent columns.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .constructs import (
    COMING_OF_AGE,
    CONSTRUCTS,
    HELD_OUT_CODES,
    MEMBERSHIP_ITEMS,
    media_period,
)
from .narrative import render_profile

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "wvs_rawdata"
OUT = ROOT / "wvs_persona"


@dataclass(frozen=True)
class Source:
    country: str
    place: str
    path: Path


SOURCES = (
    Source("HK", "Hong Kong", RAW / "w7_hk_dta" / "WVS_Wave_7_Hong_Kong_SAR_Stata_v5.1.dta"),
    Source("SG", "Singapore", RAW / "w7_sg_dta" / "WVS_Wave_7_Singapore_Stata_v5.1.dta"),
)

# Archives as downloaded from the WVS site, extracted on first run.
ARCHIVES = {
    "HK": RAW / "F00013071-WVS_Wave_7_Hong_Kong_SAR_Stata_v5.1.zip",
    "SG": RAW / "F00013097-WVS_Wave_7_Singapore_Stata_v5.1.zip",
}

# --- Labels ---------------------------------------------------------------
# Master-questionnaire codes are shared across countries. Country-specific codes
# (language, ethnicity, region) are listed per country, checked against the
# HK value labels and the SG results volume (the SG Stata label table does not
# parse in pandas).

LANGUAGE = {
    790: ("Cantonese", "chinese"),
    1240: ("English", "english"),
    2810: ("Malay", "malay"),
    2870: ("Mandarin", "chinese"),
    4190: ("Tamil", "tamil"),
    9000: ("another language", "other"),
    9060: ("a Chinese dialect other than Mandarin", "chinese"),
}

ETHNICITY = {
    344001: "Chinese", 344002: "Filipino", 344003: "Indonesian", 344004: "White",
    344005: "Indian", 344006: "Nepalese", 344007: "Pakistani", 344008: "Thai",
    344998: "another Asian ethnicity", 344999: "another ethnicity",
    702001: "Caucasian", 702003: "South Asian", 702004: "Chinese", 702006: "Malay",
    702008: "Eurasian", 702999: "another ethnicity",
}

REGION = {
    344001: "Central and Western", 344002: "Eastern", 344003: "Southern", 344004: "Wan Chai",
    344005: "Sham Shui Po", 344006: "Kowloon City", 344007: "Kwun Tong", 344008: "Wong Tai Sin",
    344009: "Yau Tsim Mong", 344010: "Islands", 344011: "Kwai Tsing", 344012: "North",
    344013: "Sai Kung", 344014: "Sha Tin", 344015: "Tai Po", 344016: "Tsuen Wan",
    344017: "Tuen Mun", 344018: "Yuen Long",
    702001: "Central Singapore", 702002: "North East", 702003: "North West",
    702004: "South East", 702005: "South West",
}

EDUCATION = {
    0: "no formal schooling", 1: "primary school", 2: "lower secondary school",
    3: "upper secondary school", 4: "post-secondary (non-tertiary) education",
    5: "a diploma (short-cycle tertiary)", 6: "a bachelor's degree", 7: "a master's degree",
    8: "a doctorate",
}

EMPLOYMENT = {
    1: "work full time", 2: "work part time", 3: "am self-employed", 4: "am retired",
    5: "look after the home", 6: "am a student", 7: "am unemployed", 8: "do something else",
}

OCCUPATION = {
    0: "have never had a paid job", 1: "professional or technical", 2: "higher administrative",
    3: "clerical", 4: "sales", 5: "service", 6: "skilled manual", 7: "semi-skilled manual",
    8: "unskilled manual", 9: "farm",
}

MARITAL = {
    1: "married", 2: "living with a partner", 3: "divorced", 4: "separated",
    5: "widowed", 6: "single",
}

RELIGION = {
    0: None, 1: "Catholic", 2: "Protestant", 3: "Orthodox Christian", 4: "Jewish",
    5: "Muslim", 6: "Hindu", 7: "Buddhist", 8: "Christian", 9: "of another religion",
}

def religion_label(country: str, code) -> str | None:
    # Hong Kong's data file labels code 9 "Other", but its WVS results volume
    # reports the same 0.7% as "Other Christian" (found by wvs_persona.validate).
    # With the documentation in conflict, those 15 personas are described neutrally.
    if country == "HK" and code == 9:
        return "a member of a religious denomination"
    return RELIGION.get(code)


SAVINGS = {
    1: "managed to save money", 2: "just got by", 3: "spent some savings",
    4: "spent savings and borrowed money",
}

CLASS = {1: "upper class", 2: "upper middle class", 3: "lower middle class", 4: "working class", 5: "lower class"}

# The bot's own analytic bands (scamdrill.codebook.AGE_BANDS and
# scamdrill.instruments.DEMOGRAPHIC_ITEMS), so simulated and human participants
# can be compared on the same variables.
AGE_BANDS = ((18, 29, "18-29"), (30, 44, "30-44"), (45, 59, "45-59"), (60, 200, "60+"))

# Every raw item a persona carries, so its profile can be audited back to source.
KEEP_ITEMS = sorted(
    {code for c in CONSTRUCTS for code in c.codes}
    | set(MEMBERSHIP_ITEMS)
    | {
        "Q144", "Q145", "Q208", "Q260", "Q262", "Q263", "Q270", "Q271", "Q272", "Q273",
        "Q274", "Q275", "Q279", "Q281", "Q286", "Q287", "Q288", "Q289", "Q290",
    },
    key=lambda c: int(c[1:]) if c[1:].isdigit() else 10**6,
)
assert not set(KEEP_ITEMS) & HELD_OUT_CODES, "a held-out item would leak into the profile"


def _clean(value):
    """Stata missing -> None; floats that are whole -> int."""
    if value is None:
        return None
    try:
        if isinstance(value, float) and math.isnan(value):
            return None
    except TypeError:
        return None
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if hasattr(value, "item"):
        return _clean(value.item())
    return value


def _ensure_extracted(source: Source) -> None:
    if source.path.exists():
        return
    import zipfile

    archive = ARCHIVES[source.country]
    if not archive.exists():
        raise SystemExit(f"Missing {source.path} and the archive {archive} to extract it from.")
    source.path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zf:
        zf.extractall(source.path.parent)


def load_wave7() -> list[dict]:
    """Respondent rows from both countries, items harmonised to master codes."""
    rows: list[dict] = []
    for source in SOURCES:
        _ensure_extracted(source)
        frame = pd.read_stata(source.path, convert_categoricals=False)
        year = int(frame["A_YEAR"].iloc[0])
        for record in frame.to_dict(orient="records"):
            items = {code: _clean(record.get(code)) for code in KEEP_ITEMS}
            held_out = {code: _clean(record.get(code)) for code in sorted(HELD_OUT_CODES)}
            rows.append(
                {
                    "country": source.country,
                    "place": source.place,
                    "year": year,
                    "respondent": int(record["D_INTERVIEW"]),
                    "weight": float(record["W_WEIGHT"]),
                    "region": _clean(record.get("N_REGION_ISO")),
                    "items": items,
                    "held_out": held_out,
                }
            )
    return rows


# --- Scoring --------------------------------------------------------------


def score_constructs(items: dict) -> dict[str, float | None]:
    scores: dict[str, float | None] = {}
    for construct in CONSTRUCTS:
        if construct.name == "guardianship":
            scores["guardianship"] = guardianship(items)
            continue
        parts = [item.score(items.get(item.code)) for item in construct.items]
        parts = [p for p in parts if p is not None]
        scores[construct.name] = round(sum(parts) / len(parts), 4) if parts else None
    return scores


def membership_count(items: dict) -> int:
    return sum(1 for code in MEMBERSHIP_ITEMS if (items.get(code) or 0) >= 1)


def guardianship(items: dict) -> float | None:
    """Mean of four indicators that someone is around to interrupt the arc."""
    parts: list[float] = []
    if items.get("Q273") is not None:
        parts.append(1.0 if items["Q273"] in (1, 2) else 0.0)
    if items.get("Q270") is not None or items.get("Q271") is not None:
        shares_home = (items.get("Q270") or 0) >= 2 or (items.get("Q271") or 1) != 1
        parts.append(1.0 if shares_home else 0.0)
    if items.get("Q208") is not None and 1 <= items["Q208"] <= 5:
        parts.append((5 - items["Q208"]) / 4)
    if any(items.get(code) is not None for code in MEMBERSHIP_ITEMS):
        parts.append(1.0 if membership_count(items) > 0 else 0.0)
    return round(sum(parts) / len(parts), 4) if parts else None


def age_band(age: int | None) -> str | None:
    if age is None:
        return None
    for lo, hi, band in AGE_BANDS:
        if lo <= age <= hi:
            return band
    return None


def digital_repertoire(items: dict, age: int | None) -> str | None:
    """Approximate the bot's four repertoire bands from WVS media-use items.

    WVS asks how often each medium is used *to learn what is going on*, not
    about phone use in general, so this is a proxy. It is coarse on purpose:
    the four bands are the bot's own, so simulated and human participants can
    be set side by side.
    """
    freq = {code: items.get(code) for code in ("Q204", "Q205", "Q206", "Q207")}
    if all(v is None for v in freq.values()):
        return None

    def daily(code):
        return freq.get(code) == 1

    def at_least_monthly(code):
        return freq.get(code) is not None and freq[code] <= 3

    if daily("Q207") and (daily("Q206") or daily("Q204")):
        return "platform_native"
    if daily("Q204") or daily("Q206") or daily("Q207"):
        return "messaging_centred"
    if any(at_least_monthly(code) for code in freq):
        return "transactional_only"
    return "assisted_user"


def prior_victimisation(items: dict) -> str | None:
    """WVS asks about any crime in the past year, not scams specifically."""
    if items.get("Q144") == 1:
        return "self"
    if items.get("Q145") == 1:
        return "close_other"
    if items.get("Q144") == 2 or items.get("Q145") == 2:
        return "no"
    return None


def build_persona(row: dict) -> dict:
    items = row["items"]
    age = items.get("Q262")
    language_code = items.get("Q272")
    language_label, language_band = LANGUAGE.get(language_code, (None, None))
    birth_year = row["year"] - age if age is not None else None
    period = media_period(birth_year + COMING_OF_AGE) if birth_year is not None else None

    demographics = {
        "age": age,
        "sex": {1: "male", 2: "female"}.get(items.get("Q260")),
        "birth_year": birth_year,
        "region": REGION.get(row["region"]),
        "born_here": {1: True, 2: False}.get(items.get("Q263")),
        "ethnicity": ETHNICITY.get(items.get("Q290")),
        "language_at_home": language_label,
        "education": EDUCATION.get(items.get("Q275")),
        "employment": EMPLOYMENT.get(items.get("Q279")),
        "occupation": OCCUPATION.get(items.get("Q281")),
        "marital_status": MARITAL.get(items.get("Q273")),
        "children": items.get("Q274"),
        "household_size": items.get("Q270"),
        "lives_with_parents": None if items.get("Q271") is None else items["Q271"] != 1,
        "income_step": items.get("Q288"),
        "subjective_class": CLASS.get(items.get("Q287")),
        "savings_last_year": SAVINGS.get(items.get("Q286")),
        "religion": religion_label(row["country"], items.get("Q289")),
        "organisation_memberships": membership_count(items),
    }
    persona = {
        "id": f"{row['country']}-W7-{row['respondent']}",
        "source": {
            "survey": "World Values Survey Wave 7",
            "country": row["country"],
            "place": row["place"],
            "year": row["year"],
            "respondent": row["respondent"],
            "weight": round(row["weight"], 6),
            "region_code": row["region"],
        },
        "demographics": demographics,
        # The bot's demographic bands, valued exactly as its questionnaire stores them.
        "bot_profile": {
            "age_band": age_band(age),
            "language": language_band,
            "digital_repertoire": digital_repertoire(items, age),
            "prior_victimisation": prior_victimisation(items),
        },
        "media_era": {
            "coming_of_age_year": birth_year + COMING_OF_AGE if birth_year is not None else None,
            "period": period.name if period else None,
            "media": period.media if period else None,
        },
        "constructs": score_constructs(items),
        "items": items,
        # Answers never shown to the model; the truth for the fidelity check.
        "held_out": dict(row.get("held_out") or {}),
    }
    persona["profile"] = render_profile(persona)
    return persona


def row_of(persona: dict) -> dict:
    """The build input a persona came from, so it can be rebuilt with changed items."""
    src = persona["source"]
    return {
        "country": src["country"],
        "place": src["place"],
        "year": src["year"],
        "respondent": src["respondent"],
        "weight": src["weight"],
        "region": src.get("region_code"),
        "items": dict(persona["items"]),
        "held_out": dict(persona.get("held_out") or {}),
    }


def rebuild(persona: dict, items: dict | None = None) -> dict:
    """Re-derive every field (constructs, bands, era, profile) from items."""
    row = row_of(persona)
    if items is not None:
        row["items"] = dict(items)
    return build_persona(row)


# --- Panels ---------------------------------------------------------------


def weighted_sample(personas: list[dict], n: int, rng: random.Random) -> list[dict]:
    """Sample without replacement, probability proportional to the survey weight.

    Efraimidis-Spirakis keys: draw u^(1/w) per persona and keep the n largest.
    """
    if n >= len(personas):
        return list(personas)
    keyed = [(rng.random() ** (1.0 / max(p["source"]["weight"], 1e-9)), p) for p in personas]
    keyed.sort(key=lambda kv: kv[0], reverse=True)
    return [p for _, p in keyed[:n]]


def stratum_of(persona: dict, stratify: str) -> str:
    parts = []
    for key in stratify.split("+"):
        if key == "country":
            parts.append(persona["source"]["country"])
        elif key in persona["bot_profile"]:
            parts.append(str(persona["bot_profile"][key]))
        elif key == "media_period":
            parts.append(str(persona["media_era"]["period"]))
        else:
            raise SystemExit(f"Unknown stratification key {key!r}")
    return "|".join(parts)


def build_panel(personas: list[dict], n: int, stratify: str | None, seed: int) -> list[dict]:
    """A panel of n personas, split evenly across countries (and strata, if given).

    Within each cell the draw is weighted, so each cell is representative of
    its own population even when cells are equal-sized by design.
    """
    rng = random.Random(seed)
    key = f"country+{stratify}" if stratify else "country"
    cells: dict[str, list[dict]] = {}
    for persona in personas:
        cell = stratum_of(persona, key)
        if "None" in cell.split("|"):
            continue
        cells.setdefault(cell, []).append(persona)
    per_cell, extra = divmod(n, len(cells))
    panel: list[dict] = []
    for i, cell in enumerate(sorted(cells)):
        take = per_cell + (1 if i < extra else 0)
        panel.extend(weighted_sample(cells[cell], take, rng))
    rng.shuffle(panel)
    return panel


def write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for record in records:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    with Path(path).open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--panel", type=int, help="also write a weighted panel of this size")
    parser.add_argument(
        "--stratify",
        help="equal-size cells within each country, e.g. age_band, digital_repertoire, "
        "media_period, or age_band+digital_repertoire",
    )
    parser.add_argument("--seed", type=int, default=20261106)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    rows = load_wave7()
    personas = [build_persona(row) for row in rows]
    write_jsonl(args.out / "personas.jsonl", personas)
    by_country: dict[str, int] = {}
    for p in personas:
        by_country[p["source"]["country"]] = by_country.get(p["source"]["country"], 0) + 1
    print(f"{len(personas)} personas -> {args.out / 'personas.jsonl'}  {by_country}")

    if args.panel:
        panel = build_panel(personas, args.panel, args.stratify, args.seed)
        suffix = f"_{args.stratify.replace('+', '_')}" if args.stratify else ""
        path = args.out / f"panel_{args.panel}{suffix}.jsonl"
        write_jsonl(path, panel)
        cells: dict[str, int] = {}
        for p in panel:
            cell = stratum_of(p, f"country+{args.stratify}" if args.stratify else "country")
            cells[cell] = cells.get(cell, 0) + 1
        print(f"panel of {len(panel)} -> {path}")
        for cell, count in sorted(cells.items()):
            print(f"  {cell}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
