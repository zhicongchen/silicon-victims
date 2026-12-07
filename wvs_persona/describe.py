"""Weighted descriptives of the persona pool, for the paper's Section 6.

    python -m wvs_persona.describe            # prints tables, writes CSVs

Every figure is weighted by the WVS design weight (W_WEIGHT) within country,
so it describes the adult population each survey represents, not the sample.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from .build import OUT, read_jsonl
from .constructs import CONSTRUCTS

ORDER_BANDS = ["18-29", "30-44", "45-59", "60+"]
ORDER_REPERTOIRE = ["platform_native", "messaging_centred", "transactional_only", "assisted_user"]
ORDER_PERIODS = ["pre-2000", "2000-2007", "2008-2014", "2015-2019"]


def frame(personas: list[dict]) -> pd.DataFrame:
    rows = []
    for p in personas:
        row = {
            "id": p["id"],
            "country": p["source"]["country"],
            "weight": p["source"]["weight"],
            "age": p["demographics"]["age"],
            "female": p["demographics"]["sex"] == "female",
            "period": p["media_era"]["period"],
            **{f"bot_{k}": v for k, v in p["bot_profile"].items()},
            **p["constructs"],
        }
        rows.append(row)
    return pd.DataFrame(rows)


def wmean(values: pd.Series, weights: pd.Series) -> float:
    mask = values.notna()
    if not mask.any():
        return float("nan")
    return float((values[mask] * weights[mask]).sum() / weights[mask].sum())


def wshare(df: pd.DataFrame, column: str, order: list[str]) -> pd.DataFrame:
    out = {}
    for country, g in df.groupby("country"):
        total = g.loc[g[column].notna(), "weight"].sum()
        out[country] = {v: g.loc[g[column] == v, "weight"].sum() / total * 100 for v in order}
    return pd.DataFrame(out).round(1)


def construct_table(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for c in CONSTRUCTS:
        entry = {"construct": c.name, "label": c.label, "bears_on": ", ".join(c.bears_on)}
        for country, g in df.groupby("country"):
            entry[f"{country}_mean"] = round(wmean(g[c.name], g["weight"]), 3)
            entry[f"{country}_missing_pct"] = round(g[c.name].isna().mean() * 100, 1)
        entry["SG_minus_HK"] = round(entry["SG_mean"] - entry["HK_mean"], 3)
        rows.append(entry)
    return pd.DataFrame(rows)


def reliability(personas: list[dict]) -> pd.DataFrame:
    """Cronbach's alpha per multi-item construct and country (listwise, unweighted)."""
    rows = []
    for c in CONSTRUCTS:
        if len(c.items) < 2:
            continue
        entry = {"construct": c.name, "items": len(c.items)}
        for country in ("HK", "SG"):
            m = pd.DataFrame(
                [{it.code: it.score(p["items"].get(it.code)) for it in c.items}
                 for p in personas if p["source"]["country"] == country]
            ).astype(float).dropna()
            k = m.shape[1]
            alpha = k / (k - 1) * (1 - m.var(ddof=1).sum() / m.sum(axis=1).var(ddof=1))
            entry[f"{country}_alpha"] = round(float(alpha), 2)
            entry[f"{country}_n"] = len(m)
        rows.append(entry)
    return pd.DataFrame(rows)


def by_age(df: pd.DataFrame, names: list[str]) -> pd.DataFrame:
    rows = []
    for (country, band), g in df.groupby(["country", "bot_age_band"]):
        entry = {"country": country, "age_band": band, "n": len(g)}
        for name in names:
            entry[name] = round(wmean(g[name], g["weight"]), 3)
        rows.append(entry)
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--personas", type=Path, default=OUT / "personas.jsonl")
    parser.add_argument("--out", type=Path, default=OUT / "describe")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    pd.set_option("display.width", 200)

    personas = read_jsonl(args.personas)
    df = frame(personas)
    args.out.mkdir(parents=True, exist_ok=True)

    summary = df.groupby("country").apply(
        lambda g: pd.Series(
            {
                "n": len(g),
                "mean_age": round(wmean(g["age"], g["weight"]), 1),
                "female_pct": round(wmean(g["female"].astype(float), g["weight"]) * 100, 1),
            }
        ),
        include_groups=False,
    )
    tables = {
        "summary": summary,
        "age_band": wshare(df, "bot_age_band", ORDER_BANDS),
        "language": wshare(df, "bot_language", ["chinese", "english", "malay", "tamil", "other"]),
        "digital_repertoire": wshare(df, "bot_digital_repertoire", ORDER_REPERTOIRE),
        "media_period": wshare(df, "period", ORDER_PERIODS),
        "prior_victimisation": wshare(df, "bot_prior_victimisation", ["self", "close_other", "no"]),
        "constructs": construct_table(df),
        "reliability": reliability(personas),
        "constructs_by_age": by_age(
            df,
            ["institutional_confidence", "bank_confidence", "financial_strain", "luck_orientation",
             "low_wellbeing", "guardianship", "digital_intensity", "generalised_trust", "stranger_trust"],
        ),
    }
    repertoire_by_age = {}
    for (country, band), g in df.groupby(["country", "bot_age_band"]):
        total = g.loc[g["bot_digital_repertoire"].notna(), "weight"].sum()
        repertoire_by_age[(country, band)] = {
            r: round(g.loc[g["bot_digital_repertoire"] == r, "weight"].sum() / total * 100, 1)
            for r in ORDER_REPERTOIRE
        }
    tables["repertoire_by_age"] = pd.DataFrame(repertoire_by_age).T

    for name, table in tables.items():
        table.to_csv(args.out / f"{name}.csv")
        print(f"\n== {name}\n{table.to_string()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
