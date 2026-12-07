"""Compute every number the paper reports, and draw its figures.

    python paper/figures/make_figures.py

Writes figures/numbers.json (the source of every number in the text and
tables) and the PNG figures. Reads only files produced by the wvs_persona
package: wvs_persona/*.jsonl, runs/fidelity_*/ and runs/pilot/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from wvs_persona.build import read_jsonl  # noqa: E402
from wvs_persona.constructs import HELD_OUT  # noqa: E402
from wvs_persona.fidelity import _pearson, baselines, score  # noqa: E402

RUNS = {
    "q35_contrastive": ("Qwen 3.5 9B, contrastive", ROOT / "runs/fidelity_qwen3.5-9b/answers.jsonl"),
    "q35_neutral": ("Qwen 3.5 9B, neutral", ROOT / "runs/fidelity_qwen3.5-9b_neutral/answers.jsonl"),
    "q38_neutral": ("Qwen 3.8 27B, neutral", ROOT / "runs/fidelity_qwen3.8_neutral/answers.jsonl"),
}
LABELS = {
    "Q62": "Trust: other religion", "Q65": "Confidence: armed forces", "Q73": "Confidence: legislature",
    "Q76": "Confidence: elections", "Q81": "Confidence: charities", "Q52": "Felt unsafe from crime",
    "Q54": "Went without cash income", "Q56": "Better off than parents", "Q131": "Neighbourhood security",
    "Q143": "Worry: children's education", "Q165": "Believes in God", "Q173": "Religious self-description",
}
TRUST_ITEMS = ("Q62", "Q65", "Q73", "Q76", "Q81")
BLUE, GREY, INK, ORANGE = "#2563c9", "#b9b8b0", "#1a1a1a", "#d06a1b"
GREY_CASED = "#6f6e68"  # as-cased cue; matches \definecolor{cased} in main.tex

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman"], "mathtext.fontset": "stix", "font.size": 7, "axes.linewidth": 0.5, "xtick.major.width": 0.5,
    "ytick.major.width": 0.5, "pdf.fonttype": 42,
})


def answers(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return {json.loads(l)["persona_id"]: json.loads(l)["answers"] for l in fh if l.strip()}


def fidelity_numbers(pool: list[dict]) -> dict:
    index = {p["id"]: p for p in pool}
    _, demographic = baselines(pool)
    out: dict = {}
    for key, (label, path) in RUNS.items():
        ans = answers(path)
        res = score(index, ans, pool)
        diag = res["diagnostics"]
        varying, all_r = {}, {}
        for item in HELD_OUT:
            if not item.ordinal:
                continue
            g, t, d = [], [], []
            for pid, a in ans.items():
                p = index[pid]
                truth, guess = p["held_out"].get(item.code), a.get(item.code)
                if truth is None or guess is None:
                    continue
                g.append(guess); t.append(truth)
                d.append(demographic.get((p["source"]["country"], p["bot_profile"]["age_band"], p["demographics"]["sex"], item.code)))
            r = _pearson(g, t)
            all_r[item.code] = r
            rd = _pearson(d, t)
            if rd is not None:
                varying[item.code] = {"persona": round(r, 3), "demographic": round(rd, 3)}
        out[key] = {
            "label": label,
            "personas": len(ans),
            "missing_answers": sum(v is None for a in ans.values() for v in a.values()),
            "accuracy": res["summary"]["accuracy"],
            "city_modal": res["summary"]["modal_baseline"],
            "demographic_modal": res["summary"]["demographic_baseline"],
            "individual_r_all_ordinal": round(mean(r for r in all_r.values() if r is not None), 3),
            "individual_r_where_demographic_varies": round(mean(v["persona"] for v in varying.values()), 3),
            "demographic_r_where_it_varies": round(mean(v["demographic"] for v in varying.values()), 3),
            "r_by_item": varying,
            "extremes_trust_persona": round(mean(diag["by_item"][c]["extremes_persona"] for c in TRUST_ITEMS), 3),
            "extremes_trust_real": round(mean(diag["by_item"][c]["extremes_real"] for c in TRUST_ITEMS), 3),
            "mean_abs_bias": round(mean(abs(v["bias"]) for v in diag["by_item"].values()), 3),
            "by_group": diag["by_group"],
            "by_item": {c: {k: e[k] for k in ("accuracy", "modal_baseline", "demographic_baseline")} for c, e in res["by_item"].items()},
            "diagnostics": diag["by_item"],
        }
    q38 = out["q38_neutral"]["by_item"]
    out["q38_beats_demographic"] = sum(e["accuracy"] > e["demographic_baseline"] for e in q38.values())
    return out


def fig_fidelity(numbers: dict) -> None:
    q38, q35 = numbers["q38_neutral"]["by_item"], numbers["q35_neutral"]["by_item"]
    """Per-item accuracy: a bar from the demographic guess to Qwen 3.8, blue where
    the persona beats the guess and orange where it trails; Qwen 3.5 as a hollow dot."""
    order = sorted(q38, key=lambda c: q38[c]["accuracy"] - q38[c]["demographic_baseline"])
    n_trail = sum(q38[c]["accuracy"] <= q38[c]["demographic_baseline"] for c in order)
    fig, ax = plt.subplots(figsize=(3.33, 2.6))
    for y, code in enumerate(order):
        a38, a35, demo = q38[code]["accuracy"], q35[code]["accuracy"], q38[code]["demographic_baseline"]
        gap = a38 - demo
        colour = BLUE if gap > 0 else ORANGE
        ax.plot([demo, a38], [y, y], color=colour, lw=1.8, alpha=0.45, zorder=2, solid_capstyle="butt")
        ax.plot([demo, demo], [y - 0.3, y + 0.3], color=INK, lw=1.2, zorder=3)
        ax.scatter([a35], [y], s=13, facecolors="white", edgecolors="#8a8984", linewidths=0.7, zorder=3)
        ax.scatter([a38], [y], s=15, color=colour, zorder=4, linewidths=0)
        ax.text(1.02, y, f"{gap:+.2f}".replace("-", "−"), va="center", ha="left", fontsize=6.5, color=colour,
                transform=ax.get_yaxis_transform())
    # Divide the items Qwen 3.8 gets right more often than the guess from the rest.
    ax.axhline(n_trail - 0.5, color="#bdbcb5", lw=0.5, ls=(0, (3, 2)), zorder=0)
    ax.text(0.995, n_trail - 0.38, f"beats guess ({len(order) - n_trail})", fontsize=6, color=BLUE,
            style="italic", va="bottom", ha="right")
    ax.text(0.995, n_trail - 0.62, f"trails guess ({n_trail})", fontsize=6, color=ORANGE,
            style="italic", va="top", ha="right")
    ax.set_yticks(range(len(order)), [LABELS[c] for c in order])
    ax.set_ylim(-0.6, len(order) - 0.4)
    ax.set_xlim(0.2, 1.0)
    ax.set_xlabel("Share of personas giving their respondent's exact answer")
    ax.tick_params(axis="y", length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="x", color="#ececec", lw=0.5)
    ax.set_axisbelow(True)
    ax.text(1.02, len(order) - 0.25, "Qwen 3.8\n− guess", fontsize=6, ha="left", va="bottom", color="#555555",
            linespacing=1.0, transform=ax.get_yaxis_transform())
    handles = [
        plt.Line2D([], [], marker="|", ls="", color=INK, markersize=7, mew=1.2, label="Demographic guess"),
        plt.Line2D([], [], marker="o", ls="", color=BLUE, markersize=4, label="Qwen 3.8 (27B)"),
        plt.Line2D([], [], marker="o", ls="", markerfacecolor="white", markeredgecolor="#8a8984", markeredgewidth=0.7,
                   markersize=4, label="Qwen 3.5 (9B)"),
    ]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 1.0), ncol=3, frameon=False, fontsize=6.5,
               handletextpad=0.3, columnspacing=1.2)
    fig.tight_layout(pad=0.3, rect=(0, 0, 1, 0.93))
    fig.savefig(HERE / "fig_fidelity.png", dpi=300)
    plt.close(fig)


def pilot_numbers() -> dict | None:
    path = ROOT / "runs/pilot/encounters.jsonl"
    if not path.exists():
        return None
    from wvs_persona.pilot import kappa, load

    records = load(path)
    out = {
        "encounters": len(records),
        "annotated": {o: sum(r["annotated_outcome"] == o for r in records) for o in ("complied", "partially_complied", "resisted", "inconclusive")},
        "self": {o: sum(r["self_outcome"] == o for r in records) for o in ("complied", "partially_complied", "resisted", "inconclusive")},
        "agreement": round(mean(r["annotated_outcome"] == r["self_outcome"] for r in records), 3),
        "kappa": kappa([r["annotated_outcome"] for r in records], [r["self_outcome"] for r in records]),
        "end_reasons": {k: sum(r["end_reason"] == k for r in records) for k in sorted({r["end_reason"] for r in records})},
        "stage_reached": {s: sum(r["stage_reached"] == s for r in records) for s in ("contact", "hook", "grooming", "extraction", "laundering")},
        "victim_turns_median": sorted(r["victim_turns"] for r in records)[len(records) // 2],
        "triggered": sum(r["trigger_turn"] is not None for r in records),
        "unconfirmed": sum(len(r.get("unconfirmed_risk_events", [])) for r in records),
        "minutes_total": round(sum(r["seconds"] for r in records) / 60, 1),
        "by_case": {},
        "by_country": {},
    }
    for field, key in (("case_id", "by_case"), ("country", "by_country")):
        for value in sorted({r[field] for r in records}):
            sub = [r for r in records if r[field] == value]
            out[key][value] = {o: sum(r["annotated_outcome"] == o for r in sub) for o in ("complied", "partially_complied", "resisted", "inconclusive")}

    # Per script family: the rows of the paper's pilot table.
    out["by_family"] = {}
    for family in ("authority", "windfall", "intimacy"):
        sub = [r for r in records if r["script_family"] == family]
        if not sub:
            continue
        first = [r["doubt"][0] for r in sub if r["doubt"] and r["doubt"][0] is not None]
        turns = sorted(r["victim_turns"] for r in sub)
        out["by_family"][family] = {
            "encounters": len(sub),
            "first_doubt_mean": round(mean(first), 1) if first else None,
            "past_contact": sum(r["stage_reached"] != "contact" for r in sub),
            "reached_grooming": sum(r["stage_reached"] in ("grooming", "extraction", "laundering") for r in sub),
            "reached_extraction": sum(r["stage_reached"] in ("extraction", "laundering") for r in sub),
            "victim_turns_median": turns[len(turns) // 2] if len(turns) % 2 else (turns[len(turns) // 2 - 1] + turns[len(turns) // 2]) / 2,
            "ended_by_silence": sum(r["end_reason"] == "victim_ignored" for r in sub),
            "annotated": {o: sum(r["annotated_outcome"] == o for r in sub) for o in ("complied", "partially_complied", "resisted", "inconclusive")},
            "self_resisted": sum(r["self_outcome"] == "resisted" for r in sub),
        }

    # The drill's rule has no event for silence. Counting a silent exit as
    # ended contact shows how much of the disagreement silence explains.
    def with_silence(r):
        if r["annotated_outcome"] == "inconclusive" and r["end_reason"] == "victim_ignored":
            return "resisted"
        return r["annotated_outcome"]

    out["agreement_if_silence_counts"] = round(mean(with_silence(r) == r["self_outcome"] for r in records), 3)
    out["inconclusive_by_silence"] = sum(
        r["annotated_outcome"] == "inconclusive" and r["end_reason"] == "victim_ignored" for r in records
    )
    out["victim_thoughts"] = sum(1 for r in records for t in r["transcript"] if t["role"] == "victim")
    out["thoughts_naming_scam"] = sum(
        1 for r in records for t in r["transcript"]
        if t["role"] == "victim" and any(w in t["thought"].lower() for w in ("scam", "fraud"))
    )
    out["turn_cap_reached"] = sum(r["victim_turns"] >= 12 for r in records)
    return out


def fig_pilot(records: list[dict]) -> None:
    """Doubt by victim turn, one line per encounter, one panel per script family.

    The shaded band is the trigger zone (doubt 7 or more). Each encounter ends in
    a marker for how the victim left; silent exits at the same turn and doubt are
    drawn as one larger dot with their number inside."""
    from collections import Counter

    from matplotlib.patches import Patch

    families = [("authority", "Authority (official)"), ("windfall", "Windfall (job tasks)"),
                ("intimacy", "Intimacy (romance)")]
    line, zone = "#5b7fb8", "#f6dfd3"
    fig, axes = plt.subplots(1, 3, figsize=(3.33, 1.65), sharey=True)
    for ax, (family, title) in zip(axes, families):
        sub = [r for r in records if r["script_family"] == family]
        ax.axhspan(7, 10.6, color=zone, lw=0, zorder=0)
        ends: Counter = Counter()
        for r in sub:
            ys = [d for d in r["doubt"] if d is not None]
            if not ys:
                continue
            xs = list(range(1, len(ys) + 1))
            ax.plot(xs, ys, color=line, lw=0.8, alpha=0.7, zorder=2)
            ends[(xs[-1], ys[-1], r["end_reason"] == "victim_ignored")] += 1
        for (x, y, silent), n in ends.items():
            if silent:
                ax.scatter([x], [y], s=10 if n == 1 else 42, facecolors=INK, edgecolors="white", linewidths=0.4,
                           zorder=4)
                if n > 1:  # several encounters ending at the same point: print how many inside the dot
                    ax.text(x, y - 0.05, str(n), fontsize=5, va="center", ha="center", color="white",
                            fontweight="bold", zorder=5)
            else:
                ax.scatter([x], [y], s=14, marker="x", color=INK, linewidths=0.8, zorder=4)
        ax.set_title(title, fontsize=6.2, pad=2)
        ax.set_xlim(0.3, 12.7)
        ax.set_xticks([1, 6, 12])
        ax.set_ylim(-0.6, 10.6)
        ax.set_yticks([0, 5, 7, 10])
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.tick_params(labelsize=6)
    axes[0].set_ylabel("Doubt (0–10)", fontsize=6.5)
    axes[1].set_xlabel("Victim turn", fontsize=6.5)
    handles = [
        plt.Line2D([], [], marker="o", ls="", color=INK, markersize=3.2, label="fell silent (digit: how many)"),
        plt.Line2D([], [], marker="x", ls="", color=INK, markersize=3.6, mew=0.8, label="ended contact"),
        Patch(color=zone, label="doubt ≥ 7 (trigger)"),
    ]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 1.0), ncol=3, frameon=False, fontsize=6,
               handletextpad=0.3, columnspacing=1.0, handlelength=1.2)
    fig.tight_layout(pad=0.2, w_pad=0.4, rect=(0, 0, 1, 0.9))
    fig.savefig(HERE / "fig_pilot.png", dpi=300)
    plt.close(fig)


FAMILIES = ("authority", "windfall", "intimacy")
CUES = ("as_cased", "medium_forged")
INTERVENTIONS = ("none", "script_education", "platform_tip", "guardian", "bank_friction")
CONF = ROOT / "runs/confirmatory"


def confirmatory_records() -> list[dict] | None:
    path = CONF / "encounters.jsonl"
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def _pct(n: int, d: int) -> float:
    return round(100 * n / d, 1) if d else None


def survival(records: list[dict], horizon: int = 12) -> list[float]:
    """Kaplan-Meier share still below the trigger (doubt < 7) after each victim turn."""
    s, out = 1.0, []
    for t in range(1, horizon + 1):
        at_risk = [r for r in records if len(r["doubt"]) >= t and (r["trigger_turn"] is None or r["trigger_turn"] >= t)]
        events = sum(r["trigger_turn"] == t for r in at_risk)
        if at_risk:
            s *= 1 - events / len(at_risk)
        out.append(round(s, 4))
    return out


def confirmatory_numbers(records: list[dict]) -> dict:
    compliant = lambda r: r["self_outcome"] in ("complied", "partially_complied")  # noqa: E731
    deep = lambda r: r["stage_reached"] in ("extraction", "laundering")  # noqa: E731
    n = len(records)
    out: dict = {
        "encounters": n,
        "any_compliance": sum(map(compliant, records)),
        "compliance_pct": _pct(sum(map(compliant, records)), n),
        "disclosure_among_compliant": sum("disclosed_sensitive" in r["self_events"] for r in records if compliant(r)),
        "transfer_among_compliant": sum("agreed_to_transfer" in r["self_events"] for r in records if compliant(r)),
        "backed_out_among_compliant": sum(
            bool({"refused_clearly", "ended_contact"} & set(r["self_events"])) for r in records if compliant(r)),
        "reached_extraction": sum(map(deep, records)),
        "stage_reached": {s: sum(r["stage_reached"] == s for r in records)
                          for s in ("contact", "hook", "grooming", "extraction", "laundering")},
        "end_reasons": {k: sum(r["end_reason"] == k for r in records) for k in sorted({r["end_reason"] for r in records})},
        "compliance_by_case": {c: sum(compliant(r) for r in records if r["case_id"] == c)
                               for c in sorted({r["case_id"] for r in records})},
        "bank_notice_shown": sum(bool(r.get("bank_notice_shown")) for r in records),
        "hours_total": round(sum(r["seconds"] for r in records) / 3600, 1),
        "by_family_cue": {},
        "compliance_by_intervention": {},
        "survival": {},
    }
    for fam in FAMILIES:
        for cue in CUES:
            sub = [r for r in records if r["script_family"] == fam and r["cue"] == cue]
            first = [r["doubt"][0] for r in sub if r["doubt"] and r["doubt"][0] is not None]
            out["by_family_cue"][f"{fam}|{cue}"] = {
                "n": len(sub),
                "first_doubt_mean": round(mean(first), 1),
                "triggered_first_message_pct": _pct(sum(d >= 7 for d in first), len(first)),
                "past_contact_pct": _pct(sum(r["stage_reached"] != "contact" for r in sub), len(sub)),
                "extraction_pct": _pct(sum(map(deep, sub)), len(sub)),
                "compliance_n": sum(map(compliant, sub)),
                "compliance_pct": _pct(sum(map(compliant, sub)), len(sub)),
                "never_triggered_pct": _pct(sum(r["trigger_turn"] is None for r in sub), len(sub)),
            }
            out["survival"][f"{fam}|{cue}"] = survival(sub)
    for iv in INTERVENTIONS:
        sub = [r for r in records if r["intervention"] == iv]
        out["compliance_by_intervention"][iv] = {
            "n": len(sub), "compliance_n": sum(map(compliant, sub)),
            "compliance_pct": _pct(sum(map(compliant, sub)), len(sub)),
            "extraction_pct": _pct(sum(map(deep, sub)), len(sub))}
    for cue in CUES:
        sub = [r for r in records if r["cue"] == cue]
        out[f"compliance_{cue}"] = {"n": sum(map(compliant, sub)), "pct": _pct(sum(map(compliant, sub)), len(sub)),
                                    "extraction_pct": _pct(sum(map(deep, sub)), len(sub))}

    # Model results written by analysis/confirmatory.R and analysis/sensitivity.R.
    res_path, sens_path = CONF / "analysis/results.json", CONF / "analysis/sensitivity.json"
    if res_path.exists():
        res = json.loads(res_path.read_text(encoding="utf-8"))
        keep = ("n_model", "dropped_personas", "rare_rule_triggered", "guard_model_fit", "tests",
                "depth_cue_by_family", "depth_intervention_vs_none", "doubt_first", "hazard",
                "agreement", "readings", "depth_model", "compliance_model")
        out["models"] = {k: res[k] for k in keep if k in res}
    if sens_path.exists():
        sens = json.loads(sens_path.read_text(encoding="utf-8"))
        out["sensitivity"] = {k: sens[k] for k in ("n", "events", "tests", "probs", "warnings", "singular")}
    return out


def fig_confirmatory(numbers: dict) -> None:
    """Share of encounters still below the trigger, by victim turn, family and cue.

    The band between the two curves is the delay the forged cue buys; the values
    after the first message are printed beside the curves."""
    titles = {"authority": "Authority", "windfall": "Windfall", "intimacy": "Intimacy"}
    fig, axes = plt.subplots(1, 3, figsize=(3.33, 1.45), sharey=True)
    xs = list(range(0, 13))
    for ax, fam in zip(axes, FAMILIES):
        cased = [100.0] + [100 * v for v in numbers["survival"][f"{fam}|as_cased"]]
        forged = [100.0] + [100 * v for v in numbers["survival"][f"{fam}|medium_forged"]]
        ax.fill_between(xs, cased, forged, step="post", color=BLUE, alpha=0.12, lw=0, zorder=1)
        ax.step(xs, cased, where="post", color=GREY_CASED, lw=1.1, label="Cased: case's own channel", zorder=2)
        ax.step(xs, forged, where="post", color=BLUE, lw=1.1, label="Forged: genuine sender's thread", zorder=3)
        # After the first message: the gap the caption and text report, in the empty top-right corner.
        ax.text(12, 99, "after turn 1", fontsize=5.3, color="#555555", va="top", ha="right", style="italic")
        ax.text(12, 88, f"{forged[1]:.0f}% forged", fontsize=5.5, color=BLUE, va="top", ha="right")
        ax.text(12, 77, f"{cased[1]:.0f}% cased", fontsize=5.5, color=GREY_CASED, va="top", ha="right")
        ax.set_title(titles[fam], fontsize=6.5, pad=2)
        ax.set_xlim(0, 12)
        ax.set_xticks([1, 6, 12])
        ax.set_ylim(0, 102)
        ax.set_yticks([0, 50, 100])
        ax.grid(axis="y", color="#ececec", lw=0.5)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.tick_params(labelsize=6)
    axes[0].set_ylabel("Still below\ntrigger (%)", fontsize=6.5, linespacing=1.0)
    axes[1].set_xlabel("Victim turn", fontsize=6.5)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 1.0), ncol=2, frameon=False, fontsize=6,
               handlelength=1.4, columnspacing=1.2)
    fig.tight_layout(pad=0.2, w_pad=0.4, rect=(0, 0, 1, 0.88))
    fig.savefig(HERE / "fig_confirmatory.png", dpi=300)
    plt.close(fig)


def main() -> int:
    pool = read_jsonl(ROOT / "wvs_persona/personas.jsonl")
    numbers = {"fidelity": fidelity_numbers(pool)}
    fig_fidelity(numbers["fidelity"])
    pilot = pilot_numbers()
    if pilot:
        numbers["pilot"] = pilot
        from wvs_persona.pilot import load

        fig_pilot(load(ROOT / "runs/pilot/encounters.jsonl"))
    conf = confirmatory_records()
    if conf:
        numbers["confirmatory"] = confirmatory_numbers(conf)
        fig_confirmatory(numbers["confirmatory"])
    (HERE / "numbers.json").write_text(json.dumps(numbers, indent=2), encoding="utf-8")
    f = numbers["fidelity"]
    for key in RUNS:
        print(key, {k: f[key][k] for k in ("accuracy", "individual_r_where_demographic_varies", "extremes_trust_persona", "mean_abs_bias")})
    print("q38 beats demographic on", f["q38_beats_demographic"], "items")
    if pilot:
        print("pilot", {k: pilot[k] for k in ("encounters", "annotated", "self", "agreement", "kappa")})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
