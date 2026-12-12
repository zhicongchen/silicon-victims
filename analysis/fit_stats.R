# Fit statistics for the paper's regression table (Table 6): observations,
# events, groups, random-effect SDs, log-likelihood and AIC for every RQ3 model.
# The two sensitivity models (S1, S2) are refitted exactly as in sensitivity.R,
# which does not save them. Writes runs/confirmatory/analysis/fit_stats.json.
#
# Run after analysis/confirmatory.R:  Rscript analysis/fit_stats.R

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
suppressPackageStartupMessages(library(ordinal))
m <- readRDS(file.path(dir, "models.rds"))
sdre <- function(x) { v <- as.data.frame(VarCorr(x)); setNames(round(v$sdcor, 3), v$grp) }
out <- list()
for (k in c("depth", "comply", "hazard", "guard")) {
  x <- m[[k]]
  if (inherits(x, "clmm")) {
    re <- sapply(x$ST, function(s) round(as.numeric(s), 3))
    out[[k]] <- list(n = x$info$nobs, ll = round(as.numeric(logLik(x)), 1), aic = round(AIC(x), 1), re = re)
  } else {
    y <- model.response(model.frame(x))
    out[[k]] <- list(n = nobs(x), events = sum(y), groups = as.list(ngrps(x)), ll = round(as.numeric(logLik(x)), 1), aic = round(AIC(x), 1), re = as.list(sdre(x)))
  }
}
for (k in c("S1", "S2")) {
  x <- if (k == "S1") m1 else m2
  out[[k]] <- list(n = nobs(x), events = sum(model.response(model.frame(x))), groups = as.list(ngrps(x)), ll = round(as.numeric(logLik(x)), 1), aic = round(AIC(x), 1), re = as.list(sdre(x)))
}
out$depth$groups <- as.list(m$depth$dims$nlev.re)
write(toJSON(out, auto_unbox = TRUE, pretty = TRUE), file.path(dir, "fit_stats.json"))
