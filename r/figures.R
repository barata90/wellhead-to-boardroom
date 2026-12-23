# Two figures for the technical appendix, in R with ggplot2.
#   Rscript r/figures.R        reads evidence/story.json, writes docs/figures/*.png

suppressPackageStartupMessages({library(ggplot2); library(jsonlite)})

story <- fromJSON("evidence/story.json", simplifyVector = TRUE)
ink <- "#1D2A74"; soft <- "#4A5591"; blue <- "#3549C4"; orange <- "#E0662F"

paper <- theme_minimal(base_size = 12, base_family = "sans") +
  theme(text = element_text(colour = ink), axis.text = element_text(colour = soft), panel.grid.minor = element_blank(),
        panel.grid.major = element_line(colour = "#E4E8F4", linewidth = 0.3), plot.title = element_text(face = "bold", size = 14),
        plot.subtitle = element_text(colour = soft, margin = margin(b = 10)), plot.title.position = "plot", plot.margin = margin(14, 18, 10, 12))

# ---- 1. the export meter against the rest of the plant --------------------------------------------------------
m <- story$meter
daily <- as.data.frame(m$daily); names(daily) <- c("day", "read", "estimate", "cusum")
daily$day <- as.Date(daily$day)
daily[c("read", "estimate", "cusum")] <- lapply(daily[c("read", "estimate", "cusum")], as.numeric)
daily$gap <- 100 * (daily$read / daily$estimate - 1)

drift <- ggplot(daily, aes(day, gap)) +
  annotate("rect", xmin = as.Date(m$drift_began), xmax = as.Date(m$calibrated_on), ymin = -Inf, ymax = Inf, fill = orange, alpha = 0.08) +
  geom_hline(yintercept = 0, colour = soft, linewidth = 0.4) +
  geom_point(colour = blue, size = 1.4, alpha = 0.7) +
  geom_smooth(method = "loess", span = 0.25, se = FALSE, colour = orange, linewidth = 1, formula = y ~ x) +
  geom_vline(xintercept = as.Date(m$flagged_on), linetype = "dashed", colour = soft) +
  annotate("text", x = as.Date(m$flagged_on) + 1, y = 1.6, hjust = 0, size = 3.5, colour = ink, label = paste0("flagged after ", m$days_to_flag, " days")) +
  annotate("text", x = as.Date(m$calibrated_on) + 1, y = -3.2, hjust = 0, size = 3.5, colour = ink, label = paste0("calibration found ", m$found_error_pct, "%")) +
  scale_x_date(date_breaks = "1 month", date_labels = "%b %Y") + scale_y_continuous(labels = function(v) paste0(v, "%")) +
  labs(title = "The condensate export meter reads less and less", subtitle = "Daily reading against the flow estimated from the other eleven meters", x = NULL, y = NULL) + paper
ggsave("docs/figures/meter_drift_ggplot2.png", drift, width = 8, height = 4.2, dpi = 160, bg = "white")

# ---- 2. are the stated chances honest? --------------------------------------------------------------------------
cal <- as.data.frame(story$warning$backtest$calibration); names(cal) <- c("bin", "n", "stated", "happened")
cal[c("n", "stated", "happened")] <- lapply(cal[c("n", "stated", "happened")], as.numeric)
se <- sqrt(cal$happened * (1 - cal$happened) / cal$n)
cal$low <- pmax(0, cal$happened - 1.96 * se); cal$high <- pmin(1, cal$happened + 1.96 * se)

honest <- ggplot(cal, aes(stated, happened)) +
  geom_abline(colour = soft, linetype = "dashed") +
  geom_linerange(aes(ymin = low, ymax = high), colour = blue, linewidth = 0.8) +
  geom_point(aes(size = n), colour = blue) +
  geom_text(aes(label = paste(n, "forecasts")), hjust = 0, nudge_x = 0.03, nudge_y = -0.05, size = 3.4, colour = ink) +
  scale_size_area(max_size = 7, guide = "none") +
  scale_x_continuous(labels = scales::percent, limits = c(0, 1.12), breaks = seq(0, 1, .25)) + scale_y_continuous(labels = scales::percent, limits = c(0, 1)) +
  labs(title = "When the model says 30%, does it happen 30% of the time?", subtitle = paste(story$warning$backtest$forecasts, "month-end forecasts for critical spares, with 95% intervals. The same order can appear at several month-ends."),
       x = "Stated chance of arriving in time", y = "Share that did arrive in time") + paper
ggsave("docs/figures/calibration_ggplot2.png", honest, width = 8, height = 4.6, dpi = 160, bg = "white")
cat("2 figures written\n")
