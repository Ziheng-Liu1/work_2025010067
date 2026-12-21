"""Reproduce the nearest-neighbour tie-policy adjustment recorded in the report.

The initial pilot used np.argsort(..., kind="quicksort")[0].  NumPy does not
promise that an unstable sort returns the lower feature number for equal
distances.  The task book requires lower index.  This script recomputes both
policies from the final stored descriptors and writes before/after evidence;
the pilot results are never used in the submitted CSVs.
"""
from __future__ import annotations

import time
from typing import Any

import numpy as np

from common import FEATURES_NPZ, PROJECT_ROOT, load_npz, setup_logger, write_json
from match_core import hamming_matrix, nearest_with_lower_index


def _policy_stats(dist: np.ndarray, xy_a: np.ndarray, xy_b: np.ndarray, policy: str) -> dict[str, Any]:
    if policy == "pilot_argsort_quicksort":
        forward = np.argsort(dist, axis=1, kind="quicksort")[:, 0].astype(np.int32)
        reverse = np.argsort(dist, axis=0, kind="quicksort")[0, :].astype(np.int32)
    else:
        forward = nearest_with_lower_index(dist, axis=1)
        reverse = nearest_with_lower_index(dist, axis=0)
    keep = reverse[forward] == np.arange(dist.shape[0], dtype=np.int32)
    displacement = np.hypot(
        xy_b[forward[keep], 0].astype(np.float64) - xy_a[keep, 0].astype(np.float64),
        xy_b[forward[keep], 1].astype(np.float64) - xy_a[keep, 1].astype(np.float64),
    )
    return {
        "forward_idx": forward,
        "reverse_idx": reverse,
        "keep": keep,
        "retained_count": int(keep.sum()),
        "retention_rate": float(keep.mean()),
        "median_displacement_px": float(np.median(displacement)),
    }


def _first_tie_example(
    dist: np.ndarray,
    forward: np.ndarray,
    reverse: np.ndarray,
    second_label: str,
) -> dict[str, Any] | None:
    distances_forward = dist[np.arange(dist.shape[0]), forward]
    tied_rows = np.flatnonzero((dist == distances_forward[:, None]).sum(axis=1) > 1)
    for i_value in tied_rows:
        i = int(i_value)
        pilot_pick = int(np.argsort(dist[i], kind="quicksort")[0])
        if pilot_pick == int(forward[i]):
            continue
        minimum = int(dist[i].min())
        indices = np.flatnonzero(dist[i] == minimum)
        return {
            "direction": f"A->{second_label}",
            "query_idx": i,
            "min_distance": minimum,
            "all_minimizing_indices": [int(value) for value in indices],
            "pilot_pick": pilot_pick,
            "final_pick": int(forward[i]),
        }
    distances_reverse = dist[reverse, np.arange(dist.shape[1])]
    tied_columns = np.flatnonzero((dist == distances_reverse[None, :]).sum(axis=0) > 1)
    for j_value in tied_columns:
        j = int(j_value)
        pilot_pick = int(np.argsort(dist[:, j], kind="quicksort")[0])
        if pilot_pick == int(reverse[j]):
            continue
        minimum = int(dist[:, j].min())
        indices = np.flatnonzero(dist[:, j] == minimum)
        return {
            "direction": f"{second_label}->A",
            "query_idx": j,
            "min_distance": minimum,
            "all_minimizing_indices": [int(value) for value in indices],
            "pilot_pick": pilot_pick,
            "final_pick": int(reverse[j]),
        }
    return None


def main() -> int:
    logger = setup_logger("week4.tie_audit", "tie_adjustment.log")
    started = time.time()
    logger.info("Nearest-neighbour tie-policy audit (pilot vs final) started")
    features = load_npz(FEATURES_NPZ)
    results: dict[str, Any] = {
        "adjustment": "nearest-neighbour tie policy",
        "pilot_rule": "np.argsort(..., kind='quicksort')[0], unstable w.r.t. equal distances",
        "final_rule": "np.argmin, first occurrence = smaller feature index for equal minimum distances",
        "reason": (
            "The task book requires equal distances to choose the smaller feature number. "
            "The initial quicksort-based pilot did not guarantee this rule; argmin does. "
            "Pilot rows were not used in the submitted CSV files."
        ),
        "pairs": {},
    }
    for pair, label_b in (("A-B", "B"), ("A-C", "C")):
        desc_a = features["descriptors_A"]
        desc_b = features[f"descriptors_{label_b}"]
        xy_a = features["xy_A"]
        xy_b = features[f"xy_{label_b}"]
        dist = hamming_matrix(desc_a, desc_b)
        pilot = _policy_stats(dist, xy_a, xy_b, "pilot_argsort_quicksort")
        final = _policy_stats(dist, xy_a, xy_b, "final_argmin_lower_index")
        forward_diff = np.count_nonzero(pilot["forward_idx"] != final["forward_idx"])
        reverse_diff = np.count_nonzero(pilot["reverse_idx"] != final["reverse_idx"])
        changed = pilot["keep"] != final["keep"]
        added = int(np.sum(final["keep"] & ~pilot["keep"]))
        removed = int(np.sum(pilot["keep"] & ~final["keep"]))
        tied_rows = int(
            np.sum(
                (
                    dist
                    == dist[np.arange(dist.shape[0]), final["forward_idx"]][:, None]
                ).sum(axis=1)
                > 1
            )
        )
        tied_cols = int(
            np.sum(
                (
                    dist
                    == dist[final["reverse_idx"], np.arange(dist.shape[1])][None, :]
                ).sum(axis=0)
                > 1
            )
        )
        pair_result = {
            "candidate_count": int(dist.shape[0]),
            "distance_tie_rows_A_to_second": tied_rows,
            "distance_tie_cols_second_to_A": tied_cols,
            "pilot": {
                "retained_count": pilot["retained_count"],
                "retention_rate": pilot["retention_rate"],
                "median_displacement_px": pilot["median_displacement_px"],
            },
            "final": {
                "retained_count": final["retained_count"],
                "retention_rate": final["retention_rate"],
                "median_displacement_px": final["median_displacement_px"],
            },
            "retained_count_delta_final_minus_pilot": final["retained_count"] - pilot["retained_count"],
            "forward_nearest_index_differences": int(forward_diff),
            "reverse_nearest_index_differences": int(reverse_diff),
            "retained_status_changed_rows": int(changed.sum()),
            "retained_status_added_by_fix": added,
            "retained_status_removed_by_fix": removed,
            "first_tie_example": _first_tie_example(
                dist, final["forward_idx"], final["reverse_idx"], label_b
            ),
        }
        results["pairs"][pair] = pair_result
        logger.info(
            "%s: pilot retained=%d (%.6f%%), final retained=%d (%.6f%%), delta=%+d; "
            "forward ids changed=%d, reverse ids changed=%d, retain flags changed=%d (+%d/-%d)",
            pair,
            pilot["retained_count"],
            100.0 * pilot["retention_rate"],
            final["retained_count"],
            100.0 * final["retention_rate"],
            pair_result["retained_count_delta_final_minus_pilot"],
            forward_diff,
            reverse_diff,
            int(changed.sum()),
            added,
            removed,
        )
        logger.info(
            "%s: tie rows=%d, tie cols=%d; pilot median=%.6f px, final median=%.6f px",
            pair,
            tied_rows,
            tied_cols,
            pilot["median_displacement_px"],
            final["median_displacement_px"],
        )
        example = pair_result["first_tie_example"]
        if example is not None:
            logger.info("%s first tie example: %s", pair, example)
    write_json(PROJECT_ROOT / "logs" / "tie_adjustment.json", results)
    logger.info("wrote logs/tie_adjustment.json")
    logger.info("Tie-policy audit finished in %.2f s", time.time() - started)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
