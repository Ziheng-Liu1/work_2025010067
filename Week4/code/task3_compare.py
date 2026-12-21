"""Task 3: compare A-B (12 frames) with A-C (37 frames), write the second CSV."""
from __future__ import annotations

import json
import time
from typing import Any

import cv2
import numpy as np

from common import (
    FEATURES_NPZ,
    FRAME_FILES,
    FRAME_LABELS,
    FRAMES_JSON,
    PROJECT_ROOT,
    ensure_project_dirs,
    load_npz,
    setup_logger,
    write_csv,
    write_json,
)
from match_core import (
    displacement_vectors,
    match_mutual,
    retained_indices,
    rows_for_csv,
    summarize_result,
)
from render_utils import draw_matches, plot_displacement_distribution


def _timing(manifest: dict[str, Any], label_a: str, label_b: str) -> dict[str, Any]:
    frames = {frame["label"]: frame for frame in manifest["frames"]}
    start = frames[label_a]
    end = frames[label_b]
    delta_ns = int(end["timestamp_ns"]) - int(start["timestamp_ns"])
    return {
        "timestamp_a_ns": int(start["timestamp_ns"]),
        "timestamp_b_ns": int(end["timestamp_ns"]),
        "delta_ns": delta_ns,
        "delta_seconds": delta_ns / 1_000_000_000,
        "timestamp_a_asia_shanghai": start["timestamp_asia_shanghai"],
        "timestamp_b_asia_shanghai": end["timestamp_asia_shanghai"],
    }


def _table_row(pair: str, summary: dict[str, Any], timing: dict[str, Any]) -> dict[str, Any]:
    stats = summary["statistics"]
    return {
        "pair": pair,
        "frame_gap": int(summary["frame_gap"]),
        "timestamp_delta_seconds": timing["delta_seconds"],
        "candidates": int(stats["candidate_count"]),
        "retained": int(stats["retained_count"]),
        "excluded": int(stats["excluded_count"]),
        "retention_rate": float(stats["retention_rate"]),
        "retention_percent": float(stats["retention_percent"]),
        "median_displacement_px": float(stats["retained_displacement_px"]["p50"]),
        "p25_displacement_px": float(stats["retained_displacement_px"]["p25"]),
        "p75_displacement_px": float(stats["retained_displacement_px"]["p75"]),
        "p95_displacement_px": float(stats["retained_displacement_px"]["p95"]),
        "median_retained_hamming": float(stats["retained_hamming"]["p50"]),
    }


def main() -> int:
    ensure_project_dirs()
    logger = setup_logger("week4.task3", "task3_compare.log")
    started = time.time()
    logger.info("Task 3 started")

    with FRAMES_JSON.open("r", encoding="utf-8") as stream:
        manifest = json.load(stream)
    with (PROJECT_ROOT / "matches" / "ab_summary.json").open(
        "r", encoding="utf-8"
    ) as stream:
        summary_ab = json.load(stream)
    features = load_npz(FEATURES_NPZ)
    xy_a = features["xy_A"]
    xy_c = features["xy_C"]
    desc_a = features["descriptors_A"]
    desc_c = features["descriptors_C"]

    # A is exactly the same stored array used by Task 2; only the second frame
    # and its graph changes from B to C.  No resize or parameter change occurs.
    match_ac = match_mutual(desc_a, desc_c)
    stats_ac = summarize_result(match_ac, xy_a, xy_c)
    idx_a, idx_c = retained_indices(match_ac)
    logger.info(
        "A-C candidate_count=%d retained=%d excluded=%d retention=%.6f%%",
        stats_ac["candidate_count"],
        stats_ac["retained_count"],
        stats_ac["excluded_count"],
        stats_ac["retention_percent"],
    )
    logger.info(
        "A-C exact distance ties: forward rows=%d, reverse cols=%d",
        stats_ac["forward_tie_rows"],
        stats_ac["reverse_tie_cols"],
    )
    logger.info(
        "A-C retained Hamming: median=%.1f p05=%.1f p95=%.1f max=%.1f",
        stats_ac["retained_hamming"]["p50"],
        stats_ac["retained_hamming"]["p05"],
        stats_ac["retained_hamming"]["p95"],
        stats_ac["retained_hamming"]["p100"],
    )
    logger.info(
        "A-C retained displacement px: median=%.6f p05=%.6f p25=%.6f p75=%.6f p95=%.6f max=%.6f",
        stats_ac["retained_displacement_px"]["p50"],
        stats_ac["retained_displacement_px"]["p05"],
        stats_ac["retained_displacement_px"]["p25"],
        stats_ac["retained_displacement_px"]["p75"],
        stats_ac["retained_displacement_px"]["p95"],
        stats_ac["retained_displacement_px"]["p100"],
    )

    np.savez_compressed(
        PROJECT_ROOT / "matches" / "ac_candidates.npz",
        idx_a=np.arange(desc_a.shape[0], dtype=np.int32),
        idx_b=np.asarray(match_ac["forward_idx"], dtype=np.int32),
        hamming=np.asarray(match_ac["forward_dist"], dtype=np.int32),
        keep=np.asarray(match_ac["keep"], dtype=bool),
        reverse_idx=np.asarray(match_ac["reverse_idx"], dtype=np.int32),
        distances=np.asarray(match_ac["distances"], dtype=np.int32),
    )
    csv_path = PROJECT_ROOT / "matches" / "match_pairs.csv"
    rows = rows_for_csv(
        match_ac, xy_a, xy_c, FRAME_FILES["A"], FRAME_FILES["C"]
    )
    write_csv(csv_path, rows)
    logger.info("wrote %s with %d retained rows", csv_path.relative_to(PROJECT_ROOT), len(rows))

    image_a = cv2.imread(str(PROJECT_ROOT / FRAME_FILES["A"]), cv2.IMREAD_COLOR)
    image_c = cv2.imread(str(PROJECT_ROOT / FRAME_FILES["C"]), cv2.IMREAD_COLOR)
    if image_a is None or image_c is None:
        raise OSError("failed to load saved A/C PNGs")
    draw_matches(
        image_a,
        image_c,
        xy_a,
        xy_c,
        idx_a,
        idx_c,
        "A-C after mutual check: retained nearest-neighbour pairs",
        (
            f"{stats_ac['retained_count']} retained / {stats_ac['candidate_count']} candidates "
            f"({stats_ac['retention_percent']:.3f}%); left A(frame 162), right C(frame 199); green wires"
        ),
        PROJECT_ROOT / "imgs" / "matches_ac.png",
        line_color=(40, 225, 90),
    )
    logger.info("wrote imgs/matches_ac.png")

    # Displacements are always computed in each original 640x480 frame.  The
    # side-by-side canvas offset used for the figure never enters this array.
    ab_dump = np.load(PROJECT_ROOT / "matches" / "ab_candidates.npz", allow_pickle=False)
    ab_keep = np.asarray(ab_dump["keep"], dtype=bool)
    ab_idx_a = np.flatnonzero(ab_keep).astype(np.int32)
    ab_idx_b = np.asarray(ab_dump["idx_b"], dtype=np.int32)[ab_keep]
    _, _, displacement_ab = displacement_vectors(
        xy_a, features["xy_B"], ab_idx_a, ab_idx_b
    )
    _, _, displacement_ac = displacement_vectors(xy_a, xy_c, idx_a, idx_c)
    plot_displacement_distribution(
        displacement_ab,
        displacement_ac,
        summary_ab["statistics"],
        stats_ac,
        PROJECT_ROOT / "imgs" / "displacement_distribution.png",
    )
    logger.info("wrote imgs/displacement_distribution.png")

    timing_ab = _timing(manifest, "A", "B")
    timing_ac = _timing(manifest, "A", "C")
    table = [
        _table_row("A-B", summary_ab, timing_ab),
        {
            **_table_row(
                "A-C",
                {
                    "frame_gap": FRAME_LABELS["C"] - FRAME_LABELS["A"],
                    "statistics": stats_ac,
                },
                timing_ac,
            )
        },
    ]
    preferred = (
        "A-B"
        if table[0]["retention_rate"] > table[1]["retention_rate"]
        and table[0]["median_displacement_px"] < table[1]["median_displacement_px"]
        else "A-C"
    )
    reason = (
        f"{preferred}: shorter temporal gap, higher retention and smaller median displacement "
        f"({table[0]['retention_percent']:.3f}% vs {table[1]['retention_percent']:.3f}%; "
        f"{table[0]['median_displacement_px']:.3f} px vs {table[1]['median_displacement_px']:.3f} px). "
        "The shorter-gap pair is the safer first correspondence set to inspect/geometrically verify."
    )
    comparison = {
        "fixed_frame": {
            "label": "A",
            "frame_index": FRAME_LABELS["A"],
            "descriptors": "same features/orb_features.npz array, no re-extraction",
        },
        "extraction": {
            "nfeatures": 1000,
            "WTA_K": 2,
            "other_parameters": "defaults",
            "frame_dimensions": "640x480, no resize",
        },
        "timing": {"A-B": timing_ab, "A-C": timing_ac},
        "comparison_table": table,
        "preferred_first": preferred,
        "reason": reason,
        "note": (
            "Retention rate = retained / candidates. Displacement is sqrt((u2-u1)^2+(v2-v1)^2) "
            "of retained pairs in original image coordinates, without the collage gap."
        ),
        "A-C_ties": {
            "forward_tie_rows": stats_ac["forward_tie_rows"],
            "reverse_tie_cols": stats_ac["reverse_tie_cols"],
        },
    }
    write_json(PROJECT_ROOT / "matches" / "comparison.json", comparison)
    write_json(
        PROJECT_ROOT / "matches" / "ac_summary.json",
        {
            "pair": "A-C",
            "frame_a": FRAME_LABELS["A"],
            "frame_b": FRAME_LABELS["C"],
            "frame_gap": FRAME_LABELS["C"] - FRAME_LABELS["A"],
            "image_a": FRAME_FILES["A"],
            "image_b": FRAME_FILES["C"],
            "candidate_rule": "for every A index i, nearest C by Hamming distance; ties -> smaller C index",
            "retention_rule": "keep iff reverse nearest A of candidate j is exactly i",
            "statistics": stats_ac,
            "csv_path": "matches/match_pairs.csv",
            "candidate_dump": "matches/ac_candidates.npz",
        },
    )
    logger.info("wrote matches/ac_summary.json and matches/comparison.json")
    logger.info("comparison table: %s", json.dumps(table, ensure_ascii=False))
    logger.info("preferred first pair: %s; %s", preferred, reason)
    logger.info("Task 3 finished in %.2f s", time.time() - started)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
