# Silicon victims: WVS personas for the scam drill

Survey-anchored victim personas for Phase 3 of *From Awareness to Inoculation*.
Each persona is one real World Values Survey Wave 7 respondent from Hong Kong
(2018, n = 2,075) or Singapore (2020, n = 2,012). They are built to meet the
scam personas in `../telegram-bot` as simulated participants.

Status: **confirmatory run complete**.

- **Fidelity:** a fidelity check has been run on 80 personas
  (`runs/fidelity_comparison.md`).
- **Pilot:** 24 encounters (`runs/pilot/`).
- **Confirmatory run:** 4,000 encounters, analysed against the frozen plan in
  `paper/prereg/`. Results are in `analysis/results.md`.

## Pieces

| Module | What it does |
|---|---|
| `wvs_persona/constructs.py` | The theory crosswalk: WVS items → constructs (scale, index or components) → script families and mechanisms; case → script family map; the 12 held-out items |
| `wvs_persona/build.py` | Loads the Stata releases, scores constructs, maps each respondent onto the bot's own demographic bands, derives media era, draws weighted panels; `rebuild()` re-derives a persona from changed answers |
| `wvs_persona/narrative.py` | Renders each persona's first-person profile by template, traceable item by item, and silent on how the person handles suspicious messages |
| `wvs_persona/perturb.py` | Counterfactual twins: one construct, stated age, or media era changed, everything else word for word the same |
| `wvs_persona/fidelity.py` | Asks personas the held-out items and scores them against their respondents, a city baseline and a demographic baseline |
| `wvs_persona/validate.py` | Checks harmonisation against the WVS results volumes, raw-data contradictions and profile hygiene (no model) |
| `wvs_persona/describe.py` | Weighted descriptives and reliability used in the paper draft |
| `wvs_persona/victim.py` | The victim agent: prompt, structured reply schema, the manipulations (cue location, countermeasures) |
| `wvs_persona/simulate.py` | Runs personas (and their perturbed twins, paired) × cases through the bot's own drill engine and writes one JSON line per encounter |

## Run

The commands below use the anaconda environment the bot already uses.

```bash
python -m wvs_persona.build --panel 400 --stratify age_band
```

```bash
python -m wvs_persona.validate
```

```bash
python -m wvs_persona.describe
```

Both model-facing steps have a `--dry-run` that prints the plan and a prompt
without calling a model:

```bash
python -m wvs_persona.fidelity --limit 1 --dry-run
```

```bash
python -m wvs_persona.simulate --panel wvs_persona/panel_400_age_band.jsonl --perturb institutional_confidence:low --perturb media_era:own --perturb age:+20 --dry-run
```

A real run sets the scam side as for the bot (`SCAMDRILL_PROVIDER`,
`SCAMDRILL_OLLAMA_MODEL`, ...; `SCAMDRILL_PATH` points at the scam-drill
checkout) and uses a different model for the victim side.

## Models, and why

Every model runs locally through Ollama at temperature 0.9. Each run fixed a
choice in the next:

| Run | Victim | Scam side | Why |
|---|---|---|---|
| Fidelity (RQ1) | qwen3.5:9b, gemma4, glm-4.7-flash, qwen3.8 | - | Screens every local candidate on 12 held-out items. qwen3.8 (27B) was the most accurate and calibrated (beat the demographic guess on 7/12 items); qwen3.5:9b and glm-4.7-flash (30B MoE) caricatured respondents (about three times too many extreme answers); gemma4 (8B) was calibrated but less accurate. Size does not predict fidelity. Results in `runs/fidelity_*`, summary in `runs/fidelity_comparison.md` |
| Pilot (RQ2) | qwen3.8 | gemma4 | The drill uses gemma4 for local rehearsal, and it is a different family from the victim. `runs/pilot` |
| Confirmatory (RQ3) | qwen3.8 | glm-4.7-flash | Replaced gemma4 after the pilot: gemma4's openers were sometimes implausible (an invented agency, an unfilled template placeholder) and it once sent its end-of-arc flag as a message; glm-4.7-flash gave more concrete pressure on the ten openers and is a third model family. Fixed in `paper/prereg/analysis_plan.md`. `runs/confirmatory` |
| Pilot rerun | qwen3.8 | glm-4.7-flash | The pilot again, changing only the scam model, so RQ2's lessons are checked with the confirmatory scam model. It reproduced them. `runs/pilot_glm` |

gemma4 and glm-4.7-flash were added to the fidelity check, and the pilot was
rerun, after the confirmatory run (12 December 2026). Both used the scam-drill
code in `../scamdrill-dev`. The fidelity commands (`MODEL` and `NAME` per model):

```bash
python -m wvs_persona.fidelity --panel runs/fidelity_qwen3.8_neutral/panel_80.jsonl --provider ollama --model MODEL --prompt neutral --out runs/fidelity_NAME_neutral
```

The pilot rerun:

```bash
python -m wvs_persona.simulate --panel runs/pilot/panel_8.jsonl --cases gov_impersonation,job_task_commission,romance_intimacy --cues as_cased --interventions none --max-turns 12 --scammer-model glm-4.7-flash:latest --victim-provider ollama --victim-model qwen3.8:latest --out runs/pilot_glm
```

The confirmatory run's command is in `runs/confirmatory/run_confirmatory.cmd`.

## Confirmatory analysis

Run from the repo root after the confirmatory run. It needs R with `ordinal`,
`lme4`, `emmeans` and `jsonlite`.

```bash
python analysis/prepare.py
```

```bash
Rscript analysis/confirmatory.R
```

```bash
Rscript analysis/sensitivity.R
```

The sensitivity analysis is not pre-specified; `analysis/results.md`
explains why it exists.

## Paper: WebSci '27 full-paper draft

*Silicon Victims: Testing Online Scam Scripts on LLM Personas of Singapore and Hong Kong*,
in `paper/`.

| | |
|---|---|
| Venue | 19th ACM Web Science Conference, 25–28 May 2027, NUS, Singapore |
| Deadline | **15 Dec 2026** (EasyChair). The author list is frozen at submission |
| Format | ACM `sigconf`, two-column; **6–10 pages including references and appendices**; double-blind |
| Status | Compiles to **10 pages** (the limit; about a third of p.10 free), no TODO markers left; the only warnings (one underfull box in Table 1, `balance`) predate the 4 Dec 2026 restructure. Hypotheses stated in §2.5, confirmatory design and results in §3.4 and §4.3 |

A separate submission from the companion paper in
`../telegram-bot/paper/websci27/` (*Rehearsing the Figuration*). See
"Relation to the companion submission" below.

### Structure

Since 4 Dec 2026 the paper follows the narrative of `index.html`: Method is
build a victim → run an encounter → score it → three runs, one per research
question (Table 2); Results has one subsection per RQ (§4.1 fidelity, §4.2 pilot,
§4.3 confirmatory), RQ1 and RQ2 each ending with what they meant for the next
run; the Discussion leads with "where a scam appears matters more than who
receives it". The version before the restructure is
`paper/main.backup-2026-12-04.tex`.

### Build

From `paper/`:

```bash
latexmk -pdf main.tex
```

Or upload `paper/` to Overleaf. `main.tex` is set to `\draftfalse` for
submission; switch to `\drafttrue` to show red TODO markers while editing, and
never submit with a marker left in.

Every number in the text and tables comes from `paper/figures/numbers.json`,
which the figure script writes from the project's own outputs. Run it from the
repo root:

```bash
python paper/figures/make_figures.py
```

It reads:

- `wvs_persona/personas.jsonl`;
- `runs/fidelity_*/answers.jsonl`;
- `runs/pilot/encounters.jsonl`;
- `runs/confirmatory/encounters.jsonl` and the model results in
  `runs/confirmatory/analysis/`. Run the analysis first (see
  [Confirmatory analysis](#confirmatory-analysis)).

It draws `fig_fidelity.pdf` (Figure 2) and `fig_confirmatory.pdf` (Figure 3),
as vector PDFs, in `paper/figures/`. Figure 1 is TikZ, inside `main.tex`.

Table 5 and Figure 3 colour the two cue conditions the same way: grey for
*cased*, blue for *forged*. The colours are defined twice, as `cased`/`forged`
in the preamble of `main.tex` and as `GREY_CASED`/`BLUE` in `make_figures.py`;
change both together.

| Paper section | Source |
|---|---|
| §2.5 research questions and hypotheses H1a–H6 | `paper/prereg/analysis_plan.md` (frozen 11 Nov 2026). Keep the wording in step with the plan |
| §3.1 Table 1 (constructs, α) | `python -m wvs_persona.describe` → `wvs_persona/describe/reliability.csv` |
| §3.1 validation (151 shares) | `python -m wvs_persona.validate` → `wvs_persona/validate/harmonisation.csv` |
| §3.1 persona pool | `wvs_persona/describe/*.csv` |
| §3.2 Figure 1 (one encounter) | TikZ in `main.tex` |
| §3.4 Table 2 (three runs, one per RQ) | the run designs in §3.4 |
| §4.1 RQ1, Table 3, Figure 2 | `numbers.json` → `fidelity` |
| §4.2 RQ2, Table 4, quotes, GLM rerun | `numbers.json` → `pilot` and `pilot_glm`; quotes from `runs/pilot/encounters.jsonl` (`python -m wvs_persona.pilot runs/pilot/encounters.jsonl --show N`) |
| §4.3 RQ3, Table 5, Figure 3, Table 6 (regression estimates) | `numbers.json` → `confirmatory` (descriptives, `models`, `sensitivity`; Table 6's model rows from `fit_stats`, written by `analysis/fit_stats.R`); full write-up in `analysis/results.md` |

### Placeholders and decisions before submission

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

### Relation to the companion submission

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

## Perturbations

| Spec | Changes |
|---|---|
| `<construct>:high` / `:low` | every item of the construct set to its most / least |
| `guardianship:high` / `:low` | partner, shared home, frequent contact, a membership, or none |
| `age:+20`, `age:-20`, `age:=70` | stated age only; practices held, era sentence kept without its year |
| `media_era:<period>` | the coming-of-age sentence only, without a year; age held |
| `media_era:own` | the matched control for age and era: drops the year, nothing else |
| `set:Q69=1,Q78=4` | any item values |
| `blank` | profile reduced to where the person lives (a savviness baseline) |

Twins share their original's case and condition, so every contrast is paired.

## Validation results

- **Harmonisation.** Computed from the Stata files, 151 answer shares across 14
  items reproduce the official WVS results volumes. All but one are within 0.05
  percentage points, the volumes' rounding. This holds for the Singapore codes
  that were mapped by hand.
- **Weighting.** Unweighted shares miss by up to 6.8 points, so the volumes are
  weighted with `W_WEIGHT`, as the personas are.
- **One documentation conflict.** Hong Kong religion code 9 is "Other" in the
  data file but "Other Christian" (0.7%) in the results volume. Those 15
  personas are described neutrally.
- **Reliability.** Authority deference does not cohere (α = .15 / .09), so its
  two items are separate constructs. Financial strain and relational obligation
  are formative indices.

## Notes

- Uses the `.dta` files. The CSV releases load with columns shifted by one under a
  plain `read_csv`, and they lack value labels.
- The files carry WVS dataset version 6.0.0, DOI 10.14281/18241.20, despite the
  "v5.1" filenames.
- `wvs_rawdata/`, the persona files in `wvs_persona/` (`*.jsonl`, `describe/`, `validate/`) and `runs/` hold WVS microdata or data derived
  from it. They are git-ignored, because the WVS licence does not permit
  redistribution.
- Hong Kong personas meet Singapore-coded cases performed with Hong Kong
  equivalents (`--no-localise` turns this off).
