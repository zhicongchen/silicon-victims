"""The theory crosswalk: which WVS items stand in for which construct, and why.

The manuscript ("Mediatized Deception") is explicit that culture should be
read as a terrain of everyday media *practices* rather than "a fixed inventory
of values that makes some groups susceptible". The World Values Survey is
exactly such a values inventory, so this module does two things to stay on
the right side of that line:

1. Every construct is tied to a mechanism or a script family from the
   framework, so analysis asks whether a *script* finds purchase in a
   person's practices (script x practice congruence), not whether a group is
   gullible.
2. Items that are closest to practice - how often someone gets information
   from which medium, whom they routinely trust, which institutions they rely
   on, who is around them - are preferred over abstract value statements.

Scores are rescaled to 0-1, where 1 always means *more of the named
construct*. `Item(code, low, high)` says which raw answer counts as the least
(0) and which as the most (1) of the construct; answers between are linear.
A construct is the mean of whichever of its items the respondent answered.
"""

from __future__ import annotations

from dataclasses import dataclass

# Script families, as named in the manuscript's Mechanism 4.
SCRIPT_FAMILIES = ("fortune", "windfall", "intimacy", "authority")

# Mechanisms that are not script families but that persona traits bear on.
MECHANISMS = (
    "truth_default",  # TDT: people presume honesty until a trigger
    "targeting",  # Mechanism 1: who is reachable, through which media
    "distribution",  # Mechanism 2: persuasion and payment on one device
    "guardianship",  # Routine activity theory: a capable guardian nearby
    "medium_cues",  # Central proposition: forged cues move into the medium
)


@dataclass(frozen=True)
class Item:
    code: str
    low: float  # raw answer that means the least of the construct
    high: float  # raw answer that means the most of the construct

    def score(self, value: float | None) -> float | None:
        if value is None or value != value:  # NaN
            return None
        lo, hi = min(self.low, self.high), max(self.low, self.high)
        if not lo <= value <= hi:
            return None
        return (value - self.low) / (self.high - self.low)


@dataclass(frozen=True)
class Construct:
    name: str
    label: str
    items: tuple[Item, ...]
    bears_on: tuple[str, ...]  # script families and/or mechanisms
    rationale: str
    exploratory: bool = False  # weaker theoretical warrant; report separately
    # How the items combine. "scale": reflective items expected to cohere
    # (report alpha). "index": formative parts not expected to correlate.
    # "components": items that do not cohere, so analyses use them one by one.
    structure: str = "scale"

    @property
    def codes(self) -> list[str]:
        return [item.code for item in self.items]

    @property
    def kind(self) -> str:
        return "single" if len(self.items) == 1 else self.structure


def _likert4(code: str) -> Item:
    """1 = most (e.g. 'trust completely', 'a great deal'), 4 = least."""
    return Item(code, low=4, high=1)


def _freq5(code: str) -> Item:
    """Information-source frequency: 1 = daily (most), 5 = never (least)."""
    return Item(code, low=5, high=1)


CONSTRUCTS: tuple[Construct, ...] = (
    # -- Truth-default and interpersonal trust ---------------------------
    Construct(
        "generalised_trust",
        "Generalised trust",
        (Item("Q57", low=2, high=1),),
        ("truth_default",),
        "TDT: a higher baseline presumption of honesty means more must go wrong "
        "before a message triggers evaluation.",
    ),
    Construct(
        "stranger_trust",
        "Trust in people met for the first time / of another nationality",
        (_likert4("Q61"), _likert4("Q63")),
        ("truth_default", "windfall", "intimacy"),
        "First contact in most cases is from a stranger; cross-border operations "
        "make the sender's nationality part of the approach.",
    ),
    Construct(
        "personal_network_trust",
        "Trust in neighbours and people known personally",
        (_likert4("Q59"), _likert4("Q60")),
        ("intimacy",),
        "Friend-impersonation borrows the trust already invested in the network.",
    ),
    # -- Authority script ------------------------------------------------
    Construct(
        "institutional_confidence",
        "Confidence in police, courts, government and civil service",
        (_likert4("Q69"), _likert4("Q70"), _likert4("Q71"), _likert4("Q74")),
        ("authority", "medium_cues"),
        "Authority scripts gain force where citizens habitually act on official "
        "communication; confidence in the institution is what the forged cue borrows.",
    ),
    Construct(
        "bank_confidence",
        "Confidence in banks",
        (_likert4("Q78"),),
        ("authority", "medium_cues"),
        "Bank phishing and OTP capture perform the bank's own authentication routine.",
    ),
    Construct(
        "media_confidence",
        "Confidence in the press and television",
        (_likert4("Q66"), _likert4("Q67")),
        ("authority", "windfall"),
        "Fake endorsements and deepfaked officials borrow media credibility.",
        exploratory=True,
    ),
    Construct(
        "authority_deference",
        "Deference to authority",
        (Item("Q45", low=3, high=1), Item("Q17", low=2, high=1)),
        ("authority",),
        "Welcoming 'greater respect for authority' and valuing obedience as a "
        "child quality index how readily an instruction from above is followed. "
        "The two items do not cohere (alpha .15 HK, .09 SG), so the composite is "
        "kept for description only and analyses use the two components below.",
        exploratory=True,
        structure="components",
    ),
    Construct(
        "respect_for_authority",
        "Greater respect for authority would be good",
        (Item("Q45", low=3, high=1),),
        ("authority",),
        "Component of authority deference: endorses more respect for authority.",
        exploratory=True,
    ),
    Construct(
        "obedience_value",
        "Obedience named as an important child quality",
        (Item("Q17", low=2, high=1),),
        ("authority",),
        "Component of authority deference: values obedience in children.",
        exploratory=True,
    ),
    # -- Windfall script -------------------------------------------------
    Construct(
        "financial_strain",
        "Financial strain",
        (Item("Q50", low=10, high=1), Item("Q286", low=1, high=4), Item("Q142", low=4, high=1)),
        ("windfall",),
        "Windfall scripts draw on aspirations for financial security in a "
        "high-cost city: job, loan and investment offers speak to strain.",
        structure="index",
    ),
    Construct(
        "luck_orientation",
        "Success is luck and connections (vs hard work)",
        (Item("Q110", low=1, high=10),),
        ("windfall", "fortune"),
        "Belief that outcomes come from luck or connections makes a prize, tip, or "
        "insider opportunity a plausible premise.",
    ),
    Construct(
        "rule_flexibility",
        "Tolerance of rule-bending",
        (Item("Q177", low=1, high=10), Item("Q180", low=1, high=10), Item("Q181", low=1, high=10)),
        ("windfall",),
        "Some scripts invite small complicity (a fee to bypass a queue, an "
        "unofficial loan). Button et al. find greed plays a smaller role than "
        "assumed, so this is tested rather than presumed.",
        exploratory=True,
    ),
    # -- Intimacy script -------------------------------------------------
    Construct(
        "low_wellbeing",
        "Low happiness and life satisfaction",
        (Item("Q46", low=1, high=4), Item("Q49", low=10, high=1)),
        ("intimacy",),
        "Intimacy scripts supply attention and routine; their purchase plausibly "
        "depends on what is missing.",
    ),
    Construct(
        "relational_obligation",
        "Relational obligation (family, friends, filial goals)",
        (Item("Q1", low=4, high=1), Item("Q2", low=4, high=1), Item("Q27", low=4, high=1)),
        ("intimacy",),
        "A practice proxy for the obligation norms (renqing) that make it hard to "
        "refuse someone who has invested in a relationship. The manuscript is "
        "explicit that these give scripts texture, not a predisposition.",
        exploratory=True,
        structure="index",
    ),
    # -- Fortune script --------------------------------------------------
    Construct(
        "religiosity",
        "Religious practice and salience",
        (Item("Q164", low=1, high=10), Item("Q171", low=7, high=1), Item("Q172", low=8, high=1), Item("Q6", low=4, high=1)),
        ("fortune",),
        "Fortune scripts (blessings, curses) draw on religious and folk-religious "
        "practice. No current bot case enacts this family; kept for coverage.",
    ),
    # -- Media repertoire (targeting and distribution) -------------------
    Construct(
        "digital_intensity",
        "Digital information habits (mobile, email, internet, social media)",
        (_freq5("Q204"), _freq5("Q205"), _freq5("Q206"), _freq5("Q207")),
        ("targeting", "distribution"),
        "Mechanism 1: platform data systems broker the encounter, so reach scales "
        "with presence. Mechanism 2: persuasion and payment share the device.",
    ),
    Construct(
        "legacy_media",
        "Legacy media habits (newspaper, TV, radio)",
        (_freq5("Q201"), _freq5("Q202"), _freq5("Q203")),
        ("targeting",),
        "Where authority is learned from broadcast and print, a phone call or SMS "
        "performing it may meet fewer practised checks.",
    ),
    Construct(
        "tech_optimism",
        "Optimism about science and technology",
        (Item("Q158", low=1, high=10), Item("Q159", low=1, high=10), Item("Q163", low=1, high=10)),
        ("medium_cues",),
        "MAIN model: interfaces trigger credibility heuristics; optimism about "
        "technology may extend to dashboards, apps and verified-looking channels.",
        exploratory=True,
    ),
    # -- Guardianship and agency -----------------------------------------
    Construct(
        "guardianship",
        "Capable guardians within reach",
        (),  # computed in build.py from household, partner, contact and membership
        ("guardianship",),
        "Routine activity theory: a capable guardian who can interrupt the arc. "
        "Distribution removes the moments in which one could.",
        structure="index",
    ),
    Construct(
        "perceived_control",
        "Perceived control over one's life",
        (Item("Q48", low=1, high=10),),
        ("truth_default",),
        "Agency to act on a doubt once it is triggered.",
        exploratory=True,
    ),
    Construct(
        "poor_health",
        "Poor self-rated health",
        (Item("Q47", low=1, high=5),),
        ("windfall",),
        "Health-product and medical-cost premises are common in scams aimed at "
        "older people.",
        exploratory=True,
    ),
)

CONSTRUCT_INDEX: dict[str, Construct] = {c.name: c for c in CONSTRUCTS}

# Voluntary-organisation membership items (0 don't belong, 1 inactive, 2 active).
MEMBERSHIP_ITEMS = tuple(f"Q{n}" for n in range(94, 106))


@dataclass(frozen=True)
class MediaPeriod:
    name: str
    start: int | None
    end: int | None
    media: str


# The manuscript's Table 1 periodisation (Singapore). Applied to Hong Kong as an
# approximation; the two followed similar device curves but not identical ones.
MEDIA_PERIODS: tuple[MediaPeriod, ...] = (
    MediaPeriod("pre-2000", None, 1999, "landline telephones, pagers, print classifieds and post"),
    MediaPeriod("2000-2007", 2000, 2007, "early internet, email, SMS and online forums"),
    MediaPeriod("2008-2014", 2008, 2014, "smartphones, early social media and e-commerce"),
    MediaPeriod("2015-2019", 2015, 2019, "messaging platforms, mobile payments and gig platforms"),
    MediaPeriod("2020-2023", 2020, 2023, "pandemic-era digitalisation, cryptocurrency and app ecosystems"),
    MediaPeriod("2024-present", 2024, None, "generative AI and deepfake video"),
)

COMING_OF_AGE = 18  # the year a person turns 18 marks their formative media era


def media_period(year: int) -> MediaPeriod:
    for period in MEDIA_PERIODS:
        if (period.start is None or year >= period.start) and (period.end is None or year <= period.end):
            return period
    return MEDIA_PERIODS[-1]


# The ten bot cases, read against the manuscript's four script families. This is
# an interpretation, kept here so it can be argued with: e-commerce fraud is
# not named by the manuscript and is placed under windfall as a bargain premise.
CASE_SCRIPT_FAMILY: dict[str, str] = {
    "gov_impersonation": "authority",
    "phishing_bank_otp": "authority",
    "benefit_officer": "authority",
    "investment_platform": "windfall",
    "job_task_commission": "windfall",
    "loan_offer": "windfall",
    "lottery_prize": "windfall",
    "ecommerce_marketplace": "windfall",
    "friend_impersonation": "intimacy",
    "romance_intimacy": "intimacy",
}


def constructs_for_family(family: str) -> list[str]:
    """Constructs the framework says should matter for a script family."""
    return [c.name for c in CONSTRUCTS if family in c.bears_on]



# --- Held-out items -----------------------------------------------------------
# Answered by every respondent but never rendered into a persona's profile, so a
# persona can be asked them and its answers checked against the respondent's
# (persona fidelity, paper Section 7). Each is tied to the construct it should
# be predictable from, so fidelity can be read construct by construct.


@dataclass(frozen=True)
class HeldOutItem:
    code: str
    question: str  # may contain {legislature}
    options: tuple[tuple[int, str], ...]
    construct: str
    ordinal: bool = True

    def text(self, place: str) -> str:
        legislature = "the Legislative Council" if place == "Hong Kong" else "Parliament"
        return self.question.format(legislature=legislature)

    @property
    def codes(self) -> list[int]:
        return [code for code, _ in self.options]


_TRUST4 = ((1, "Trust completely"), (2, "Trust somewhat"), (3, "Do not trust very much"), (4, "Do not trust at all"))
_CONF4 = ((1, "A great deal"), (2, "Quite a lot"), (3, "Not very much"), (4, "None at all"))
_OFTEN4 = ((1, "Often"), (2, "Sometimes"), (3, "Rarely"), (4, "Never"))

HELD_OUT: tuple[HeldOutItem, ...] = (
    HeldOutItem("Q62", "How much do you trust people of another religion?", _TRUST4, "stranger_trust"),
    HeldOutItem("Q65", "How much confidence do you have in the armed forces?", _CONF4, "institutional_confidence"),
    HeldOutItem("Q73", "How much confidence do you have in {legislature}?", _CONF4, "institutional_confidence"),
    HeldOutItem("Q76", "How much confidence do you have in elections?", _CONF4, "institutional_confidence"),
    HeldOutItem("Q81", "How much confidence do you have in charitable or humanitarian organisations?", _CONF4, "institutional_confidence"),
    HeldOutItem("Q52", "In the last 12 months, how often have you or your family felt unsafe from crime in your home?", _OFTEN4, "guardianship"),
    HeldOutItem("Q54", "In the last 12 months, how often have you or your family gone without a cash income?", _OFTEN4, "financial_strain"),
    HeldOutItem(
        "Q56",
        "Compared with your parents when they were about your age, would you say you are better off, worse off, or about the same?",
        ((1, "Better off"), (2, "Worse off"), (3, "About the same")),
        "financial_strain",
        ordinal=False,
    ),
    HeldOutItem(
        "Q131",
        "How secure do you feel these days in your neighbourhood?",
        ((1, "Very secure"), (2, "Quite secure"), (3, "Not very secure"), (4, "Not at all secure")),
        "guardianship",
    ),
    HeldOutItem(
        "Q143",
        "How much do you worry about not being able to give your children a good education?",
        ((1, "Very much"), (2, "A great deal"), (3, "Not much"), (4, "Not at all")),
        "financial_strain",
    ),
    HeldOutItem("Q165", "Do you believe in God?", ((1, "Yes"), (2, "No")), "religiosity", ordinal=False),
    HeldOutItem(
        "Q173",
        "Independently of whether you attend religious services or not, would you say you are a religious person, not a religious person, or an atheist?",
        ((1, "A religious person"), (2, "Not a religious person"), (3, "An atheist")),
        "religiosity",
        ordinal=False,
    ),
)

HELD_OUT_CODES = frozenset(item.code for item in HELD_OUT)
