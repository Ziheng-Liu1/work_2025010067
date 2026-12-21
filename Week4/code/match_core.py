"""Hand-written Hamming distance, nearest-neighbour search and mutual check.

No OpenCV matcher (BFMatcher/FlannBasedMatcher) is used in this module.  A
byte-wise popcount lookup table turns NumPy's XOR of two uint8 descriptor sets
into the Hamming distance in bits.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

import numpy as np

POPCOUNT_TABLE = np.array([int(value).bit_count() for value in range(256)], dtype=np.uint8)


def _check_descriptors(desc: np.ndarray, name: str) -> None:
    if desc.ndim != 2 or desc.dtype != np.uint8:
        raise ValueError(f"{name} must be a 2-D uint8 array, got {desc.shape} {desc.dtype}")
    if desc.shape[1] != 32:
        raise ValueError(f"{name} must contain 32-byte ORB descriptors, got {desc.shape[1]}")
    if desc.shape[0] == 0:
        raise ValueError(f"{name} contains no descriptors")


def hamming_matrix(desc_a: np.ndarray, desc_b: np.ndarray) -> np.ndarray:
    """Return the full A x B Hamming distance matrix in bits (int32)."""
    _check_descriptors(desc_a, "desc_a")
    _check_descriptors(desc_b, "desc_b")
    xor_bytes = np.bitwise_xor(desc_a[:, None, :], desc_b[None, :, :])
    return POPCOUNT_TABLE[xor_bytes].sum(axis=2, dtype=np.int32)


def hamming_pair_independent(desc_a: np.ndarray, desc_b: np.ndarray) -> int:
    """Independent cross-check: XOR the two 256-bit integers and count set bits.

    This deliberately avoids the byte lookup table and the 3-D NumPy product in
    :func:`hamming_matrix`, so it is a useful independent check for selected
    rows in the report.
    """
    a = int.from_bytes(np.ascontiguousarray(desc_a).tobytes(), "big")
    b = int.from_bytes(np.ascontiguousarray(desc_b).tobytes(), "big")
    return (a ^ b).bit_count()


def nearest_with_lower_index(dist: np.ndarray, axis: int) -> np.ndarray:
    """Find the nearest descriptor, resolving distance ties to the smaller index.

    ``np.argmin`` documents that it returns the index of the first occurrence of
    the minimum.  For both a row (A -> B) and a column (B -> A), that first
    occurrence is the smallest feature number.  The assignment explicitly asks
    for this tie policy; using argsort/argpartition here would not guarantee it.
    """
    return np.argmin(dist, axis=axis).astype(np.int32)


def match_mutual(desc_a: np.ndarray, desc_b: np.ndarray) -> dict[str, np.ndarray]:
    """One candidate per A feature and a bidirectional nearest-neighbour check.

    Returns arrays for A (forward candidate) and B (reverse candidate), the
    distance matrix, and the retained mask.  Candidate count is always the
    number of A descriptors; no ratio test or distance threshold is applied.
    """
    dist = hamming_matrix(desc_a, desc_b)
    count_a, count_b = int(desc_a.shape[0]), int(desc_b.shape[0])

    forward_idx = nearest_with_lower_index(dist, axis=1)
    reverse_idx = nearest_with_lower_index(dist, axis=0)
    row_numbers = np.arange(count_a, dtype=np.int32)
    col_numbers = np.arange(count_b, dtype=np.int32)
    forward_dist = dist[row_numbers, forward_idx]
    reverse_dist = dist[reverse_idx, col_numbers]
    keep = reverse_idx[forward_idx] == row_numbers

    forward_ties = np.sum((dist == forward_dist[:, None]).sum(axis=1) > 1)
    reverse_ties = np.sum((dist == reverse_dist[None, :]).sum(axis=0) > 1)

    return {
        "distances": dist,
        "forward_idx": forward_idx,
        "forward_dist": forward_dist,
        "reverse_idx": reverse_idx,
        "reverse_dist": reverse_dist,
        "keep": keep,
        "forward_tie_rows": np.array(forward_ties, dtype=np.int64),
        "reverse_tie_cols": np.array(reverse_ties, dtype=np.int64),
    }


def retained_indices(match: Mapping[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    keep = np.asarray(match["keep"], dtype=bool)
    idx_a = np.flatnonzero(keep).astype(np.int32)
    idx_b = np.asarray(match["forward_idx"], dtype=np.int32)[idx_a]
    return idx_a, idx_b


def displacement_vectors(
    xy_a: np.ndarray, xy_b: np.ndarray, idx_a: np.ndarray, idx_b: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Per-match (du, dv, Euclidean length) in the ORIGINAL image coordinate axes.

    Both keypoint coordinate arrays are the native, un-resized frame coordinates.
    No canvas, side-by-side offset or annotation coordinate enters this function.
    """
    points_a = np.asarray(xy_a, dtype=np.float64)[idx_a]
    points_b = np.asarray(xy_b, dtype=np.float64)[idx_b]
    delta = points_b - points_a
    du, dv = delta[:, 0], delta[:, 1]
    length = np.hypot(du, dv)
    return du, dv, length


def quantiles(values: np.ndarray) -> dict[str, float]:
    values = np.asarray(values, dtype=np.float64)
    if values.size == 0:
        raise ValueError("cannot summarize an empty array")
    percentages = [0, 5, 10, 25, 50, 75, 90, 95, 99, 100]
    numbers = np.percentile(values, percentages)
    result = {f"p{percent:02d}": float(number) for percent, number in zip(percentages, numbers)}
    result["mean"] = float(np.mean(values))
    result["std"] = float(np.std(values, ddof=0))
    return result


def summarize_result(
    match: Mapping[str, np.ndarray],
    xy_a: np.ndarray,
    xy_b: np.ndarray,
) -> dict[str, Any]:
    """Counts, retention, Hamming statistics and retained-point displacement."""
    keep = np.asarray(match["keep"], dtype=bool)
    candidate_count = int(keep.size)
    retained_count = int(keep.sum())
    idx_a, idx_b = retained_indices(match)
    _, _, displacement = displacement_vectors(xy_a, xy_b, idx_a, idx_b)
    retained_hamming = np.asarray(match["forward_dist"], dtype=np.int64)[keep]
    candidate_hamming = np.asarray(match["forward_dist"], dtype=np.int64)

    return {
        "candidate_count": candidate_count,
        "retained_count": retained_count,
        "excluded_count": candidate_count - retained_count,
        "retention_rate": float(retained_count / candidate_count),
        "retention_percent": float(100.0 * retained_count / candidate_count),
        "forward_tie_rows": int(np.asarray(match["forward_tie_rows"]).item()),
        "reverse_tie_cols": int(np.asarray(match["reverse_tie_cols"]).item()),
        "retained_hamming": quantiles(retained_hamming),
        "candidate_hamming": quantiles(candidate_hamming),
        "retained_displacement_px": quantiles(displacement),
        "displacement_outliers": {
            "zero_px": int(np.sum(displacement == 0)),
            "greater_than_50_px": int(np.sum(displacement > 50)),
            "greater_than_100_px": int(np.sum(displacement > 100)),
            "greater_than_300_px": int(np.sum(displacement > 300)),
        },
    }


def rows_for_csv(
    match: Mapping[str, np.ndarray],
    xy_a: np.ndarray,
    xy_b: np.ndarray,
    image_a: str,
    image_b: str,
) -> list[dict[str, Any]]:
    """Build retained-only rows using the task's exact nine columns."""
    idx_a, idx_b = retained_indices(match)
    lines: list[dict[str, Any]] = []
    for i, j in zip(idx_a, idx_b):
        lines.append(
            {
                "image_a": image_a,
                "image_b": image_b,
                "idx_a": int(i),
                "idx_b": int(j),
                "u_a": f"{float(xy_a[i, 0]):.6f}",
                "v_a": f"{float(xy_a[i, 1]):.6f}",
                "u_b": f"{float(xy_b[j, 0]):.6f}",
                "v_b": f"{float(xy_b[j, 1]):.6f}",
                "hamming": int(np.asarray(match["forward_dist"])[i]),
            }
        )
    return lines


def single_pair_record(
    i: int,
    match: Mapping[str, np.ndarray],
    xy_a: np.ndarray,
    xy_b: np.ndarray,
) -> dict[str, Any]:
    """Describe A_i -> B_j and B_j -> A_i' for a kept or removed record."""
    j = int(np.asarray(match["forward_idx"])[i])
    reverse_i = int(np.asarray(match["reverse_idx"])[j])
    return {
        "idx_a_forward": int(i),
        "idx_b_candidate": j,
        "idx_a_reverse": reverse_i,
        "is_mutual": bool(reverse_i == int(i)),
        "u_a": float(xy_a[i, 0]),
        "v_a": float(xy_a[i, 1]),
        "u_b": float(xy_b[j, 0]),
        "v_b": float(xy_b[j, 1]),
        "u_a_reverse": float(xy_a[reverse_i, 0]),
        "v_a_reverse": float(xy_a[reverse_i, 1]),
        "hamming_forward": int(np.asarray(match["forward_dist"])[i]),
        "hamming_reverse": int(np.asarray(match["reverse_dist"])[j]),
        "hamming_second_best_a_to_b": int(
            np.partition(np.asarray(match["distances"])[i], 1)[1]
        ),
    }


def tie_audit_from_match(
    dist: np.ndarray,
    forward_idx: np.ndarray,
    reverse_idx: np.ndarray,
) -> dict[str, Any]:
    """Count exact-distance ties and compare the explicitly required tie policy."""
    f = np.asarray(forward_idx, dtype=np.int32)
    r = np.asarray(reverse_idx, dtype=np.int32)
    row_numbers = np.arange(dist.shape[0], dtype=np.int32)
    col_numbers = np.arange(dist.shape[1], dtype=np.int32)
    fd = dist[row_numbers, f]
    rd = dist[r, col_numbers]
    keep = r[f] == row_numbers
    return {
        "forward_tie_rows": int(np.sum((dist == fd[:, None]).sum(axis=1) > 1)),
        "reverse_tie_cols": int(np.sum((dist == rd[None, :]).sum(axis=0) > 1)),
        "retained_count": int(keep.sum()),
        "retention_rate": float(keep.mean()),
        "forward_dist_median": float(np.median(fd)),
        "retained_dist_median": float(np.median(fd[keep])) if keep.any() else None,
    }
