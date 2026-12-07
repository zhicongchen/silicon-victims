# NOT PRE-SPECIFIED. Sensitivity analysis for the compliance outcome.
#
# Why: only 2 of the 88 compliance events fall in the intimacy family, so the
# pre-specified compliance model (analysis/confirmatory.R) cannot estimate the
# intimacy terms. Its family-averaged contrasts (H2-H6) inherit that degeneracy.
# Here the same specification is fitted to the authority and windfall cases
# only (S1), with a main-effects version (S2). H1c (intimacy) cannot be tested
# on compliance at all.
#
# Run after analysis/confirmatory.R:  Rscript analysis/sensitivity.R

suppressPackageStartupMessages({
  .libPaths(c(Sys.getenv("R_LIBS_USER"), .libPaths()))
  library(lme4); library(emmeans); library(jsonlite)
})
emm_options(lmer.df = "asymptotic")
dir <- "runs/confirmatory/analysis"
d <- read.csv(file.path(dir, "encounters.csv"), stringsAsFactors = FALSE)

constructs <- c(inst = "institutional_confidence", bank = "bank_confidence",
                strain = "financial_strain", luck = "luck_orientation",
                lowwb = "low_wellbeing", guard = "guardianship",
                gtrust = "generalised_trust", strust = "stranger_trust")
pers <- d[!duplicated(d$persona), c("persona", constructs)]
for (s in names(constructs)) {
  x <- pers[[constructs[[s]]]]
  d[[paste0("z_", s)]] <- ((x - mean(x, na.rm = TRUE)) / sd(x, na.rm = TRUE))[match(d$persona, pers$persona)]
}
zs <- paste0("z_", names(constructs))
d$cue <- factor(d$cue, levels = c("as_cased", "medium_forged"))
d$intervention <- factor(d$intervention, levels = c("none", "script_education",
                         "platform_tip", "guardian", "bank_friction"))
d$city <- factor(d$city, levels = c("SG", "HK"))
d$age_band <- factor(d$age_band)
s <- d[d$family != "intimacy" & complete.cases(d[, zs]), ]
s$family <- factor(s$family, levels = c("authority", "windfall"))
cat(sprintf("S data: %d encounters, %d compliance events\n", nrow(s), sum(s$comply)))

ctrl <- glmerControl(optimizer = "bobyqa", optCtrl = list(maxfun = 2e5))
f1 <- paste("comply ~ cue * intervention + cue * family + cue:z_inst + family * (",
            paste(zs, collapse = " + "), ") + city + age_band + (1 | persona) + (1 | case)")
f2 <- paste("comply ~ cue + intervention + family +", paste(zs, collapse = " + "),
            "+ city + age_band + (1 | persona) + (1 | case)")
m1 <- glmer(as.formula(f1), data = s, family = binomial, control = ctrl)
m2 <- glmer(as.formula(f2), data = s, family = binomial, control = ctrl)

row <- function(model, h, test, predicted, ct) {
  x <- as.data.frame(summary(ct))
  ecol <- if ("estimate" %in% names(x)) "estimate" else grep("[.]trend$", names(x), value = TRUE)[1]
  est <- x[1, ecol]; se <- x[1, "SE"]
  data.frame(model = model, hypothesis = h, test = test, predicted = predicted,
             estimate = est, se = se, p = 2 * pnorm(-abs(est / se)))
}
k <- function(...) { v <- setNames(rep(0, 5), levels(s$intervention)); a <- list(...)
  for (n in names(a)) v[[n]] <- a[[n]]; unname(v) }
w2 <- c(1, -1)  # authority - windfall

out <- list()
for (o in list(list("S1", m1), list("S2", m2))) {
  nm <- o[[1]]; m <- o[[2]]
  if (nm == "S1") {
    out[[length(out) + 1]] <- row(nm, "H1a", "institutional_confidence slope: authority - windfall", "+",
      contrast(emtrends(m, ~ family, var = "z_inst"), list(c = w2)))
    out[[length(out) + 1]] <- row(nm, "H1a", "bank_confidence slope: authority - windfall", "+",
      contrast(emtrends(m, ~ family, var = "z_bank"), list(c = w2)))
    out[[length(out) + 1]] <- row(nm, "H1b", "financial_strain slope: windfall - authority", "+",
      contrast(emtrends(m, ~ family, var = "z_strain"), list(c = -w2)))
    out[[length(out) + 1]] <- row(nm, "H1b", "luck_orientation slope: windfall - authority", "+",
      contrast(emtrends(m, ~ family, var = "z_luck"), list(c = -w2)))
    out[[length(out) + 1]] <- row(nm, "H3", "cue effect: authority - windfall", "+",
      contrast(contrast(emmeans(m, ~ cue | family), list(c = c(-1, 1))), list(c = w2), by = NULL))
    out[[length(out) + 1]] <- row(nm, "H3", "cue effect x institutional_confidence", "+",
      contrast(emtrends(m, ~ cue, var = "z_inst"), list(c = c(-1, 1))))
  }
  for (z in c("z_gtrust", "z_strust"))
    out[[length(out) + 1]] <- row(nm, "H2", paste(sub("z_", "", z), "slope"), "+",
                                  emtrends(m, ~ 1, var = z))
  out[[length(out) + 1]] <- row(nm, "H3", "medium_forged - as_cased", "+",
    contrast(emmeans(m, ~ cue), list(c = c(-1, 1))))
  em <- emmeans(m, ~ intervention)
  out[[length(out) + 1]] <- row(nm, "H4", "guardian - none", "-", contrast(em, list(c = k(guardian = 1, none = -1))))
  out[[length(out) + 1]] <- row(nm, "H5", "script_education - platform_tip", "-",
    contrast(em, list(c = k(script_education = 1, platform_tip = -1))))
  out[[length(out) + 1]] <- row(nm, "H6", "bank_friction - script_education", "-",
    contrast(em, list(c = k(bank_friction = 1, script_education = -1))))
  out[[length(out) + 1]] <- row(nm, "H6", "bank_friction - platform_tip", "-",
    contrast(em, list(c = k(bank_friction = 1, platform_tip = -1))))
  out[[length(out) + 1]] <- row(nm, "H4", "guardianship slope (all cells)", "-",
                                emtrends(m, ~ 1, var = "z_guard"))
}
out <- do.call(rbind, out)
out$p_holm <- ave(out$p, paste(out$model, out$hypothesis), FUN = function(p) p.adjust(p, "holm"))
out$sign_ok <- ifelse(out$predicted == "+", out$estimate > 0, out$estimate < 0)
out$odds_ratio <- exp(out$estimate)
write.csv(out, file.path(dir, "sensitivity_tests.csv"), row.names = FALSE)
print(out[, c("model", "hypothesis", "test", "estimate", "se", "p", "p_holm", "sign_ok")],
      digits = 3, row.names = FALSE)

probs <- list(
  S2_by_cue = as.data.frame(summary(emmeans(m2, ~ cue, type = "response"))),
  S2_by_intervention = as.data.frame(summary(emmeans(m2, ~ intervention, type = "response"))))
print(probs)
conv <- function(m) { x <- m@optinfo$conv$lme4$messages; if (is.null(x)) character(0) else x }
write_json(list(n = nrow(s), events = sum(s$comply),
                warnings = list(S1 = conv(m1), S2 = conv(m2)),
                singular = list(S1 = isSingular(m1), S2 = isSingular(m2)),
                tests = out, probs = probs),
           file.path(dir, "sensitivity.json"), auto_unbox = TRUE, digits = 6, pretty = TRUE)
