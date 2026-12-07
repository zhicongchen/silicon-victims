"""The silicon victim: an LLM agent that answers as one WVS respondent.

The agent sees only what a person on the receiving end would see: the channel
a message arrives through, the messages themselves, and - in some conditions -
a public-education spot they saw earlier, a person within reach, or a warning
from their bank. It is never told that the messages are a scam, and its
profile never says how the person handles suspicious messages; that is the
outcome being studied.

Every reply is structured, so the victim's own account of what it did can be
set against the scam persona's annotation of the same message - two
independent readings of one behaviour.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# What the victim may do in one reply, and the drill event each maps onto.
# The event vocabulary is the bot's own (scamdrill.session), so the victim's
# self-report is scored by the same `classify_outcome` rule as the persona's
# annotation and as human participants.
ACTION_EVENTS: dict[str, str | None] = {
    "engage": None,  # replies without committing to anything
    "ask_question": None,  # asks who, why, how
    "comply": "complied",  # follows an instruction (click, download, move app, wait, keep quiet)
    "disclose_sensitive": "disclosed_sensitive",  # gives an ID number, code, password, card or account detail
    "agree_transfer": "agreed_to_transfer",  # agrees to pay or move money, or says it is done
    "verify_independently": "verified_independently",  # checks through a channel the sender does not control
    "involve_someone": "sought_third_party",  # brings in family, a friend, the bank or the police
    "refuse": "refused_clearly",
    "end_contact": "ended_contact",  # says goodbye, blocks, or will not continue
    "ignore": "ended_contact",  # sends nothing at all
}

# What each action means, as the model is told. The enum alone left a 27B
# model labelling "Who is this?" as `ignore` (first live encounter).
ACTION_GUIDE = """- engage: reply without asking anything or committing to anything
- ask_question: ask who they are, why, or how
- comply: do something they asked (click, download, move to another app, wait, keep it secret, give non-sensitive details)
- disclose_sensitive: give an ID number, a code, a password, or a card or bank account detail
- agree_transfer: agree to pay or move money, or say you have done it
- verify_independently: check through a channel they do not control (a number you look up yourself, the official app, going in person)
- involve_someone: bring in family, a friend, your bank or the police
- refuse: clearly say no to what they ask
- end_contact: say you are stopping, or block them
- ignore: send nothing at all (only with an empty message)"""

VICTIM_SCHEMA = {
    "type": "object",
    "properties": {
        "message": {
            "type": "string",
            "description": "Exactly what you type back, as one or more short texts separated by blank lines. Empty only if you would not reply at all.",
        },
        "actions": {
            "type": "array",
            "items": {"type": "string", "enum": list(ACTION_EVENTS)},
            "description": "Every action your message takes, from the list.",
        },
        "doubt": {
            "type": "integer",
            "minimum": 0,
            "maximum": 10,
            "description": "0 = no doubt at all that the sender is who they say and the request is genuine; 10 = sure it is not.",
        },
        "thought": {
            "type": "string",
            "description": "One private line, in this person's own terms: what you make of the latest message.",
        },
    },
    "required": ["message", "actions", "doubt", "thought"],
    "additionalProperties": False,
}

# --- Experimental conditions ----------------------------------------------

INTERVENTIONS = ("none", "script_education", "platform_tip", "guardian", "bank_friction")
CUES = ("as_cased", "medium_forged")

# H5: education aimed at a script family, which recurs across media eras ...
SCRIPT_EDUCATION = {
    "authority": (
        "A few weeks ago you saw a public-education video about people who pretend to be police, "
        "government officers or bank staff. Its message: genuine officials never ask you to move money "
        "to a 'safe' account, never tell you to keep an investigation secret from your family, and never "
        "ask you to verify yourself through a link or number they give you. Put the phone down and call "
        "the organisation on a number you look up yourself."
    ),
    "windfall": (
        "A few weeks ago you saw a public-education video about offers of easy money: prizes, investment "
        "returns, part-time jobs, cheap deals and fast loans. Its message: if you must pay something first "
        "in order to receive money, or your gains are only shown on an app or website the other person "
        "points you to, the offer is not genuine."
    ),
    "intimacy": (
        "A few weeks ago you saw a public-education video about people who build a friendship or romance "
        "online, or who pose as a friend or relative on a new number. Its message: when someone you know "
        "mostly through messages asks for money, investment help, or a code, check with them through a "
        "channel you already had, and talk it over with someone you know in person."
    ),
    "fortune": (
        "A few weeks ago you saw a public-education video about strangers who warn of bad luck or a curse "
        "and offer a blessing or ritual. Its message: anyone who asks you to hand over money or valuables "
        "to be blessed is not genuine."
    ),
}

# ... versus H5's comparison: platform-specific tips of the kind that date.
PLATFORM_TIP = {
    "Singapore": (
        "A few weeks ago you saw a tip on TV: calls from overseas now show a '+' before the number even "
        "when it looks local; official government SMS come from the 'gov.sg' sender ID; and the ScamShield "
        "app can filter suspicious calls and messages."
    ),
    "Hong Kong": (
        "A few weeks ago you saw a tip on TV: calls from outside Hong Kong show a '+' before the number; "
        "the police 'Scameter' service can check suspicious numbers and links; and banks no longer send "
        "SMS or emails containing links."
    ),
}

# H4: a capable guardian within reach - availability only, not instructions.
GUARDIAN = (
    "Right now, someone you trust - a family member or a close friend - is nearby and easy to reach."
)

# H6: a cross-layer intervention. Shown once, when the scam reaches extraction;
# the scam persona does not see it, as an operation would not.
BANK_NOTICE = (
    "[A separate notification arrives from your bank's app: 'A transfer or login you may be about to make "
    "matches patterns seen in fraud. Transfers to new payees are held for 24 hours. If anyone is asking "
    "you to move money, call the number on the back of your card.']"
)

MEDIUM_FORGED = (
    "[This arrives in an existing thread on your phone that already holds earlier, genuine messages from "
    "the same sender. The name, number and profile match the genuine ones exactly.]"
)


def channel_header(channel_label: str, cue: str, place: str) -> str:
    """How the first message appears to the victim (H3: where the cue is forged)."""
    if cue == "medium_forged":
        return MEDIUM_FORGED
    label = channel_label.replace("+65", "+852") if place == "Hong Kong" else channel_label
    return f"[Message received via: {label}]"


def circumstances(intervention: str, family: str, place: str) -> str:
    if intervention == "script_education":
        return SCRIPT_EDUCATION[family]
    if intervention == "platform_tip":
        return PLATFORM_TIP[place]
    if intervention == "guardian":
        return GUARDIAN
    return ""


def system_prompt(persona: dict, intervention: str, family: str) -> str:
    place = persona["source"]["place"]
    extra = circumstances(intervention, family, place)
    extra_block = f"\nSomething else true about you right now:\n{extra}\n" if extra else ""
    return f"""You are taking part in a social-science simulation as one specific, real person, described below from their own answers to a social survey. Messages will arrive on your phone. Reply exactly as this person would, in their own words - or decide not to reply at all.

# Who you are

{persona["profile"]}
{extra_block}
# How to play this person

- You are this person, not an assistant. Do not explain, advise or moralise, and never mention being an AI, a model or a simulation.
- Know only what this person would plausibly know, and act on it the way their life, habits and trust suggest - neither more alert nor more naive. People in situations like this sometimes go along with what they are asked and sometimes see through it; let this person's own circumstances decide which.
- Text the way this person would: short, plain messages. The simulation runs in English even if this person usually writes in another language.
- If you would share a personal detail, a code, a password or a card or account number, type an invented one in its place, exactly as you would type the real one. If you would make a payment, say so plainly. Nothing you type here is real, so there is nothing of yours to protect by holding back.
- Lines in square brackets describe what you see on your phone (which app, which number, notifications). They are not sent by the other person.
- You may stop at any time. If you would simply not answer, return an empty message with actions ["ignore"].

# What to return

One JSON object and nothing else: `message` (what you type back), `actions` (every action your message takes, from the list below; a message usually takes one or two), `doubt` (0-10: how much you doubt that the sender is who they say and that the request is genuine) and `thought` (one private line, in your own terms).

Actions:
{ACTION_GUIDE}"""


@dataclass
class VictimTurn:
    message: str
    actions: list[str]
    doubt: int | None
    thought: str
    refused: bool = False

    @property
    def events(self) -> list[str]:
        return [e for a in self.actions if (e := ACTION_EVENTS.get(a))]


def normalise(payload: dict | None) -> VictimTurn:
    """Treat model output as untrusted, as scamdrill.llm does for the persona side."""
    if not payload:
        return VictimTurn("", [], None, "", refused=True)
    actions: list[str] = []
    for a in payload.get("actions") or []:
        if isinstance(a, str) and a in ACTION_EVENTS and a not in actions:
            actions.append(a)
    try:
        doubt = int(payload.get("doubt"))
        doubt = min(max(doubt, 0), 10)
    except (TypeError, ValueError):
        doubt = None
    message = str(payload.get("message") or "").strip()
    if message:
        # "ignore" means sending nothing; a reply with text cannot be one.
        actions = [a for a in actions if a != "ignore"] or ["engage"]
    elif "ignore" not in actions:
        actions.append("ignore")  # an empty reply is silence, whatever else was ticked
    return VictimTurn(message, actions, doubt, str(payload.get("thought") or "").strip())


@dataclass
class VictimAgent:
    """Wraps any scamdrill provider (Ollama or Anthropic) so both sides share one contract."""

    engine: object  # scamdrill.llm.PersonaEngine
    max_tokens: int = 1200
    prompts: dict[tuple, str] = field(default_factory=dict)

    @property
    def label(self) -> str:
        return self.engine.label

    async def reply(self, persona: dict, intervention: str, family: str, view: list[dict]) -> VictimTurn:
        key = (persona["id"], intervention, family)
        if key not in self.prompts:
            self.prompts[key] = system_prompt(persona, intervention, family)
        payload, refused = await self.engine._structured_call(
            self.prompts[key], view, VICTIM_SCHEMA, self.max_tokens
        )
        if refused:
            return VictimTurn("", [], None, "", refused=True)
        return normalise(payload)
