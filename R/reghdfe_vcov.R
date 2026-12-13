# All 57 regressions in Tables.do use either one-way CR1 or vce(robust).
# fixest applies G/(G-1) * (N-1)/(N-K) for one-way clustering and N/(N-K)
# for HC1. Its default reference count (one per extra FE) need not equal
# reghdfe's pairwise count for disconnected or redundant absorbed effects.
stata_ssc <- fixest::ssc(K.adj = TRUE, K.fixef = "nonnested", G.adj = TRUE,
                         K.exact = FALSE)

# Count connected components of the bipartite graph on two absorbed effects.
# Each distinct observed pair is an edge. fixest supplies dense IDs from 1.
pair_components <- function(a, b) {
  na <- max(a)
  nb <- max(b)
  edge <- unique(a + as.double(na) * (b - 1L))
  left <- as.integer((edge - 1) %% na + 1)
  right <- as.integer((edge - 1) %/% na + na + 1)
  parent <- seq_len(na + nb)
  count <- length(parent)
  for (i in seq_along(edge)) {
    u <- left[i]
    v <- right[i]
    while (parent[u] != u) {
      parent[u] <- parent[parent[u]]
      u <- parent[u]
    }
    while (parent[v] != v) {
      parent[v] <- parent[parent[v]]
      v <- parent[v]
    }
    if (u != v) {
      parent[v] <- u
      count <- count - 1L
      if (count == 1L) break
    }
  }
  count
}

reghdfe_se <- function(m, cluster) {
  ids <- m$fixef_id
  nested <- rep(FALSE, length(ids))
  if (!is.null(cluster)) {
    stopifnot(length(cluster) == nobs(m))
    nested <- vapply(ids, function(id) {
      # A fixed-effect level identifies a single cluster on the fitted sample.
      first <- match(seq_len(max(id)), id)
      all(cluster == cluster[first[id]])
    }, logical(1))
  }
  ids <- ids[!nested]
  # reghdfe's default pairwise DoF algorithm: for each nonnested effect,
  # subtract its largest number of components with any preceding nonnested
  # effect. With any nested FE, retain one intercept in the CR1 adjustment,
  # and treat one intercept in each remaining effect as already accounted for.
  k <- length(coef(m)) + as.integer(any(nested))
  for (i in seq_along(ids)) {
    refs <- as.integer(any(nested))
    for (j in seq_len(i - 1L)) refs <- max(refs, pair_components(ids[[j]], ids[[i]]))
    k <- k + max(ids[[i]]) - refs
  }
  cov <- m$cov.scaled
  fixest_k <- attr(cov, "df.K", exact = TRUE)
  n <- nobs(m)
  stopifnot(length(fixest_k) == 1L, k < n)
  # Replace only the denominator's approximate parameter count. The sandwich
  # meat, N numerator and (if clustered) G adjustment all come from fixest.
  sqrt(diag(cov) * (n - fixest_k) / (n - k))
}
