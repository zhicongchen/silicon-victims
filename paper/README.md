# WebSci '27 full-paper draft

*Silicon Victims: Testing Online Scam Scripts on LLM Personas of Singapore and Hong Kong*

| | |
|---|---|
| Venue | 19th ACM Web Science Conference, 25–28 May 2027, NUS, Singapore |
| Deadline | **15 Dec 2026** (EasyChair). The author list is frozen at submission |
| Format | ACM `sigconf`, two-column; **6–10 pages including references and appendices**; double-blind |
| Status | Compiles to **10 pages** (the limit; about a third of p.10 free), no TODO markers left; the only warnings (one underfull box in Table 1, `balance`) predate the 4 Dec 2026 restructure. Hypotheses stated in §2.5, confirmatory design and results in §3.4 and §4.3 |

A separate submission from the companion paper in
`../telegram-bot/paper/websci27/` (*Rehearsing the Figuration*). See
"Relation to the companion submission" below.

## Structure

Since 4 Dec 2026 the paper follows the narrative of `../index.html`: Method is
build a victim → run an encounter → score it → three runs, one per research
question (Table 2); Results has one subsection per RQ (§4.1 fidelity, §4.2 pilot,
§4.3 confirmatory), RQ1 and RQ2 each ending with what they meant for the next
run; the Discussion leads with "where a scam appears matters more than who
receives it". The version before the restructure is `main.backup-2026-12-04.tex`.

## Build

```bash
latexmk -pdf main.tex
```

Or upload this folder to Overleaf. `main.tex` is set to `\draftfalse` for
submission; switch to `\drafttrue` to show red TODO markers while editing, and
never submit with a marker left in.

Every number in the text and tables comes from `figures/numbers.json`, which
the figure script writes from the project's own outputs:

```bash
python paper/figures/make_figures.py
```

Run it from the `wvs-persona` root. It reads:

- `wvs_persona/personas.jsonl`;
- `runs/fidelity_*/answers.jsonl`;
- `runs/pilot/encounters.jsonl`;
- `runs/confirmatory/encounters.jsonl` and the model results in
  `runs/confirmatory/analysis/`. Run the analysis first: `analysis/prepare.py`,
  then `analysis/confirmatory.R` and `analysis/sensitivity.R`.

It draws `fig_fidelity.png` (Figure 2), `fig_pilot.png` (Figure 3) and
`fig_confirmatory.png` (Figure 4). Figure 1 is TikZ, inside `main.tex`.

Table 5 and Figure 4 colour the two cue conditions the same way: grey for
*cased*, blue for *forged*. The colours are defined twice, as `cased`/`forged`
in the preamble of `main.tex` and as `GREY_CASED`/`BLUE` in `make_figures.py`;
change both together.

| Paper section | Source |
|---|---|
| §2.5 research questions and hypotheses H1a–H6 | `prereg/analysis_plan.md` (frozen 11 Nov 2026). Keep the wording in step with the plan |
| §3.1 Table 1 (constructs, α) | `python -m wvs_persona.describe` → `wvs_persona/describe/reliability.csv` |
| §3.1 validation (151 shares) | `python -m wvs_persona.validate` → `wvs_persona/validate/harmonisation.csv` |
| §3.1 persona pool | `wvs_persona/describe/*.csv` |
| §3.2 Figure 1 (one encounter) | TikZ in `main.tex` |
| §3.4 Table 2 (three runs, one per RQ) | the run designs in §3.4 |
| §4.1 RQ1, Table 3, Figure 2 | `numbers.json` → `fidelity` |
| §4.2 RQ2, Table 4, Figure 3, quotes | `numbers.json` → `pilot`; quotes from `runs/pilot/encounters.jsonl` (`python -m wvs_persona.pilot runs/pilot/encounters.jsonl --show N`) |
| §4.3 RQ3, Table 5, Figure 4, Table 6 (verdicts on §2.5) | `numbers.json` → `confirmatory` (descriptives, `models`, `sensitivity`); full write-up in `../analysis/results.md` |

## Placeholders and decisions before submission

The paper has no TODO markers left (25 Nov 2026). Decisions taken:

1. **Authors.** Sole author for now (Zhicong Chen). The list is frozen at
   submission, so add co-authors before 15 Dec if needed.
2. **Code.** The open-tooling contribution was dropped; the paper promises no
   code release.
3. **Generative-AI disclosure.** Written to match the companion's: it names the
   assistant, says what it did, and lists the models studied.
4. **Analysis plan.** Not registered with a third party. §3.4 says so, gives the
   freeze date (11 Nov 2026) and the start of the SHA-256 hash, and the paper says
   "pre-specified", not "preregistered". If the plan is registered later, keep
   that wording and add the link with its registration date.
5. **Hong Kong localisation** was untested in the pilot, where no Hong Kong
   encounter got far enough for numbers or payment rails to appear. In the
   confirmatory run 227 Hong Kong encounters reached extraction and 41
   complied. Among those 227, FPS appears in 73 transcripts, +852 numbers in
   61 and PayNow in none, so the localisation held where the arc reached
   money.
6. **References.** Entries added for this paper were checked against publisher
   or index records on 6 and 11 November 2026. Herley (2012) was confirmed on
   27 November 2026 as a WEIS 2012 paper (Berlin), from Microsoft Research's
   publication page.
7. **Anonymity.** Checked against the WebSci '27 call on 27 November 2026: no
   author name, affiliation or acknowledgment in the PDF text or metadata. The
   companion is cited by its title as anonymous and under review, and the text
   calls it "the drill", not "our" or "the companion" system.

## Relation to the companion submission

Both papers come from the same project and go to the same venue, so they must
make distinct contributions, and each must cite the other anonymously.

- **This paper:** the victim side. It covers survey-anchored personas, their
  validation and fidelity, and LLM-against-LLM encounters.
- **The companion:** the scam personas, the drill system, and the randomised
  study with human participants.

This paper describes the companion's scam personas in one paragraph (§3.2) and
cites it as `anon2027companion`. It also cites the mediatized-deception
manuscript as `anon2026mediatized`. Before submission:

- text overlap with the companion's `main.tex` was checked on 23 Nov 2026. The
  passages it shared (opening sentence, Singapore statistic, ROLESafe/ScamPilot,
  the description of the companion's personas) were rewritten, leaving only
  headings and boilerplate in common (2.1% of words, runs of five or more). Rerun
  after either paper changes, and run the venue's similarity check on both PDFs;
- replace the anonymous entries with full citations at camera-ready.
