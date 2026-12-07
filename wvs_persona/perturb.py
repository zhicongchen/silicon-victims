"""Counterfactual perturbations: change one thing about a persona, hold the rest.

Because profiles are rendered by template from survey answers, a persona can be
edited at the level of its answers and re-rendered, and every other sentence
stays word for word the same. Comparing a persona with its perturbed twin
estimates the effect of that one change on the model's behaviour (paper,
Section 7). Specs:

    <construct>:high | <construct>:low   every item of a construct set to its most / least
    guardianship:high | guardianship:low partner, shared home, frequent contact, a membership - or none
    age:+20 | age:-20 | age:=70          stated age only; practices held, era kept without its year
    media_era:<period> | media_era:own   the coming-of-age sentence only, without a year; age held
    set:Q69=1,Q70=1                      any item values
    blank                                the profile reduced to where the person lives

`media_era:own` is the matched control for age and era perturbations: it drops
the coming-of-age year exactly as they do, and changes nothing else.
"""

from __future__ import annotations

import re

from .build import rebuild
from .constructs import CONSTRUCT_INDEX, MEDIA_PERIODS, MEMBERSHIP_ITEMS
from .narrative import render_profile

PERIOD_INDEX = {p.name: p for p in MEDIA_PERIODS}
_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")


class PerturbationError(ValueError):
    pass


def available() -> list[str]:
    specs = []
    for c in CONSTRUCT_INDEX.values():
        if c.items or c.name == "guardianship":
            specs += [f"{c.name}:high", f"{c.name}:low"]
    specs += ["age:+20", "age:-20", "age:=<years>", "media_era:own"]
    specs += [f"media_era:{p.name}" for p in MEDIA_PERIODS]
    specs += ["set:<Qcode>=<value>,...", "blank"]
    return specs


def _sentences(profile: str) -> list[str]:
    return [s.strip() for s in _SENTENCE.split(profile) if s.strip() and not s.strip().endswith(":")]


def _guardianship(items: dict, level: str) -> dict:
    items = dict(items)
    if level == "high":
        items["Q273"] = 1  # married
        items["Q270"] = max(items.get("Q270") or 0, 3)
        items["Q208"] = 1  # talks with friends or colleagues daily
        if not any((items.get(code) or 0) >= 1 for code in MEMBERSHIP_ITEMS):
            items["Q105"] = 2  # an active membership
    else:
        if items.get("Q273") in (1, 2, None):
            items["Q273"] = 3 if (items.get("Q274") or 0) > 0 else 6  # divorced if a parent, else single
        items["Q270"] = 1
        items["Q271"] = 1
        items["Q208"] = 5
        for code in MEMBERSHIP_ITEMS:
            items[code] = 0
    return items


def _without_year(persona: dict, period=None) -> dict:
    era = dict(persona["media_era"])
    if period is not None:
        era.update(period=period.name, media=period.media)
    era["coming_of_age_year"] = None
    persona["media_era"] = era
    persona["profile"] = render_profile(persona)
    return persona


def perturb(persona: dict, spec: str) -> dict:
    """A new persona differing from `persona` only as `spec` says."""
    if "perturbation" in persona:
        raise PerturbationError(f"{persona['id']} is already perturbed; perturb the original")
    base_items = dict(persona["items"])
    kind, _, arg = spec.partition(":")

    if spec == "blank":
        new = rebuild(persona)
        new["profile"] = f"Who I am:\nI am an adult living in {persona['source']['place']}."
    elif kind == "guardianship" and arg in ("high", "low"):
        new = rebuild(persona, _guardianship(base_items, arg))
    elif kind in CONSTRUCT_INDEX and arg in ("high", "low"):
        construct = CONSTRUCT_INDEX[kind]
        if not construct.items:
            raise PerturbationError(f"{kind} has no items to set")
        items = dict(base_items)
        for item in construct.items:
            items[item.code] = int(item.high if arg == "high" else item.low)
        new = rebuild(persona, items)
    elif kind == "age":
        age = base_items.get("Q262")
        if age is None:
            raise PerturbationError(f"{persona['id']} has no stated age")
        m = re.fullmatch(r"([+-])(\d+)|=(\d+)", arg)
        if not m:
            raise PerturbationError(f"bad age spec {spec!r}; use age:+20, age:-20 or age:=70")
        target = int(m.group(3)) if m.group(3) else age + (1 if m.group(1) == "+" else -1) * int(m.group(2))
        target = max(18, min(target, 99))
        items = dict(base_items, Q262=target)
        new = rebuild(persona, items)
        # Hold the formative era: same media, no year that would betray the old age.
        new["media_era"] = dict(persona["media_era"])
        new = _without_year(new)
    elif kind == "media_era":
        new = rebuild(persona)
        if arg == "own":
            new = _without_year(new)
        elif arg in PERIOD_INDEX:
            new = _without_year(new, PERIOD_INDEX[arg])
        else:
            raise PerturbationError(f"unknown period {arg!r}; one of {', '.join(PERIOD_INDEX)} or 'own'")
    elif kind == "set":
        items = dict(base_items)
        for pair in arg.split(","):
            code, _, value = pair.partition("=")
            code = code.strip()
            if code not in base_items:
                raise PerturbationError(f"{code!r} is not a profile item")
            items[code] = int(value)
        new = rebuild(persona, items)
    else:
        raise PerturbationError(f"unknown perturbation {spec!r}; available: {', '.join(available())}")

    before, after = _sentences(persona["profile"]), _sentences(new["profile"])
    new["id"] = f"{persona['id']}~{spec}"
    new["perturbation"] = {
        "spec": spec,
        "base_id": persona["id"],
        "changed_items": {
            code: [base_items.get(code), new["items"].get(code)]
            for code in sorted(set(base_items) | set(new["items"]))
            if base_items.get(code) != new["items"].get(code)
        },
        "removed": [s for s in before if s not in after],
        "added": [s for s in after if s not in before],
    }
    return new


def expand(personas: list[dict], specs: list[str], keep_original: bool = True) -> list[dict]:
    """Each persona followed by its perturbed twins."""
    out: list[dict] = []
    for persona in personas:
        if keep_original:
            out.append(persona)
        out.extend(perturb(persona, spec) for spec in specs)
    return out


def base_id(persona: dict) -> str:
    return (persona.get("perturbation") or {}).get("base_id", persona["id"])
