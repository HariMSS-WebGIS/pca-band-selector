# -*- coding: utf-8 -*-
"""
pca_engine.py — PCA core (pure numpy, no sklearn needed).

Works with any multiband raster.  Returns:
  - explained_variance_ratio  : list[float], % per PC
  - loadings                  : list[list[float]], (n_bands x n_bands)
  - uniqueness_scores         : list[float], 0-100 per band
  - best_combinations         : dict{ n_bands: [(tuple_of_indices, score), ...] }
  - correlation_matrix        : list[list[float]]
  - n_bands, band_names, layer_name
"""

import numpy as np
from itertools import combinations


def run_pca(band_arrays):
    n_bands = len(band_arrays)
    rows, cols = band_arrays[0].shape

    # Stack → (n_pixels, n_bands)
    stacked = np.stack([b.flatten() for b in band_arrays], axis=1).astype(np.float64)
    valid_mask = ~np.any(np.isnan(stacked), axis=1)
    data = stacked[valid_mask]

    if data.shape[0] < n_bands:
        raise ValueError("Not enough valid pixels for PCA. Check for excessive NoData.")

    # Standardise
    mean = data.mean(axis=0)
    std  = data.std(axis=0)
    std[std == 0] = 1
    data_std = (data - mean) / std

    # Eigen decomposition of covariance matrix
    cov = np.cov(data_std, rowvar=False)
    eigenvalues, eigenvectors = np.linalg.eigh(cov)

    # Sort descending
    idx = np.argsort(eigenvalues)[::-1]
    eigenvalues  = eigenvalues[idx]
    eigenvectors = eigenvectors[:, idx]   # shape (n_bands, n_bands)

    # Clip negatives caused by floating-point noise
    eigenvalues = np.clip(eigenvalues, 0, None)

    total_var = eigenvalues.sum() or 1.0
    explained_variance_ratio = (eigenvalues / total_var * 100).tolist()

    # Loadings: rows = PCs, cols = bands
    loadings = eigenvectors.T   # (n_bands, n_bands)

    # Band uniqueness score: weighted sum of |loading| across PCs
    uniqueness = np.zeros(n_bands)
    for pc_i in range(n_bands):
        w = explained_variance_ratio[pc_i]
        uniqueness += np.abs(loadings[pc_i]) * w
    u_total = uniqueness.sum() or 1.0
    uniqueness_scores = (uniqueness / u_total * 100).tolist()

    # Correlation matrix
    corr_matrix = np.corrcoef(data_std, rowvar=False)

    # Score a band combination: high uniqueness, low inter-band correlation
    def combo_score(band_indices):
        u = sum(uniqueness_scores[i] for i in band_indices)
        penalty = sum(
            abs(corr_matrix[i, j]) * 10
            for i, j in combinations(band_indices, 2)
        )
        return u - penalty

    best_combinations = {}
    max_combo = min(n_bands, 4)
    for size in range(2, max_combo + 1):
        ranked = sorted(
            ((c, combo_score(c)) for c in combinations(range(n_bands), size)),
            key=lambda x: x[1], reverse=True
        )
        best_combinations[size] = ranked[:5]

    return {
        "explained_variance_ratio": explained_variance_ratio,
        "loadings":                 loadings.tolist(),
        "uniqueness_scores":        uniqueness_scores,
        "best_combinations":        best_combinations,
        "correlation_matrix":       corr_matrix.tolist(),
        "n_bands":                  n_bands,
    }
