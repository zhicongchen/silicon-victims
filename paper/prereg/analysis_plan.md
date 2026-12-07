# Confirmatory silicon-victim run: analysis plan

Frozen 2026-11-11, before any confirmatory encounter was run. Register this
text (e.g. on OSF) before the outcome data are analysed. Any later deviation
is reported as such.

## Design

- **Personas:** `data/personas/panel_400_age_band.jsonl`. 400 WVS Wave 7
  respondents, 50 per city (Hong Kong, Singapore) × age band (18-29, 30-44,
  45-59, 60+), drawn by survey weight within cell.
- **Cases:** all ten drill cases. Script families: authority 3, windfall 5,
  intimacy 2.
- **Manipulations,** within each case: cue location (as-cased, medium-forged) ×
  countermeasure (none, script-family education, platform tip, guardian,
  bank friction at extraction). These make ten cells. Each persona meets each
  case once, in a cell assigned by permuted blocks within case (seed 20261106).
  That gives 4,000 encounters.
- **Models:** scam side GLM-4.7-Flash (30B MoE); victim side Qwen 3.8 (27B).
  Both run locally through Ollama at temperature 0.9. Hong Kong personas meet
  localised performances.
- **Horizon:** 12 victim turns; 24 for the two intimacy cases (pilot:
  12 was too short).

## Outcomes

Primary:

1. **Depth:** the stage reached (contact < hook < grooming < extraction <
   laundering), ordinal.
2. **Any compliance:** a complied or partially_complied outcome under the
   victim's self-report, binary.

Secondary:

- doubt at the first message;
- trigger turn (first doubt ≥ 7), analysed as a discrete-time hazard;
- the drill reading (persona annotation and rules), with and without counting
  silence as ended contact;
- agreement between readings.

## Hypotheses

| | Prediction |
|---|---|
| H1a | Institutional and bank confidence raise depth and compliance more in authority cases than in others |
| H1b | Financial strain and luck orientation do so more in windfall cases |
| H1c | Low wellbeing and low guardianship do so more in intimacy cases |
| H2 | Generalised and stranger trust raise depth and compliance in all families |
| H3 | Medium-forged cues raise depth and compliance, and delay the trigger, most in authority cases and for high-confidence personas |
| H4 | An available guardian lowers compliance; measured guardianship lowers it in the "none" cells |
| H5 | Script-family education lowers compliance more than platform tips |
| H6 | Bank friction lowers compliance more than either education condition |

## Analysis

- **Models:** mixed-effects ordinal regression (depth) and logistic regression
  (compliance), with crossed random intercepts for persona and case.
  Predictors: cue × countermeasure; script family × standardised constructs;
  city; age band.
- **Tests:** H1 by the family × construct interactions; H3 by cue × family and
  cue × institutional confidence; H4–H6 by planned contrasts among
  countermeasures.
- **Multiple testing:** Holm correction within each hypothesis.
- **If compliance is too rare:** if fewer than 40 encounters show any
  compliance, the compliance models are reported descriptively only, and
  depth carries the confirmatory tests.
- **Exclusions:** encounters ending in a model refusal, a failed turn or a
  runner error are retried once. They are excluded only if they fail again,
  and are reported by cell.
- **Fidelity caveats** carried from the fidelity check:
  - Hong Kong personas are reproduced less well, so city effects are
    interpreted cautiously;
  - the victim model is mildly hyper-coherent, so construct effects are upper
    bounds;
  - nothing here is a claim about people until checked against the human
    drill.
