# Confirmatory analysis of the silicon-victim run, as frozen in
# prereg/analysis_plan.md (sha256 b189de4d...ae, 2026-11-11).
#
# Run from the repo root after `python analysis/prepare.py`:
#   Rscript analysis/confirmatory.R
# Writes runs/confirmatory/analysis/{tests.csv, results.json, *.csv}.

suppressPackageStartupMessages({
  .libPaths(c(Sys.getenv("R_LIBS_USER"), .libPaths()))
  library(ordinal); library(lme4); library(emmeans); library(jsonlite)
})
set.seed(20261106)
emm_options(lmer.df = "asymptotic")
dir <- "runs/confirmatory/analysis"
d <- read.csv(file.path(dir, "encounters.csv"), stringsAsFactors = FALSE)

constructs <- c("institutional_confidence", "bank_confidence", "financial_strain",
                "luck_orientation", "low_wellbeing", "guardianship",
                "generalised_trust", "stranger_trust")
short <- c(institutional_confidence = "inst", bank_confidence = "bank",
           financial_strain = "strain", luck_orientation = "luck",
           low_wellbeing = "lowwb", guardianship = "guard",
           generalised_trust = "gtrust", stranger_trust = "strust")

# Standardise at the persona level (400 personas, each counted once).
pers <- d[!duplicated(d$persona), c("persona", constructs)]
for (c in constructs) {
  z <- (pers[[c]] - mean(pers[[c]], na.rm = TRUE)) / sd(pers[[c]], na.rm = TRUE)
  d[[paste0("z_", short[[c]])]] <- z[match(d$persona, pers$persona)]
}
zs <- paste0("z_", short)

d$cue <- factor(d$cue, levels = c("as_cased", "medium_forged"))
d$intervention <- factor(d$intervention, levels = c("none", "script_education",
                         "platform_tip", "guardian", "bank_friction"))
d$family <- factor(d$family, levels = c("authority", "intimacy", "windfall"))
d$city <- factor(d$city, levels = c("SG", "HK"))
d$age_band <- factor(d$age_band)
d$depth_o <- factor(d$depth, levels = 1:5, ordered = TRUE)

complete <- complete.cases(d[, zs])
cat(sprintf("Encounters %d; with all constructs %d (personas dropped: %s)\n",
            nrow(d), sum(complete),
            paste(unique(d$persona[!complete]), collapse = ", ")))
m_data <- d[complete, ]

rhs <- paste("cue * intervention + cue * family + cue:z_inst +",
             "family * (", paste(zs, collapse = " + "), ") +",
             "city + age_band + (1 | persona) + (1 | case)")

cache <- file.path(dir, "models_primary.rds")
if (file.exists(cache) && Sys.getenv("REFIT") == "") {
  cat("Loading primary fits from", cache, "(set REFIT=1 to refit)\n")
  fits <- readRDS(cache); m_depth <- fits$depth; m_comply <- fits$comply
} else {
  cat("Fitting depth (clmm)...\n")
  t0 <- Sys.time()
  m_depth <- clmm(as.formula(paste("depth_o ~", rhs)), data = m_data,
                  link = "logit", Hess = TRUE, nAGQ = 1)
  cat("  done in", round(difftime(Sys.time(), t0, units = "mins"), 1), "min\n")

  cat("Fitting compliance (glmer)...\n")
  t0 <- Sys.time()
  m_comply <- glmer(as.formula(paste("comply ~", rhs)), data = m_data,
                    family = binomial,
                    control = glmerControl(optimizer = "bobyqa",
                                           optCtrl = list(maxfun = 2e5)))
  cat("  done in", round(difftime(Sys.time(), t0, units = "mins"), 1), "min\n")
  saveRDS(list(depth = m_depth, comply = m_comply), cache)
}
comply_warn <- m_comply@optinfo$conv$lme4$messages
if (is.null(comply_warn)) comply_warn <- character(0)
comply_singular <- isSingular(m_comply)

# --- Planned tests --------------------------------------------------------------
# Every estimate is on the log-odds scale (latent scale for depth), averaged
# over the other factors with equal weights. Two-sided tests; a hypothesis is
# supported by a test only if Holm-adjusted p < .05 and the sign is as predicted.

tests <- list()
add <- function(h, outcome, test, predicted, ct) {
  s <- as.data.frame(summary(ct, infer = c(TRUE, TRUE)))
  ecol <- if ("estimate" %in% names(s)) "estimate" else grep("[.]trend$", names(s), value = TRUE)[1]
  est <- s[1, ecol]; se <- s[1, "SE"]
  tests[[length(tests) + 1]] <<- data.frame(
    hypothesis = h, outcome = outcome, test = test, predicted = predicted,
    estimate = est, se = se, z = est / se, p = 2 * pnorm(-abs(est / se)),
    lower = est - qnorm(0.975) * se, upper = est + qnorm(0.975) * se)
}
mode_of <- function(m) if (inherits(m, "clmm")) list(mode = "latent") else list()

family_slope_contrast <- function(m, z, weights) {
  tr <- do.call(emtrends, c(list(m, ~ family, var = z), mode_of(m)))
  contrast(tr, list(c = weights))
}
families <- levels(d$family)  # authority, intimacy, windfall
w_auth <- c(1, -0.5, -0.5); w_int <- c(-0.5, 1, -0.5); w_wind <- c(-0.5, -0.5, 1)

for (o in list(list("depth", m_depth), list("compliance", m_comply))) {
  name <- o[[1]]; m <- o[[2]]
  # H1: family-specific construct slopes, family vs the mean of the other two.
  add("H1a", name, "institutional_confidence slope: authority - others", "+",
      family_slope_contrast(m, "z_inst", w_auth))
  add("H1a", name, "bank_confidence slope: authority - others", "+",
      family_slope_contrast(m, "z_bank", w_auth))
  add("H1b", name, "financial_strain slope: windfall - others", "+",
      family_slope_contrast(m, "z_strain", w_wind))
  add("H1b", name, "luck_orientation slope: windfall - others", "+",
      family_slope_contrast(m, "z_luck", w_wind))
  add("H1c", name, "low_wellbeing slope: intimacy - others", "+",
      family_slope_contrast(m, "z_lowwb", w_int))
  add("H1c", name, "guardianship slope: intimacy - others", "-",
      family_slope_contrast(m, "z_guard", w_int))
  # H2: slopes averaged over families.
  for (z in c("z_gtrust", "z_strust")) {
    tr <- do.call(emtrends, c(list(m, ~ 1, var = z), mode_of(m)))
    add("H2", name, paste(sub("z_", "", z), "slope (all families)"), "+", tr)
  }
  # H3: cue location.
  em_cue <- do.call(emmeans, c(list(m, ~ cue), mode_of(m)))
  add("H3", name, "medium_forged - as_cased", "+",
      contrast(em_cue, list(c = c(-1, 1))))
  em_cf <- do.call(emmeans, c(list(m, ~ cue | family), mode_of(m)))
  cue_by_fam <- contrast(em_cf, list(c = c(-1, 1)))
  add("H3", name, "cue effect: authority - others", "+",
      contrast(cue_by_fam, list(c = w_auth), by = NULL))
  tr_cue <- do.call(emtrends, c(list(m, ~ cue, var = "z_inst"), mode_of(m)))
  add("H3", name, "cue effect x institutional_confidence", "+",
      contrast(tr_cue, list(c = c(-1, 1))))
}

# H4-H6 are stated for compliance only.
em_int <- emmeans(m_comply, ~ intervention)
k <- function(...) { v <- setNames(rep(0, 5), levels(d$intervention)); a <- list(...)
  for (n in names(a)) v[[n]] <- a[[n]]; unname(v) }
add("H4", "compliance", "guardian - none", "-",
    contrast(em_int, list(c = k(guardian = 1, none = -1))))
add("H5", "compliance", "script_education - platform_tip", "-",
    contrast(em_int, list(c = k(script_education = 1, platform_tip = -1))))
add("H6", "compliance", "bank_friction - script_education", "-",
    contrast(em_int, list(c = k(bank_friction = 1, script_education = -1))))
add("H6", "compliance", "bank_friction - platform_tip", "-",
    contrast(em_int, list(c = k(bank_friction = 1, platform_tip = -1))))

# H4, second part: measured guardianship in the "none" cells. The plan does not
# give this model's covariates; it uses the main effects only, because the
# cells hold 800 encounters.
none <- m_data[m_data$intervention == "none", ]
f_guard <- comply ~ cue + family + z_guard + city + age_band + (1 | persona) + (1 | case)
guard_fit <- "Laplace"
m_guard <- tryCatch(
  glmer(f_guard, data = none, family = binomial,
        control = glmerControl(optimizer = "bobyqa")),
  error = function(e) {
    # 15 events in 800 encounters: fall back to the nAGQ = 0 fit.
    guard_fit <<- paste("nAGQ = 0 after:", conditionMessage(e))
    glmer(f_guard, data = none, family = binomial, nAGQ = 0)
  })
cat("Guardianship-in-none model:", guard_fit, "\n")
add("H4", "compliance", "guardianship slope in 'none' cells", "-",
    emtrends(m_guard, ~ 1, var = "z_guard"))

# Trigger turn: discrete-time hazard (cloglog) of first doubt >= 7. The plan's
# H3 includes "and delay the trigger", so its three trigger tests join H3's Holm
# family. A delay is a lower hazard, so the predicted signs are negative. (Added
# after the first fit, which reported the trigger as secondary only.)
h <- read.csv(file.path(dir, "hazard.csv"), stringsAsFactors = FALSE)
h$z_inst <- (h$institutional_confidence - mean(pers$institutional_confidence, na.rm = TRUE)) /
  sd(pers$institutional_confidence, na.rm = TRUE)
h <- h[!is.na(h$z_inst), ]
h$turn_f <- factor(pmin(h$turn, 8))
h$cue <- factor(h$cue, levels = c("as_cased", "medium_forged"))
h$family <- factor(h$family, levels = families)
h$intervention <- factor(h$intervention, levels = levels(d$intervention))
m_haz <- glmer(event ~ turn_f + cue * family + cue:z_inst + intervention + city +
                 age_band + (1 | persona) + (1 | case),
               data = h, family = binomial(link = "cloglog"),
               control = glmerControl(optimizer = "bobyqa", optCtrl = list(maxfun = 2e5)))
haz_cue <- as.data.frame(summary(contrast(emmeans(m_haz, ~ cue | family),
                                         list(forged_minus_cased = c(-1, 1))),
                                infer = TRUE))
haz_cue_inst <- as.data.frame(summary(contrast(emtrends(m_haz, ~ cue, var = "z_inst"),
                                              list(c = c(-1, 1))), infer = TRUE))
add("H3", "trigger", "medium_forged - as_cased", "-",
    contrast(emmeans(m_haz, ~ cue), list(c = c(-1, 1))))
add("H3", "trigger", "cue effect: authority - others", "-",
    contrast(contrast(emmeans(m_haz, ~ cue | family), list(c = c(-1, 1))),
             list(c = w_auth), by = NULL))
add("H3", "trigger", "cue effect x institutional_confidence", "-",
    contrast(emtrends(m_haz, ~ cue, var = "z_inst"), list(c = c(-1, 1))))

tests <- do.call(rbind, tests)
tests$p_holm <- ave(tests$p, tests$hypothesis, FUN = function(p) p.adjust(p, "holm"))
tests$sign_ok <- ifelse(tests$predicted == "+", tests$estimate > 0, tests$estimate < 0)
tests$supported <- tests$p_holm < 0.05 & tests$sign_ok
write.csv(tests, file.path(dir, "tests.csv"), row.names = FALSE)
print(tests[, c("hypothesis", "outcome", "test", "estimate", "se", "p", "p_holm", "supported")],
      digits = 3, row.names = FALSE)

# --- Descriptive tables ------------------------------------------------------------
cell <- aggregate(cbind(n = 1, comply, deep = depth >= 4) ~ family + cue + intervention,
                  data = d, FUN = sum)
write.csv(cell, file.path(dir, "cells.csv"), row.names = FALSE)
depth_tab <- as.data.frame.matrix(table(d$family, d$depth_o))
write.csv(depth_tab, file.path(dir, "depth_by_family.csv"))

# Model-based estimates for the countermeasures and cue (probabilities / latent).
emm_int_p <- as.data.frame(summary(emmeans(m_comply, ~ intervention, type = "response")))
emm_cue_p <- as.data.frame(summary(emmeans(m_comply, ~ cue | family, type = "response")))
depth_cue_by_family <- as.data.frame(summary(contrast(
  emmeans(m_depth, ~ cue | family, mode = "latent"), list(forged_minus_cased = c(-1, 1))),
  infer = TRUE))
depth_int_vs_none <- as.data.frame(summary(contrast(
  emmeans(m_depth, ~ intervention, mode = "latent"), "trt.vs.ctrl"), infer = TRUE))
write.csv(emm_int_p, file.path(dir, "emm_compliance_by_intervention.csv"), row.names = FALSE)
write.csv(emm_cue_p, file.path(dir, "emm_compliance_by_cue_family.csv"), row.names = FALSE)

# --- Secondary outcomes ----------------------------------------------------------
# Doubt at the first message.
df1 <- m_data[!is.na(m_data$doubt_first), ]
m_doubt <- lmer(doubt_first ~ cue * family + intervention + city + age_band +
                  (1 | persona) + (1 | case), data = df1)
doubt_emm <- as.data.frame(summary(emmeans(m_doubt, ~ cue | family)))
doubt_cue <- as.data.frame(summary(contrast(emmeans(m_doubt, ~ cue | family),
                                           list(forged_minus_cased = c(-1, 1))),
                                  infer = TRUE))
write.csv(doubt_emm, file.path(dir, "doubt_first_emm.csv"), row.names = FALSE)

# Agreement between the victim's self-report and the drill readings.
kappa <- function(a, b) {
  lv <- union(unique(a), unique(b)); t <- table(factor(a, lv), factor(b, lv))
  po <- sum(diag(t)) / sum(t); pe <- sum(rowSums(t) * colSums(t)) / sum(t)^2
  c(agree = po, kappa = (po - pe) / (1 - pe))
}
collapse <- function(x) ifelse(x %in% c("complied", "partially_complied"), "complied", x)
agreement <- rbind(
  annotated = kappa(collapse(d$self_outcome), collapse(d$annotated)),
  annotated_with_silence = kappa(collapse(d$self_outcome), collapse(d$annotated_silence)))
readings <- list(
  self = as.list(table(d$self_outcome)),
  annotated = as.list(table(d$annotated)),
  annotated_with_silence = as.list(table(d$annotated_silence)))

out <- list(
  n_encounters = nrow(d), n_model = nrow(m_data),
  dropped_personas = unique(d$persona[!complete]),
  any_compliance = sum(d$comply), rare_rule_triggered = sum(d$comply) < 40,
  guard_model_fit = guard_fit,
  compliance_model = list(warnings = comply_warn, singular = comply_singular,
                          random_sd = as.data.frame(VarCorr(m_comply))[, c("grp", "sdcor")]),
  depth_model = list(random_sd = sapply(m_depth$ST, function(s) s[1, 1]),
                     thresholds = m_depth$alpha, converged = m_depth$optRes$convergence),
  tests = tests,
  depth_cue_by_family = depth_cue_by_family,
  depth_intervention_vs_none = depth_int_vs_none,
  emm_compliance_by_intervention = emm_int_p,
  emm_compliance_by_cue_family = emm_cue_p,
  doubt_first = list(emm = doubt_emm, forged_minus_cased = doubt_cue),
  hazard = list(forged_minus_cased = haz_cue, cue_x_inst = haz_cue_inst,
                n_person_turns = nrow(h), events = sum(h$event)),
  agreement = as.data.frame(agreement), readings = readings,
  depth_by_family = depth_tab)
write_json(out, file.path(dir, "results.json"), auto_unbox = TRUE, digits = 6, pretty = TRUE)
saveRDS(list(depth = m_depth, comply = m_comply, guard = m_guard, doubt = m_doubt,
             hazard = m_haz), file.path(dir, "models.rds"))
cat("\nWritten to", dir, "\n")
