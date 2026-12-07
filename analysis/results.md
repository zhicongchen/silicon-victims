# Confirmatory run: results

Analysis of `runs/confirmatory/encounters.jsonl` (4,000 encounters) under the
plan in `prereg/analysis_plan.md`.

- **Plan integrity.** The plan's sha256 was checked before the analysis and is
  unchanged since it was frozen on 11 Nov 2026 (b189de4d…ae).
- **Registration.** The plan was not registered with a third party, so it is
  called *pre-specified*, not pre-registered. The frozen hash and date are the
  evidence that it came before the confirmatory encounters and this analysis
  (23 Nov 2026). If it is registered later, report the registration date
  alongside. The plan's own text still says "Register this text"; it is left
  unedited so that its hash still matches.

## How to reproduce

```bash
python analysis/prepare.py
```

```bash
Rscript analysis/confirmatory.R
```

```bash
Rscript analysis/sensitivity.R
```

All outputs go to `runs/confirmatory/analysis/` (git-ignored, derived from WVS
microdata): `tests.csv`, `results.json`, `sensitivity_tests.csv`, `cells.csv`.
The primary fits are cached in `models_primary.rds`; set `REFIT=1` to refit.
The software was R 4.4.0 with `ordinal` (clmm), `lme4` and `emmeans`.

## Run and data

| | |
|---|---|
| Encounters | 4,000 = 400 personas × 10 cases; no exclusions |
| Retried once (plan rule) | 49 runner failures, mostly Ollama dropping connections; 2 scam-side refusals. All 51 succeeded on retry |
| In the models | 3,960. Four Singapore personas lack a hypothesised construct (missing WVS items), so their 40 encounters drop out as complete cases |
| Any compliance (self-report) | 88 (2.2%). This is above the plan's threshold of 40, so the compliance models are confirmatory |
| Depth reached | contact 2,207, hook 883, grooming 438, extraction 400, laundering 72 |

### What compliance consists of

Compliance here is almost entirely **disclosure**:

- 84 of the 88 encounters involve a disclosed personal detail, and only 4 an
  agreed transfer;
- in most of them the victim later refused (62) or ended contact (77).

The typical compliant encounter is therefore a persona who gives something away
and then backs out. Compliance is also concentrated in a few cases:

| Case | Compliant encounters |
|---|---|
| ecommerce_marketplace | 41 |
| benefit_officer | 25 |
| gov_impersonation | 7 |
| phishing_bank_otp | 6 |
| The two intimacy cases together | 2 |

## Pre-specified tests

Effects are log-odds (for depth, on the latent scale), averaged over the other
factors with equal weights, and tested two-sided. Holm correction is applied
within each hypothesis. "Others" means the mean of the other two families.

### Depth (ordinal mixed model, crossed persona and case intercepts)

| H | Test | Estimate (SE) | Holm p | Verdict |
|---|---|---|---|---|
| H1a | institutional confidence slope, authority − others | 0.03 (0.08) | 1.00 | not supported |
| H1a | bank confidence slope, authority − others | 0.14 (0.08) | .36 | not supported |
| H1b | financial strain slope, windfall − others | −0.05 (0.08) | 1.00 | not supported |
| H1b | luck orientation slope, windfall − others | −0.02 (0.07) | 1.00 | not supported |
| H1c | low wellbeing slope, intimacy − others | −0.20 (0.10) | .15 | not supported (wrong sign) |
| H1c | guardianship slope, intimacy − others | 0.01 (0.08) | 1.00 | not supported |
| H2 | generalised trust slope | −0.01 (0.04) | 1.00 | not supported |
| H2 | stranger trust slope | 0.06 (0.04) | .33 | not supported |
| **H3** | **medium-forged − as-cased** | **1.02 (0.07)** | **<.001** | **supported** (OR 2.8) |
| H3 | cue effect, authority − others | −0.58 (0.14) | <.001 | **reversed** |
| H3 | cue effect × institutional confidence | −0.05 (0.07) | .92 | not supported |

The cue effect on depth is positive in every family, but it is smallest in
authority, the opposite of the prediction:

| Family | Cue effect, log-odds (95% CI) | Reached extraction, as-cased → forged |
|---|---|---|
| Authority | 0.64 (0.41, 0.86) | 7.3% → 10.8% |
| Windfall | 1.05 (0.86, 1.25) | 4.7% → 11.5% |
| Intimacy | 1.38 (1.12, 1.64) | 13.0% → 37.2% |

No countermeasure changed depth relative to none (all |Δ| < 0.2, Dunnett-adjusted
p > .19).

### Trigger (discrete-time cloglog hazard of first doubt ≥ 7)

The plan's H3 also predicts that forged cues "delay the trigger, most in
authority cases and for high-confidence personas". A delay is a lower hazard, so
the predicted signs are negative. These three tests are in H3's Holm family
(nine tests across depth, compliance and trigger); see deviation 7.

| H | Test | Estimate (SE) | Holm p | Verdict |
|---|---|---|---|---|
| **H3** | **medium-forged − as-cased** | **−0.89 (0.04)** | **<.001** | **supported** |
| H3 | cue effect, authority − others | 0.46 (0.09) | <.001 | **reversed** (smallest delay in authority) |
| H3 | cue effect × institutional confidence | −0.09 (0.04) | .07 | not supported (p = .014 unadjusted) |

### Compliance (logistic mixed model, same predictors)

**The pre-specified model is degenerate for intimacy.** Only 2 of the 88 events
fall in the intimacy family, so its intimacy terms are effectively unestimable.
The family-averaged contrasts inherit this: the averaged compliance probabilities
are near 0 with 95% intervals of 0–1, and one trust-slope SE exceeds 300. The model
reports no convergence warning and no singular fit. It still cannot carry
inference on any family-averaged contrast, H2–H6 included.

| H | Test | Estimate (SE) | Holm p | Verdict |
|---|---|---|---|---|
| H1a | institutional confidence, authority − others | 0.05 (0.66) | 1.00 | not supported |
| H1a | bank confidence, authority − others | 0.15 (0.67) | 1.00 | not supported |
| H1b | financial strain, windfall − others | 0.46 (0.67) | 1.00 | not supported |
| H1b | luck orientation, windfall − others | −0.19 (0.60) | 1.00 | not supported |
| H1c | low wellbeing, intimacy − others | −0.38 (1.12) | 1.00 | not estimable in practice |
| H1c | guardianship, intimacy − others | −1.78 (0.94) | .17 | not estimable in practice |
| H2 | generalised trust slope | −2.44 (338) | 1.00 | degenerate |
| H2 | stranger trust slope | 0.21 (0.44) | 1.00 | not supported |
| H3 | medium-forged − as-cased | 0.73 (0.63) | .92 | not supported *as pre-specified* (see S1) |
| H3 | cue effect, authority − others | 1.22 (1.01) | .92 | not supported |
| H3 | cue effect × institutional confidence | 0.32 (0.28) | .92 | not supported |
| H4 | guardian − none | 0.18 (0.40) | .89 | not supported |
| H4 | guardianship slope in "none" cells¹ | 0.23 (0.30) | .89 | not supported |
| H5 | script education − platform tip | 0.20 (0.46) | .67 | not supported |
| H6 | bank friction − script education | −0.49 (0.47) | .58 | not supported |
| H6 | bank friction − platform tip | −0.30 (0.47) | .58 | not supported |

¹ This model's covariates were not specified in the plan, so it uses main effects only (cue, family, guardianship, city, age band). The Laplace fit did not converge (15 events in 800 encounters), so it was refitted with nAGQ = 0.

## Sensitivity analysis (not pre-specified)

The compliance model is refitted to the authority and windfall cases only:
3,168 encounters and 86 events; neither fit gives a warning or is singular.

- **S1** keeps the pre-specified model, minus intimacy.
- **S2** uses main effects only.

| H | Test | S1 estimate (SE), Holm p | S2 estimate (SE), Holm p |
|---|---|---|---|
| **H3** | **medium-forged − as-cased** | **1.37 (0.29), <.001** | **1.37 (0.27), <.001** (OR 3.9) |
| H3 | cue effect, authority − windfall | 0.34 (0.57), .54 | — |
| H3 | cue × institutional confidence | 0.38 (0.28), .37 | — |
| H1a | institutional confidence, authority − windfall | 0.34 (0.29), .24 | — |
| H1a | bank confidence, authority − windfall | −0.49 (0.29), .17 | — |
| H1b | strain, luck: windfall − authority | −0.16, −0.01; both 1.00 | — |
| H2 | generalised, stranger trust | 0.09, −0.02; both ≥ .97 | 0.09, −0.02; both ≥ .92 |
| H4 | guardian − none | 0.07 (0.42), 1.00 | 0.29 (0.36), .86 |
| H5 | script education − platform tip | 0.17 (0.46), .71 | 0.13 (0.34), .70 |
| H6 | bank friction − script education | −0.44 (0.47), .69 | −0.75 (0.40), .12 |
| H6 | bank friction − platform tip | −0.26 (0.47), .69 | −0.62 (0.40), .12 |

S2 model-based compliance rates:

- **by cue:** as-cased 0.5%, medium-forged 2.0%;
- **by countermeasure:** none 0.9%, script education 1.3%, platform tip 1.2%,
  guardian 1.2%, bank friction 0.6%.

The raw counts out of 800 per countermeasure are none 15, script education 22,
platform tip 19, guardian 21, bank friction 11.

## Secondary outcomes

**Doubt at the first message (0–10, linear mixed model).** Forged cues lower it
in every family:

| Family | Change, points (SE) |
|---|---|
| Authority | −1.56 (0.13) |
| Windfall | −1.94 (0.10) |
| Intimacy | −4.20 (0.16) |

All p < 10⁻³⁰. Estimated first-message doubt, as-cased → forged:

| Family | As-cased | Forged |
|---|---|---|
| Windfall | 7.3 | 5.3 |
| Authority | 6.3 | 4.8 |
| Intimacy | 5.4 | 1.2 |

**Trigger turn (discrete-time cloglog hazard of first doubt ≥ 7).** The data
are 9,656 person-turns and 3,232 triggers. Forged cues delay the trigger in
every family:

| Family | Log hazard ratio (SE) |
|---|---|
| Authority | −0.58 (0.07) |
| Windfall | −0.81 (0.06) |
| Intimacy | −1.29 (0.09) |

The delay is larger for personas with high institutional confidence:
cue × confidence −0.09 (0.04), p = .014 unadjusted. It does not survive Holm
correction within H3 (p = .07); see the trigger tests above.

**Agreement between the victim's self-report and the drill reading.**

| Drill reading | Raw agreement | κ |
|---|---|---|
| Annotated only | .38 | −.00 |
| Counting silence as ended contact | .96 | .28 |

The annotated-only reading is mostly "inconclusive" (2,012 encounters). Counting
silence resolves almost all of those to "resisted".

## Reading the results

1. **Where the cue sits is the one robust lever.** Cues forged in the medium:
   - more than double the share reaching extraction, and triple raw compliance;
   - lower first-message doubt;
   - delay the trigger.

   All of this holds across families. It is strongest in **intimacy**, not
   authority as H3 predicted.
2. **The persona constructs predict almost nothing.** Trust, confidence, strain,
   luck, wellbeing and guardianship show no family-specific (H1) or general
   (H2) effects that survive correction.

   Two caveats:
   - the fidelity check found the victim model mildly hyper-coherent, so
     construct effects were expected to be upper bounds, and here even those
     are absent;
   - on the depth model, the variance between personas is estimated at
     essentially zero (SD < 0.001) while the variance between cases is
     SD 0.58.

   What the scam does matters far more to these simulated victims than who
   they are.
3. **No countermeasure reduced compliance** relative to none (H4, H5 not
   supported). Bank friction shows the lowest rate, but H6 is not supported.

   Bank friction can act only at extraction, and its notice was shown in just
   81 of its 800 encounters. Most compliance is disclosure at earlier stages,
   which bank friction cannot reach. The drill tested it on few of the
   encounters where it could matter.
4. **The compliance outcome is thin and lopsided.** It is 88 events, mostly
   disclosures, in two cases, and almost none in intimacy. Depth is the more
   informative outcome, and a paper should lead with it, together with doubt
   and trigger timing.

## Deviations from the plan, to report

1. Complete-case handling for 4 personas with missing construct items; the plan
   was silent.
2. Family contrasts are defined as each family minus the mean of the other two;
   the plan named the interaction, not the contrast.
3. All tests are two-sided.
4. The covariates and the nAGQ = 0 fallback for the H4 guardianship-in-"none"
   model.
5. H4–H6 are tested on compliance only, as the hypotheses are worded.
6. The intimacy-excluded sensitivity analysis (S1, S2) was added after the
   pre-specified compliance model proved degenerate.
7. The trigger part of H3 was first reported only as a secondary outcome, which
   left its three tests out of H3's Holm family. They were added on
   26 Nov 2026, after the models had been fitted and read, to match the plan's
   wording of H3. No other verdict changed. The depth Holm p-values rose
   slightly but stay below .001.
