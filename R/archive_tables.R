# Parse esttab by row label and physical cell position, including interior and
# trailing blank cells. Column titles are not identifiers (Tables.do 918-924).
archive_table <- function(path, n_models) {
  lines <- readLines(path, warn = FALSE)
  cells <- function(line) {
    fields <- strsplit(line, "&", fixed = TRUE)[[1]]
    trimws(sub("\\\\\\\\$", "", trimws(fields[-1L])))
  }
  obs_line <- grep("^Observations\\s*&", lines)
  stopifnot(length(obs_line) == 1L)
  obs <- cells(lines[obs_line])
  stopifnot(length(obs) == n_models, all(grepl("^[0-9]+$", obs)))
  term_lines <- grep("^(Interaction\\s*&|interhetero)", lines)
  rows <- lapply(term_lines, function(i) {
    term <- trimws(sub("&.*", "", lines[i]))
    term <- if (term == "Interaction") "inter" else gsub("\\_", "_", term, fixed = TRUE)
    est <- trimws(sub("\\\\sym\\{\\*+\\}$", "", cells(lines[i])))
    se <- cells(lines[i + 1L])
    stopifnot(length(est) == n_models, length(se) == n_models, all((est == "") == (se == "")))
    column <- which(nzchar(est))
    stopifnot(all(grepl("^-?[0-9]+\\.[0-9]{4}$", est[column])),
              all(grepl("^\\([0-9]+\\.[0-9]{4}\\)$", se[column])))
    data.frame(table = tools::file_path_sans_ext(basename(path)), column, term,
               archive_estimate = est[column], archive_std_error = gsub("[()]", "", se[column]),
               archive_nobs = as.integer(obs[column]))
  })
  do.call(rbind, rows)
}

compare_archive <- function(estimates, directory) {
  sizes <- c(main_day_absolute = 4, main_day = 7, Berlin_air = 3, traffic_berlin = 3,
             statidinter = 3, clusterstation = 7, clusterstationyear = 7, heterogeneity = 9,
             heterogeneity_inter = 5, main_pollutant = 6, dropobs = 3)
  archive <- do.call(rbind, lapply(names(sizes), function(table) {
    archive_table(file.path(directory, paste0(table, ".tex")), sizes[[table]])
  }))
  key <- function(x) paste(x$table, x$column, x$term, sep = "/")
  fit_key <- key(estimates)
  tex_key <- key(archive)
  stopifnot(nrow(estimates) == 62L, !anyDuplicated(fit_key), !anyDuplicated(tex_key),
            setequal(fit_key, tex_key))
  d <- cbind(estimates, archive[match(fit_key, tex_key), c("archive_estimate", "archive_std_error", "archive_nobs")])
  d$estimate_matches <- sprintf("%.4f", d$estimate) == d$archive_estimate
  d$std_error_matches <- sprintf("%.4f", d$std_error) == d$archive_std_error
  d$nobs_matches <- d$nobs == d$archive_nobs
  d$matches_archive <- with(d, estimate_matches & std_error_matches & nobs_matches)
  d
}

write_results <- function(d, path) {
  # 17 significant digits round-trip IEEE doubles; write.csv otherwise
  # serializes numeric columns with fewer digits. Keep archive strings as printed.
  for (nm in c("estimate", "std_error")) d[[nm]] <- sprintf("%.17g", d[[nm]])
  write.table(d, path, sep = ",", row.names = FALSE, quote = FALSE, na = "NA")
}
