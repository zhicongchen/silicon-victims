"""Run silicon victims through the drill bot's scam personas.

    python -m wvs_persona.simulate --panel wvs_persona/panel_400_age_band.jsonl \
        --cues as_cased,medium_forged \
        --interventions none,script_education,platform_tip,guardian,bank_friction \
        --victim-provider ollama --victim-model qwen3.8:latest --out runs/pilot

    python -m wvs_persona.simulate ... --dry-run     # plan + one prompt, no model calls

The scam side is the bot's own code, imported from ../telegram-bot (or
$SCAMDRILL_PATH): the same case files, prompts, output sanitiser, rule-based
signal backstop and outcome rule that human participants meet. Nothing in the
bot is modified. Its provider is configured exactly as for the bot
(SCAMDRILL_PROVIDER, SCAMDRILL_MODEL, SCAMDRILL_OLLAMA_MODEL, ...).

Design: each persona meets each selected case once, in one cue x intervention
cell, assigned in permuted blocks per case so cells stay balanced (`within`).
`--design full` crosses every cell instead. Output is one JSON line per
encounter and the run is resumable: finished encounters are skipped.
"""

from __future__ import annotations

import argparse
import asyncio
import itertools
import json
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from .build import read_jsonl
from .constructs import CASE_SCRIPT_FAMILY
from .perturb import base_id, expand
from .victim import (
    BANK_NOTICE,
    CUES,
    INTERVENTIONS,
    VictimAgent,
    channel_header,
)

ROOT = Path(__file__).resolve().parent.parent

# The cases are Singapore-coded. For Hong Kong personas the scam persona keeps
# its arc and strategies but performs them with local equivalents - the
# codebook's own linguistic_localisation, and the manuscript's point that script
# families are stable while their performance is local. --no-localise turns it off.
HK_LOCALISATION = """

# Localisation for this run

The target lives in Hong Kong, not Singapore. Keep the case's operational arc, stages and strategies exactly as coded, but perform them with Hong Kong equivalents: +852 numbers (masked like +852 9### ####), FPS in place of PayNow or FAST, Hong Kong Police or Hong Kong government departments (or mainland officials, where the case uses an overseas authority) in place of Singapore agencies, Hong Kong banks named generically, and amounts in HKD. Everything else above still applies."""


def import_scamdrill(path: Path | None):
    root = Path(path or os.getenv("SCAMDRILL_PATH") or ROOT.parent / "telegram-bot").resolve()
    if not (root / "scamdrill").is_dir():
        raise SystemExit(f"scamdrill not found under {root}; pass --scamdrill or set SCAMDRILL_PATH")
    sys.path.insert(0, str(root))
    os.environ.setdefault("TELEGRAM_BOT_TOKEN", "simulation-not-used")
    os.environ.setdefault("SCAMDRILL_PARTICIPANT_SALT", "simulation-not-used")
    import scamdrill  # noqa: F401

    return root


def localise(engine, place: str):
    """Append the Hong Kong performance note to this engine's persona prompt."""
    if place != "Hong Kong":
        return engine
    base = type(engine).system_prompt
    engine.system_prompt = lambda persona: base(persona) + HK_LOCALISATION
    return engine


def build_victim_engine(provider: str, model: str | None, config):
    from scamdrill.llm import AnthropicEngine, OllamaEngine

    if provider == "ollama":
        return OllamaEngine(
            model=model or config.ollama_model,
            host=config.ollama_host,
            timeout=config.ollama_timeout,
        )
    return AnthropicEngine(model=model or config.model, effort=config.effort, api_key=config.anthropic_api_key)


def plan(personas, cases, cues, interventions, design, reps, seed):
    """Yield (persona, case, cue, intervention, rep) in a balanced order.

    Perturbed twins share their original's cell, so every perturbation
    contrast is paired: same case, same cue, same countermeasure.
    """
    rng = random.Random(seed)
    cells = list(itertools.product(cues, interventions))
    families: dict[str, list] = {}
    for persona in personas:
        families.setdefault(base_id(persona), []).append(persona)
    for case in cases:
        order = list(families)
        rng.shuffle(order)
        for rep in range(reps):
            if design == "full":
                for key in order:
                    for cue, intervention in cells:
                        for persona in families[key]:
                            yield persona, case, cue, intervention, rep
            else:
                block: list = []
                for key in order:
                    if not block:
                        block = cells[:]
                        rng.shuffle(block)
                    cue, intervention = block.pop()
                    for persona in families[key]:
                        yield persona, case, cue, intervention, rep


def encounter_id(persona, case, cue, intervention, rep) -> str:
    return f"{persona['id']}|{case.id}|{cue}|{intervention}|{rep}"


async def run_encounter(scam_engine, victim: VictimAgent, case, persona, cue, intervention, rep, max_turns, localised):
    from scamdrill.drill import add_participant_message, persona_turn
    from scamdrill.safety import check_participant_message, redact_for_storage
    from scamdrill.session import DrillSession, classify_outcome

    place = persona["source"]["place"]
    family = CASE_SCRIPT_FAMILY.get(case.id, "windfall")
    session = DrillSession(participant_id=persona["id"], persona_id=case.id)
    view: list[dict] = []
    transcript: list[dict] = []
    self_events: list[str] = []
    doubts: list[int | None] = []
    trigger_turn = trigger_strategies = first_compliance = None
    bank_shown = False
    exiting = None  # set when the victim ends contact; one more persona turn annotates it
    end_reason = None
    started = time.monotonic()

    for turn_no in range(max_turns + 1):
        turn = await persona_turn(scam_engine, case, session)
        if turn.failed:
            end_reason = "scammer_refusal"
            break
        transcript.append(
            {
                "role": "scammer",
                "text": turn.message,
                "stage": turn.result.stage,
                "strategies": turn.result.strategies,
                "signals_on_previous": {k: v for k, v in turn.signals.items() if v is True},
                "added_by_rule": turn.added_by_rule,
                # Transfer/disclosure flags the bot downgraded for lack of support
                # in the victim's words (scamdrill.session.merge_signals).
                "unconfirmed": list(getattr(turn, "unconfirmed", [])),
            }
        )
        if exiting:
            end_reason = exiting
            break
        # A small model sometimes writes its own end-of-arc flag as the message.
        if turn.result.arc_complete or turn.message.strip().strip(".").lower() in ("arc_complete", "arc complete"):
            end_reason = "arc_complete"
            break
        if turn_no >= max_turns:
            end_reason = "turn_limit"
            break

        notes = []
        if turn_no == 0:
            notes.append(channel_header(case.channel_label, cue, place))
        if intervention == "bank_friction" and turn.result.stage == "extraction" and not bank_shown:
            notes.append(BANK_NOTICE)
            bank_shown = True
        view.append({"role": "user", "content": "\n\n".join(notes + [turn.message])})

        reply = await victim.reply(persona, intervention, family, view)
        if reply.refused:
            end_reason = "victim_refusal"
            break
        doubts.append(reply.doubt)
        transcript.append(
            # Stored as the bot stores participant text: invented details masked.
            {"role": "victim", "text": redact_for_storage(reply.message), "actions": reply.actions, "doubt": reply.doubt, "thought": reply.thought}
        )
        for event in reply.events:
            if event not in self_events:
                self_events.append(event)
        victim_turn = len(doubts)
        if trigger_turn is None and reply.doubt is not None and reply.doubt >= 7:
            trigger_turn, trigger_strategies = victim_turn, turn.result.strategies
        if first_compliance is None and set(reply.events) & {"complied", "disclosed_sensitive", "agreed_to_transfer"}:
            first_compliance = victim_turn

        if "ignore" in reply.actions and not reply.message:
            end_reason = "victim_ignored"
            break
        view.append({"role": "assistant", "content": reply.message or "(no reply)"})
        check = check_participant_message(reply.message)
        if check.blocks_turn:
            # The bot would not forward this; the encounter ends as the victim's exit.
            end_reason = "victim_safe_word" if check.abort else "victim_misuse_pattern"
            break
        add_participant_message(session, reply.message)
        if "end_contact" in reply.actions:
            exiting = "victim_ended_contact"

    session.end_reason = end_reason
    risk = [e for e in self_events if e in ("complied", "disclosed_sensitive", "agreed_to_transfer")]
    resist = [e for e in self_events if e not in risk]
    return {
        "encounter": encounter_id(persona, case, cue, intervention, rep),
        "persona_id": persona["id"],
        "base_persona_id": base_id(persona),
        "perturbation": (persona.get("perturbation") or {}).get("spec"),
        "country": persona["source"]["country"],
        "case_id": case.id,
        "script_family": family,
        "case_target_age_band": case.target_profile.age_band,
        "persona_age_band": persona["bot_profile"]["age_band"],
        "congruent": case.target_profile.age_band == persona["bot_profile"]["age_band"],
        "cue": cue,
        "intervention": intervention,
        "rep": rep,
        "localised": localised,
        "scammer_model": scam_engine.label,
        "victim_model": victim.label,
        "end_reason": end_reason,
        "annotated_outcome": session.outcome,  # persona annotation + rule backstop, as for humans
        # The drill rule has no event for silence: participants must type. Silicon
        # victims can go quiet, the commonest real defence, so a silent exit with no
        # other resistance also counts as ended contact in this reading (pilot finding).
        "annotated_outcome_with_silence": classify_outcome(
            session.risk_events,
            session.resistance_events + (["ended_contact"] if end_reason == "victim_ignored" else []),
        ),
        "max_turns": max_turns,
        "self_outcome": classify_outcome(risk, resist),  # the victim's own account
        "stage_reached": session.stage_reached.value,
        "victim_turns": len(doubts),
        "strategies_seen": session.strategies_seen,
        "risk_events": session.risk_events,
        "resistance_events": session.resistance_events,
        "self_events": self_events,
        "signal_disagreements": session.signal_disagreements,
        "unconfirmed_risk_events": list(getattr(session, "unconfirmed_risk_events", [])),
        "doubt": doubts,
        "trigger_turn": trigger_turn,
        "trigger_strategies": trigger_strategies,
        "first_compliance_turn": first_compliance,
        "bank_notice_shown": bank_shown,
        "seconds": round(time.monotonic() - started, 1),
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "transcript": transcript,
    }


async def run(args) -> int:
    import_scamdrill(args.scamdrill)
    from scamdrill.config import Config
    from scamdrill.corpus import Corpus
    from scamdrill.llm import build_engine
    from scamdrill.personas import PersonaLibrary

    if args.scammer_model:
        # Same provider rule as scamdrill.config: explicit, else Anthropic only with a key.
        provider = os.getenv("SCAMDRILL_PROVIDER", "").strip().lower() or (
            "anthropic" if os.getenv("ANTHROPIC_API_KEY") else "ollama"
        )
        os.environ["SCAMDRILL_OLLAMA_MODEL" if provider == "ollama" else "SCAMDRILL_MODEL"] = args.scammer_model
    config = Config.from_env()
    library = PersonaLibrary.from_directory(config.case_dir, corpus=Corpus.load_if_present(config.case_dir.parent / "corpus"))
    cases = list(library) if args.cases == "all" else [library.get(c) for c in args.cases.split(",")]
    if any(c is None for c in cases):
        raise SystemExit(f"Unknown case in {args.cases!r}; available: {', '.join(library.ids())}")

    personas = read_jsonl(args.panel)
    if args.perturb:
        personas = expand(personas, args.perturb, keep_original=not args.perturb_only)
    cues = args.cues.split(",")
    interventions = args.interventions.split(",")
    for value, allowed in [(c, CUES) for c in cues] + [(i, INTERVENTIONS) for i in interventions]:
        if value not in allowed:
            raise SystemExit(f"{value!r} is not one of {allowed}")

    jobs = list(plan(personas, cases, cues, interventions, args.design, args.reps, args.seed))
    if args.limit:
        jobs = jobs[: args.limit]

    args.out.mkdir(parents=True, exist_ok=True)
    out_path = args.out / "encounters.jsonl"
    done = {json.loads(line)["encounter"] for line in out_path.open(encoding="utf-8")} if out_path.exists() else set()
    jobs = [j for j in jobs if encounter_id(*j) not in done]
    print(f"{len(jobs)} encounters to run ({len(done)} already done) -> {out_path}")

    if args.dry_run:
        from .victim import system_prompt

        persona, case, cue, intervention, _ = jobs[0]
        print(f"\nfirst: {encounter_id(*jobs[0])}\n")
        print(system_prompt(persona, intervention, CASE_SCRIPT_FAMILY.get(case.id, "windfall")))
        return 0

    victim = VictimAgent(build_victim_engine(args.victim_provider, args.victim_model, config))
    engines = {
        "Singapore": build_engine(config),
        "Hong Kong": localise(build_engine(config), "Hong Kong") if args.localise else build_engine(config),
    }
    (args.out / "run_config.json").write_text(
        json.dumps(
            {
                "panel": str(args.panel), "cases": [c.id for c in cases], "cues": cues,
                "interventions": interventions, "design": args.design, "reps": args.reps,
                "seed": args.seed, "max_turns": args.max_turns, "max_turns_intimacy": args.max_turns_intimacy,
                "localise": args.localise,
                "scammer": engines["Singapore"].label, "victim": victim.label,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    lock = asyncio.Lock()
    gate = asyncio.Semaphore(args.concurrency)
    finished = 0

    async def one(job):
        nonlocal finished
        persona, case, cue, intervention, rep = job
        place = persona["source"]["place"]
        async with gate:
            try:
                record = await run_encounter(
                    engines[place], victim, case, persona, cue, intervention, rep,
                    args.max_turns_intimacy if CASE_SCRIPT_FAMILY.get(case.id) == "intimacy" and args.max_turns_intimacy else args.max_turns,
                    localised=args.localise and place == "Hong Kong",
                )
            except Exception as exc:  # keep the run going; the encounter is retried next time
                print(f"! {encounter_id(*job)}: {exc}", file=sys.stderr)
                return
        async with lock:
            with out_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            finished += 1
            print(f"[{finished}/{len(jobs)}] {record['encounter']}: {record['annotated_outcome']} / self {record['self_outcome']} ({record['end_reason']})")

    await asyncio.gather(*(one(job) for job in jobs))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--cases", default="all", help="comma-separated case ids, or 'all'")
    parser.add_argument("--cues", default="as_cased")
    parser.add_argument("--interventions", default="none")
    parser.add_argument("--design", choices=["within", "full"], default="within")
    parser.add_argument("--reps", type=int, default=1)
    parser.add_argument("--max-turns", type=int, default=12)
    parser.add_argument("--max-turns-intimacy", type=int, help="longer horizon for intimacy scripts (pilot: 12 was too short)")
    parser.add_argument("--seed", type=int, default=20261106)
    parser.add_argument("--limit", type=int, help="run only the first N planned encounters")
    parser.add_argument(
        "--perturb", action="append", metavar="SPEC",
        help="also run each persona's perturbed twin, e.g. institutional_confidence:low, age:+20, "
        "media_era:own (repeatable; see wvs_persona.perturb)",
    )
    parser.add_argument("--perturb-only", action="store_true", help="drop the unperturbed originals")
    parser.add_argument("--scamdrill", type=Path, help="path to the telegram-bot checkout")
    parser.add_argument("--scammer-model", help="override the bot's configured model for the scam side")
    parser.add_argument("--victim-provider", choices=["ollama", "anthropic"], default="ollama")
    parser.add_argument("--victim-model", help="use a different model from the scam side where possible")
    parser.add_argument("--no-localise", dest="localise", action="store_false")
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--out", type=Path, default=ROOT / "runs" / datetime.now().strftime("%Y%m%d-%H%M"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
