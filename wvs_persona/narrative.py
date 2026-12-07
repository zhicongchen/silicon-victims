"""Render a persona as a first-person profile, deterministically.

The profile is written from the respondent's own answers by template, not by
a model, for two reasons. It is reproducible: the same respondent always
yields the same text. And it is auditable: each sentence traces to a WVS item,
so nothing about a person's susceptibility is invented - in particular, the
profile never tells the model how this person reacts to suspicious messages.
That is what the simulation is for.
"""

from __future__ import annotations

TRUST4 = {1: "completely", 2: "somewhat", 3: "not very much", 4: "not at all"}
CONF4 = {1: "a great deal of", 2: "quite a lot of", 3: "not very much", 4: "no"}
FREQ5 = {1: "every day", 2: "every week", 3: "about once a month", 4: "less than monthly", 5: "never"}
WORRY4 = {1: "very much", 2: "a great deal", 3: "not much", 4: "not at all"}
HAPPY4 = {1: "very happy", 2: "quite happy", 3: "not very happy", 4: "not at all happy"}
HEALTH5 = {1: "very good", 2: "good", 3: "fair", 4: "poor", 5: "very poor"}
PRAY8 = {
    1: "several times a day", 2: "once a day", 3: "several times a week", 4: "only at religious services",
    5: "only on special holy days", 6: "once a year", 7: "less often than once a year", 8: "never",
}
ATTEND7 = {
    1: "more than once a week", 2: "once a week", 3: "once a month", 4: "only on special holy days",
    5: "once a year", 6: "less often", 7: "practically never",
}


def _join(parts: list[str]) -> str:
    parts = [p for p in parts if p]
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def _join_or(parts: list[str]) -> str:
    joined = _join(parts)
    return joined[::-1].replace(" dna ", " ro ", 1)[::-1] if len(parts) > 1 else joined


def _scale(value, out_of: int = 10) -> str | None:
    return None if value is None else f"{value} out of {out_of}"


def _identity(p: dict) -> list[str]:
    d, src = p["demographics"], p["source"]
    lines = []
    who = f"I am a {d['age']}-year-old" if d["age"] is not None else "I am an adult"
    sex = {"male": "man", "female": "woman"}.get(d["sex"], "person")
    where = f" in {d['region']}, {src['place']}" if d["region"] else f" in {src['place']}"
    ethnic = f" {d['ethnicity']}" if d["ethnicity"] and not d["ethnicity"].startswith("another") else ""
    lines.append(f"{who}{ethnic} {sex} living{where}.")
    if d["born_here"] is False:
        lines.append(f"I was not born in {src['place']}; I moved here.")
    if d["language_at_home"]:
        lines.append(f"At home I mostly speak {d['language_at_home']}.")

    household = []
    if d["marital_status"]:
        household.append(f"I am {d['marital_status']}")
    if d["children"] is not None:
        household.append(
            "I have no children" if d["children"] == 0
            else f"I have {d['children']} child{'ren' if d['children'] != 1 else ''}"
        )
    if d["lives_with_parents"]:
        household.append("I live with my parents or parents-in-law")
    elif d["household_size"] is not None:
        # Household size and co-residence occasionally disagree in the raw data;
        # co-residence with parents is the more specific answer, so it wins.
        household.append(
            "I live alone" if d["household_size"] == 1
            else f"there are {d['household_size']} people in my household"
        )
    if household:
        sentence = _join(household)
        lines.append(sentence[0].upper() + sentence[1:] + ".")

    work = []
    if d["education"]:
        work.append(f"My highest education is {d['education']}")
    if d["employment"]:
        work.append(f"I {d['employment']}")
    occ = d["occupation"]
    if occ and occ != "have never had a paid job":
        work.append(f"my occupation is (or was) in {occ} work")
    elif occ:
        work.append("I have never had a paid job")
    if work:
        lines.append(_join(work) + ".")
    if d["religion"]:
        lines.append(f"I am {d['religion']}.")
    return lines


def _media(p: dict) -> list[str]:
    it = p["items"]
    sources = {
        "a daily newspaper": it.get("Q201"), "TV news": it.get("Q202"), "the radio": it.get("Q203"),
        "my mobile phone": it.get("Q204"), "email": it.get("Q205"), "the internet": it.get("Q206"),
        "social media": it.get("Q207"), "talking with friends or colleagues": it.get("Q208"),
    }
    by_freq: dict[str, list[str]] = {}
    for name, code in sources.items():
        if code in FREQ5:
            by_freq.setdefault(FREQ5[code], []).append(name)
    lines = []
    for freq in FREQ5.values():
        if freq in by_freq:
            if freq == "never":
                lines.append(f"I never use {_join_or(by_freq[freq])} to find out what is going on.")
            else:
                lines.append(f"I use {_join(by_freq[freq])} to find out what is going on {freq}.")
    era = p["media_era"]
    if era.get("media"):
        # A perturbed era carries no year, so it cannot contradict the stated age.
        when = f", around {era['coming_of_age_year']}," if era.get("coming_of_age_year") else ","
        lines.append(f"When I was coming of age{when} everyday communication meant {era['media']}.")
    return lines


def _trust(p: dict) -> list[str]:
    it = p["items"]
    lines = []
    if it.get("Q57") == 1:
        lines.append("Generally speaking, I think most people can be trusted.")
    elif it.get("Q57") == 2:
        lines.append("Generally speaking, I think you need to be very careful in dealing with people.")
    trust = []
    for code, who in (("Q58", "my family"), ("Q59", "my neighbours"), ("Q60", "people I know personally"),
                      ("Q61", "people I meet for the first time"), ("Q63", "people of another nationality")):
        if it.get(code) in TRUST4:
            trust.append(f"{who} {TRUST4[it[code]]}")
    if trust:
        lines.append("I trust " + _join(trust) + ".")

    conf = {}
    for code, inst in (("Q69", "the police"), ("Q70", "the courts"), ("Q71", "the government"),
                       ("Q74", "the civil service"), ("Q78", "banks"), ("Q77", "major companies"),
                       ("Q66", "the press"), ("Q67", "television")):
        if it.get(code) in CONF4:
            conf.setdefault(CONF4[it[code]], []).append(inst)
    for level in CONF4.values():
        if level in conf:
            lines.append(f"I have {level} confidence in {_join(conf[level])}.")
    if it.get("Q45") == 1:
        lines.append("I think greater respect for authority would be a good thing.")
    elif it.get("Q45") == 3:
        lines.append("I think greater respect for authority would be a bad thing.")
    return lines


def _money(p: dict) -> list[str]:
    it, d = p["items"], p["demographics"]
    lines = []
    if d["savings_last_year"]:
        lines.append(f"Over the past year my household {d['savings_last_year']}.")
    parts = []
    if d["income_step"] is not None:
        parts.append(f"I would put my household at step {d['income_step']} of 10 on income")
    if d["subjective_class"]:
        parts.append(f"I see myself as {d['subjective_class']}")
    if parts:
        lines.append(_join(parts) + ".")
    if it.get("Q50") is not None:
        lines.append(f"My satisfaction with my household's finances is {_scale(it['Q50'])}.")
    if it.get("Q142") in WORRY4:
        lines.append(f"I worry {WORRY4[it['Q142']]} about losing my job or not finding one.")
    if it.get("Q110") is not None:
        v = it["Q110"]
        if v <= 4:
            lines.append("I believe hard work usually brings a better life.")
        elif v >= 7:
            lines.append("I believe getting ahead is more a matter of luck and connections than hard work.")
        else:
            lines.append("I am in two minds about whether hard work or luck and connections bring success.")
    justify = [(code, what) for code, what in (("Q177", "claiming government benefits you are not entitled to"),
                                               ("Q180", "cheating on taxes"), ("Q181", "accepting a bribe"))
               if it.get(code) is not None]
    if justify:
        never = [what for code, what in justify if it[code] == 1]
        sometimes = [what for code, what in justify if it[code] >= 4]
        if never:
            lines.append(f"I think {_join(never)} can never be justified.")
        if sometimes:
            lines.append(f"I think {_join(sometimes)} can sometimes be justified.")
    return lines


def _life(p: dict) -> list[str]:
    it = p["items"]
    lines = []
    imp = {1: "very important", 2: "rather important", 3: "not very important", 4: "not at all important"}
    parts = []
    for code, what, verb in (("Q1", "family", "is"), ("Q2", "friends", "are"), ("Q6", "religion", "is")):
        if it.get(code) in imp:
            parts.append(f"{what} {verb} {imp[it[code]]}")
    if parts:
        lines.append("In my life, " + _join(parts) + ".")
    if it.get("Q27") in (1, 2):
        lines.append("One of my main goals in life has been to make my parents proud.")
    if it.get("Q46") in HAPPY4:
        lines.append(f"Taking all things together, I am {HAPPY4[it['Q46']]}.")
    if it.get("Q49") is not None:
        lines.append(f"My satisfaction with my life as a whole is {_scale(it['Q49'])}.")
    if it.get("Q47") in HEALTH5:
        lines.append(f"My health is {HEALTH5[it['Q47']]}.")
    if it.get("Q48") is not None:
        lines.append(f"How much free choice and control I feel I have over my life: {_scale(it['Q48'])}.")
    if it.get("Q164") is not None:
        lines.append(f"The importance of God in my life is {_scale(it['Q164'])}.")
    if it.get("Q172") in PRAY8 and it["Q172"] != 8:
        lines.append(f"I pray {PRAY8[it['Q172']]}.")
    if it.get("Q171") in ATTEND7 and it["Q171"] <= 3:
        lines.append(f"I attend religious services {ATTEND7[it['Q171']]}.")
    n = p["demographics"]["organisation_memberships"]
    if n:
        lines.append(f"I belong to {n} voluntary organisation{'s' if n != 1 else ''} (religious, sports, community or similar).")
    else:
        lines.append("I do not belong to any voluntary organisations.")
    if it.get("Q158") is not None:
        lines.append(f"How far I agree that science and technology make our lives healthier, easier and more comfortable: {_scale(it['Q158'])}.")
    if it.get("Q144") == 1:
        lines.append("In the past year I was the victim of a crime.")
    elif it.get("Q145") == 1:
        lines.append("In the past year someone in my family was the victim of a crime.")
    return lines


SECTIONS = (
    ("Who I am", _identity),
    ("How I keep up with things", _media),
    ("Whom I trust", _trust),
    ("Money and work", _money),
    ("My life and beliefs", _life),
)


def render_profile(persona: dict) -> str:
    blocks = []
    for title, fn in SECTIONS:
        lines = fn(persona)
        if lines:
            blocks.append(f"{title}:\n" + " ".join(lines))
    return "\n\n".join(blocks)
