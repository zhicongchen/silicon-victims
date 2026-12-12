# Persona fidelity: first check (2026-11-11)

80 personas from `panel_400_age_band.jsonl`, 10 per city × age band. Each
answered the 12 held-out WVS items in one call (local Ollama, temperature 0.9,
one run per configuration; gemma4 and glm-4.7-flash added on 2026-12-12). Scored by `python -m wvs_persona.fidelity --score`.

| Run | Exact accuracy | Individual r (9 ordinal items) | Trust/confidence answers at a scale end (real: 0.13) | Mean abs bias (codes) | HK / SG accuracy | 18-29 / 60+ accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| qwen3.5:9b, contrastive prompt | 0.428 | 0.285 | 0.39 | 0.33 | 0.38 / 0.48 | 0.38 / 0.39 |
| qwen3.5:9b, neutral prompt | 0.454 | 0.295 | 0.37 | 0.25 | 0.42 / 0.49 | 0.42 / 0.47 |
| qwen3.8 (27B), neutral prompt | 0.603 | 0.364 | 0.07 | 0.22 | 0.54 / 0.67 | 0.56 / 0.58 |
| gemma4 (8B), neutral prompt | 0.558 | 0.413 | 0.07 | 0.27 | 0.48 / 0.64 | 0.50 / 0.56 |
| glm-4.7-flash (30B MoE), neutral prompt | 0.500 | 0.304 | 0.40 | 0.28 | 0.44 / 0.56 | 0.50 / 0.45 |

Baselines: city modal answer 0.588; city × age band × sex modal answer 0.622;
the demographic baseline's individual r averages 0.23 where it varies.

## Reading

- **qwen3.5:9b caricatures.** About three times as many extreme answers on
  trust and confidence as real respondents. It reports less trust and
  confidence than the respondents did (+0.2 to +0.6 on 1-4 codes) and far more
  insecurity from crime. As a victim it would likely be too sceptical, pushing
  simulated compliance down.
- **The contrastive wording made it worse.** "Not the most common answer"
  pushed answers away from typical ones. Neutral wording is now the default.
- **qwen3.8 (27B) is calibrated on trust and confidence.** It beats both
  baselines on trust in other religions, confidence in the armed forces, the
  legislature and elections, worry about children's education, belief in God
  and religious self-description.
- **qwen3.8 is weak on hardship and safety.** It falls below the baselines on
  feeling unsafe from crime, going without income, standard of living,
  neighbourhood security and confidence in charities. The real answers there
  are dominated by one category, and the model overstates hardship.
- **Mild hyper-coherence.** qwen3.8 ties some answers to the profile more
  tightly than people do: going without income vs financial strain, r = -0.69
  vs -0.42 among respondents. Construct effects in the simulation may come out
  somewhat larger than in people.
- **Hong Kong personas are imitated worse than Singapore ones** under every
  model (0.54 vs 0.67 for qwen3.8). City differences in simulated behaviour may
  partly be fidelity differences (RQ-B). This is the case for the planned
  Chinese-language robustness check.
- **No older-age penalty here.** qwen3.8 is as accurate for those 60+ as for
  those 18-29.

Caveats: n = 80 and one stochastic run per configuration. Item-level accuracy
has a standard error of about 0.05.

Recommendation: use qwen3.8 (27B) for the victim side, with gemma4 on the scam
side so the two sides are different model families.

## Added 2026-12-12: the other two local models

gemma4 (8B) is calibrated (extremes 0.07, like qwen3.8) but less accurate
(0.558; beats the demographic guess on 5 of 12 items). glm-4.7-flash (30B MoE)
caricatures like qwen3.5:9b (extremes 0.40; beats the guess on 1 item). Size
does not predict fidelity, and qwen3.8 remains the most faithful of the four.
