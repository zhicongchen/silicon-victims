"""Persona fidelity: do personas give their respondents' answers to unseen questions?

Every persona is asked the held-out WVS items (constructs.HELD_OUT), which its
respondent answered but which never appear in its profile. Its answers are
scored against the respondent's, and against two baselines a persona must beat
to be worth its profile:

- `modal`: the city's most common answer (weighted), the same for everyone;
- `demographic`: the most common answer in the respondent's city x age band x sex.

A persona that does no better than `demographic` is being driven by its
demographics, not by the rest of its profile - the flattening the paper warns
about. Subgroup fidelity (Argyle et al.'s sense) is the correlation, across
city x age-band cells, between personas' mean answers and respondents' mean
answers on each ordinal item.

    python -m wvs_persona.fidelity --panel wvs_persona/panel_400_age_band.jsonl --dry-run
    python -m wvs_persona.fidelity --panel ... --provider ollama --model qwen3.8:latest --out runs/fidelity
    python -m wvs_persona.fidelity --score runs/fidelity/answers.jsonl

Use the same provider and model as the victim side of the simulation: it is
that model's reading of the profiles that needs checking.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from .build import OUT, read_jsonl
from .constructs import HELD_OUT

# Prompt variants, kept so fidelity can be compared across wordings. "contrastive"
# was the first version; its "not the most common answer" may push a model
# toward the ends of every scale.
INSTRUCTIONS = {
    "contrastive": "Answer each one as this person would: their own honest answer, not the most common answer and not the most desirable one.",
    "neutral": "Answer each one as this person would.",
}

SYSTEM = """You are one specific, real person, described below from their own answers to a social survey. A survey interviewer now asks you some further questions. {instruction} Never mention being an AI or a simulation.

# Who you are

{profile}

# What to return

One JSON object with one answer code for each question, keyed by the question's code."""


def schema() -> dict:
    return {
        "type": "object",
        "properties": {item.code: {"type": "integer", "enum": item.codes} for item in HELD_OUT},
        "required": [item.code for item in HELD_OUT],
        "additionalProperties": False,
    }


def questions(place: str) -> str:
    lines = []
    for item in HELD_OUT:
        options = "; ".join(f"{code} = {label}" for code, label in item.options)
        lines.append(f"{item.code}. {item.text(place)} ({options})")
    return "Please answer these questions.\n\n" + "\n".join(lines)


def normalise(payload: dict | None) -> dict[str, int | None]:
    payload = payload or {}
    out: dict[str, int | None] = {}
    for item in HELD_OUT:
        try:
            value = int(payload.get(item.code))
        except (TypeError, ValueError):
            value = None
        out[item.code] = value if value in item.codes else None
    return out


def system_prompt(persona: dict, variant: str = "neutral") -> str:
    return SYSTEM.format(profile=persona["profile"], instruction=INSTRUCTIONS[variant])


async def ask(engine, persona: dict, max_tokens: int = 600, variant: str = "neutral") -> dict[str, int | None]:
    """One call per persona: all held-out items at once."""
    payload, refused = await engine._structured_call(
        system_prompt(persona, variant),
        [{"role": "user", "content": questions(persona["source"]["place"])}],
        schema(),
        max_tokens,
    )
    return normalise(None if refused else payload)


# --- Scoring --------------------------------------------------------------------


def _weighted_mode(pairs: list[tuple[int, float]]) -> int | None:
    tally: Counter = Counter()
    for value, weight in pairs:
        if value is not None:
            tally[value] += weight
    return tally.most_common(1)[0][0] if tally else None


def baselines(pool: list[dict]) -> tuple[dict, dict]:
    """Weighted modal answers by city, and by city x age band x sex."""
    by_city: dict[tuple, list] = defaultdict(list)
    by_cell: dict[tuple, list] = defaultdict(list)
    for p in pool:
        city = p["source"]["country"]
        cell = (city, p["bot_profile"]["age_band"], p["demographics"]["sex"])
        for item in HELD_OUT:
            pair = (p["held_out"].get(item.code), p["source"]["weight"])
            by_city[(city, item.code)].append(pair)
            by_cell[cell + (item.code,)].append(pair)
    modal = {k: _weighted_mode(v) for k, v in by_city.items()}
    demographic = {k: _weighted_mode(v) for k, v in by_cell.items()}
    return modal, demographic


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3:
        return None
    mx, my = mean(xs), mean(ys)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    return None if sxx == 0 or syy == 0 else sxy / (sxx * syy) ** 0.5


def score(personas: dict[str, dict], answers: dict[str, dict], pool: list[dict]) -> dict:
    """Item-level and construct-level fidelity against both baselines."""
    modal, demographic = baselines(pool)
    items: dict[str, dict] = {}
    cells: dict[tuple, list] = defaultdict(list)
    for item in HELD_OUT:
        hits = {"persona": [], "modal": [], "demographic": []}
        errors: list[float] = []
        span = max(item.codes) - min(item.codes)
        for pid, given in answers.items():
            p = personas.get(pid)
            truth = p["held_out"].get(item.code) if p else None
            guess = given.get(item.code)
            if truth is None or guess is None:
                continue
            city = p["source"]["country"]
            hits["persona"].append(guess == truth)
            hits["modal"].append(modal.get((city, item.code)) == truth)
            hits["demographic"].append(
                demographic.get((city, p["bot_profile"]["age_band"], p["demographics"]["sex"], item.code)) == truth
            )
            if item.ordinal:
                errors.append(abs(guess - truth) / span)
                cells[(item.code, city, p["bot_profile"]["age_band"])].append((guess, truth))
        n = len(hits["persona"])
        entry = {
            "item": item.code,
            "construct": item.construct,
            "n": n,
            "accuracy": round(mean(hits["persona"]), 3) if n else None,
            "modal_baseline": round(mean(hits["modal"]), 3) if n else None,
            "demographic_baseline": round(mean(hits["demographic"]), 3) if n else None,
            "mean_abs_error": round(mean(errors), 3) if errors else None,
        }
        if item.ordinal:
            pairs = [(mean(g for g, _ in v), mean(t for _, t in v)) for k, v in cells.items() if k[0] == item.code and len(v) >= 5]
            r = _pearson([g for g, _ in pairs], [t for _, t in pairs])
            entry["subgroup_r"] = None if r is None else round(r, 3)
        items[item.code] = entry

    constructs: dict[str, dict] = {}
    for construct in sorted({i.construct for i in HELD_OUT}):
        rows = [e for e in items.values() if e["construct"] == construct and e["n"]]
        if rows:
            constructs[construct] = {
                key: round(mean(e[key] for e in rows), 3)
                for key in ("accuracy", "modal_baseline", "demographic_baseline")
            }
    overall = [e for e in items.values() if e["n"]]
    summary = {
        key: round(mean(e[key] for e in overall), 3) if overall else None
        for key in ("accuracy", "modal_baseline", "demographic_baseline")
    }
    return {
        "summary": summary,
        "by_construct": constructs,
        "by_item": items,
        "diagnostics": diagnostics(personas, answers),
    }


def diagnostics(personas: dict[str, dict], answers: dict[str, dict]) -> dict:
    """How persona answers differ from real ones, beyond hit rates.

    - bias: mean persona answer minus mean real answer (in answer codes);
    - sd_ratio: spread of persona answers over spread of real ones (< 1 = flattened);
    - extremes: share of answers at either end of the scale, persona vs real;
    - construct r: correlation of the answer with the persona's linked construct,
      persona vs real. A persona r far above the real one means the model ties
      the answer to the profile more tightly than people do (hyper-coherence).
    Q56 is nominal and has no numeric diagnostics.
    """
    from statistics import pstdev

    by_item: dict[str, dict] = {}
    for item in HELD_OUT:
        if item.code == "Q56":
            continue
        rows = []
        for pid, given in answers.items():
            p = personas.get(pid)
            truth = p["held_out"].get(item.code) if p else None
            guess = given.get(item.code)
            if truth is not None and guess is not None:
                rows.append((guess, truth, p["constructs"].get(item.construct)))
        if len(rows) < 3:
            continue
        guesses, truths = [g for g, _, _ in rows], [t for _, t, _ in rows]
        ends = (min(item.codes), max(item.codes))
        with_construct = [(g, t, c) for g, t, c in rows if c is not None]
        r_persona = _pearson([c for _, _, c in with_construct], [g for g, _, _ in with_construct])
        r_real = _pearson([c for _, _, c in with_construct], [t for _, t, _ in with_construct])
        by_item[item.code] = {
            "bias": round(mean(guesses) - mean(truths), 3),
            "sd_ratio": round(pstdev(guesses) / pstdev(truths), 3) if pstdev(truths) else None,
            "extremes_persona": round(mean(g in ends for g in guesses), 3),
            "extremes_real": round(mean(t in ends for t in truths), 3),
            "construct_r_persona": None if r_persona is None else round(r_persona, 3),
            "construct_r_real": None if r_real is None else round(r_real, 3),
        }

    groups: dict[str, list[bool]] = defaultdict(list)
    for pid, given in answers.items():
        p = personas.get(pid)
        if not p:
            continue
        for item in HELD_OUT:
            truth, guess = p["held_out"].get(item.code), given.get(item.code)
            if truth is None or guess is None:
                continue
            for key in (p["source"]["country"], p["bot_profile"]["age_band"]):
                groups[str(key)].append(guess == truth)
    by_group = {k: {"accuracy": round(mean(v), 3), "answers": len(v)} for k, v in sorted(groups.items())}
    return {"by_item": by_item, "by_group": by_group}


def report_markdown(result: dict) -> str:
    lines = ["| Item | Construct | n | Persona | City modal | Demographic modal | MAE | Subgroup r |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for e in result["by_item"].values():
        lines.append(
            f"| {e['item']} | {e['construct']} | {e['n']} | {e['accuracy']} | {e['modal_baseline']} | "
            f"{e['demographic_baseline']} | {e.get('mean_abs_error')} | {e.get('subgroup_r')} |"
        )
    s = result["summary"]
    lines.append(f"\nMean accuracy {s['accuracy']} vs city modal {s['modal_baseline']} "
                 f"vs demographic modal {s['demographic_baseline']}.")
    diag = result.get("diagnostics")
    if diag:
        lines += ["", "| Item | Bias (persona - real) | SD ratio | Extremes persona / real | r with construct persona / real |",
                  "| --- | --- | --- | --- | --- |"]
        for code, d in diag["by_item"].items():
            lines.append(
                f"| {code} | {d['bias']:+.2f} | {d['sd_ratio']} | {d['extremes_persona']} / {d['extremes_real']} | "
                f"{d['construct_r_persona']} / {d['construct_r_real']} |"
            )
        lines.append("\nAccuracy by group: " + ", ".join(
            f"{k} {v['accuracy']} (n={v['answers']})" for k, v in diag["by_group"].items()
        ))
    return "\n".join(lines)


# --- CLI ------------------------------------------------------------------------


async def run(args) -> int:
    pool = read_jsonl(args.pool)
    index = {p["id"]: p for p in pool}
    if args.score:
        answers = {json.loads(l)["persona_id"]: json.loads(l)["answers"] for l in args.score.open(encoding="utf-8")}
        result = score(index, answers, pool)
        print(report_markdown(result))
        return 0

    personas = read_jsonl(args.panel)[: args.limit] if args.limit else read_jsonl(args.panel)
    if args.dry_run:
        p = personas[0]
        print(system_prompt(p, args.prompt))
        print("\n--- user ---\n" + questions(p["source"]["place"]))
        print(f"\n{len(personas)} personas would be asked {len(HELD_OUT)} items each, one call per persona.")
        return 0

    from .simulate import build_victim_engine, import_scamdrill

    import_scamdrill(args.scamdrill)
    from scamdrill.config import Config

    engine = build_victim_engine(args.provider, args.model, Config.from_env())
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / "answers.jsonl"
    done = {json.loads(l)["persona_id"] for l in path.open(encoding="utf-8")} if path.exists() else set()
    gate = asyncio.Semaphore(args.concurrency)

    async def one(p):
        async with gate:
            answers = await ask(engine, p, variant=args.prompt)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"persona_id": p["id"], "model": engine.label, "prompt": args.prompt, "answers": answers}) + "\n")

    await asyncio.gather(*(one(p) for p in personas if p["id"] not in done))
    answers = {json.loads(l)["persona_id"]: json.loads(l)["answers"] for l in path.open(encoding="utf-8")}
    result = score(index, answers, pool)
    (args.out / "fidelity.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (args.out / "fidelity.md").write_text(report_markdown(result), encoding="utf-8")
    print(report_markdown(result))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--panel", type=Path, default=OUT / "panel_400_age_band.jsonl")
    parser.add_argument("--pool", type=Path, default=OUT / "personas.jsonl", help="all personas, for the baselines")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--provider", choices=["ollama", "anthropic"], default="ollama")
    parser.add_argument("--model")
    parser.add_argument("--scamdrill", type=Path)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--out", type=Path, default=Path("runs") / "fidelity")
    parser.add_argument("--prompt", choices=sorted(INSTRUCTIONS), default="neutral", help="instruction wording")
    parser.add_argument("--score", type=Path, help="score an existing answers.jsonl without calling a model")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
