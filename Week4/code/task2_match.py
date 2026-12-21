"""Task 2: hand-written Hamming distance and mutual nearest-neighbour check A-B."""
from __future__ import annotations

import time
from typing import Any

import cv2
import numpy as np

from common import (
    FEATURES_NPZ,
    FRAME_FILES,
    FRAME_LABELS,
    PROJECT_ROOT,
    ensure_project_dirs,
    load_npz,
    read_csv,
    setup_logger,
    write_csv,
    write_json,
)
from match_core import (
    match_mutual,
    retained_indices,
    rows_for_csv,
    single_pair_record,
    summarize_result,
)
from render_utils import draw_matches, plot_texture_examples


def _central(
    record: dict[str, Any],
    width_a: int,
    height_a: int,
    width_b: int,
    height_b: int,
    margin: int,
) -> bool:
    points = [
        (record["u_a"], record["v_a"], width_a, height_a),
        (record["u_b"], record["v_b"], width_b, height_b),
        (record["u_a_reverse"], record["v_a_reverse"], width_a, height_a),
    ]
    for u, v, width, height in points:
        if not (
            margin <= int(round(u)) <= width - margin
            and margin <= int(round(v)) <= height - margin
        ):
            return False
    return True


def _select_examples(
    match: dict[str, np.ndarray],
    xy_a: np.ndarray,
    xy_b: np.ndarray,
    width_a: int,
    height_a: int,
    width_b: int,
    height_b: int,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Pick a representative kept row and the closest-looking rejected row.

    Selection is deterministic and only uses records whose three 64x64 texture
    windows are fully inside their respective frames.  For kept rows, the
    retained Hamming median is the target; for removed rows, the smallest
    forward Hamming distance is preferred because it is the most deceptive
    (appearance-wise) candidate to discuss.
    """
    keep = np.asarray(match["keep"], dtype=bool)
    candidate_i = np.flatnonzero(keep)
    rejected_i = np.flatnonzero(~keep)
    margin = 32

    def valid(records: np.ndarray, margin_value: int) -> list[dict[str, Any]]:
        result = []
        for i_value in records:
            record = single_pair_record(int(i_value), match, xy_a, xy_b)
            if _central(
                record, width_a, height_a, width_b, height_b, margin_value
            ):
                result.append(record)
        return result

    kept_candidates = valid(candidate_i, margin)
    rejected_candidates = valid(rejected_i, margin)
    if not kept_candidates or not rejected_candidates:
        margin = 16
        kept_candidates = valid(candidate_i, margin)
        rejected_candidates = valid(rejected_i, margin)
    if not kept_candidates or not rejected_candidates:
        raise RuntimeError("could not find suitable examples with in-frame texture windows")

    median_hamming = float(np.median(np.asarray(match["forward_dist"])[keep]))
    kept = min(
        kept_candidates,
        key=lambda record: (abs(record["hamming_forward"] - median_hamming), record["idx_a_forward"]),
    )
    rejected = min(
        rejected_candidates,
        key=lambda record: (record["hamming_forward"], record["idx_a_forward"]),
    )
    kept["selection_note"] = (
        "kept; retained Hamming median %.3f; picked the retained in-frame row nearest that median"
        % median_hamming
    )
    rejected["selection_note"] = (
        "removed; kept the rejected in-frame row with the smallest forward Hamming distance "
        "(most appearance-similar false candidate)"
    )
    kept["texture_window_radius_px"] = margin
    rejected["texture_window_radius_px"] = margin
    return kept, rejected


def main() -> int:
    ensure_project_dirs()
    logger = setup_logger("week4.task2", "task2_match.log")
    started = time.time()
    logger.info("Task 2 started")

    features = load_npz(FEATURES_NPZ)
    xy_a = features["xy_A"]
    xy_b = features["xy_B"]
    desc_a = features["descriptors_A"]
    desc_b = features["descriptors_B"]
    logger.info("A descriptors %s; B descriptors %s", desc_a.shape, desc_b.shape)

    # All A descriptors produce exactly one candidate row.  The only filter is
    # the bidirectional nearest-neighbour consistency test; no threshold/ratio.
    match = match_mutual(desc_a, desc_b)
    stats = summarize_result(match, xy_a, xy_b)
    idx_a, idx_b = retained_indices(match)
    logger.info(
        "A-B candidate_count=%d retained=%d excluded=%d retention=%.6f%%",
        stats["candidate_count"],
        stats["retained_count"],
        stats["excluded_count"],
        stats["retention_percent"],
    )
    logger.info(
        "A-B exact distance ties: forward rows=%d (A has >1 nearest B), "
        "reverse cols=%d (B has >1 nearest A); np.argmin resolves both to the first/smaller index",
        stats["forward_tie_rows"],
        stats["reverse_tie_cols"],
    )
    logger.info(
        "A-B retained Hamming: median=%.1f p05=%.1f p95=%.1f max=%.1f",
        stats["retained_hamming"]["p50"],
        stats["retained_hamming"]["p05"],
        stats["retained_hamming"]["p95"],
        stats["retained_hamming"]["p100"],
    )
    logger.info(
        "A-B retained displacement px: median=%.6f p05=%.6f p25=%.6f p75=%.6f p95=%.6f max=%.6f",
        stats["retained_displacement_px"]["p50"],
        stats["retained_displacement_px"]["p05"],
        stats["retained_displacement_px"]["p25"],
        stats["retained_displacement_px"]["p75"],
        stats["retained_displacement_px"]["p95"],
        stats["retained_displacement_px"]["p100"],
    )

    # Candidate dump (all A rows) and retained-only CSV (the required table).
    np.savez_compressed(
        PROJECT_ROOT / "matches" / "ab_candidates.npz",
        idx_a=np.flatnonzero(np.ones(stats["candidate_count"], dtype=bool)).astype(np.int32),
        idx_b=np.asarray(match["forward_idx"], dtype=np.int32),
        hamming=np.asarray(match["forward_dist"], dtype=np.int32),
        keep=np.asarray(match["keep"], dtype=bool),
        reverse_idx=np.asarray(match["reverse_idx"], dtype=np.int32),
        distances=np.asarray(match["distances"], dtype=np.int32),
    )
    csv_rows = rows_for_csv(
        match, xy_a, xy_b, FRAME_FILES["A"], FRAME_FILES["B"]
    )
    csv_path = PROJECT_ROOT / "matches" / "match_pairs_ab.csv"
    write_csv(csv_path, csv_rows)
    read_back = read_csv(csv_path)
    if len(read_back) != stats["retained_count"]:
        raise RuntimeError("written CSV row count differs from retained count")
    logger.info("wrote %s with %d retained rows", csv_path.relative_to(PROJECT_ROOT), len(read_back))

    image_a = cv2.imread(str(PROJECT_ROOT / FRAME_FILES["A"]), cv2.IMREAD_COLOR)
    image_b = cv2.imread(str(PROJECT_ROOT / FRAME_FILES["B"]), cv2.IMREAD_COLOR)
    if image_a is None or image_b is None:
        raise OSError("failed to load saved A/B PNGs")
    all_a = np.arange(desc_a.shape[0], dtype=np.int32)
    all_b = np.asarray(match["forward_idx"], dtype=np.int32)
    draw_matches(
        image_a,
        image_b,
        xy_a,
        xy_b,
        all_a,
        all_b,
        "A-B before mutual check: one nearest B for every A",
        (
            f"{stats['candidate_count']} candidates; ties choose lower B index; "
            "left A(frame 162), right B(frame 174); yellow wires"
        ),
        PROJECT_ROOT / "imgs" / "matches_ab_before.png",
        line_color=(60, 220, 255),
    )
    draw_matches(
        image_a,
        image_b,
        xy_a,
        xy_b,
        idx_a,
        idx_b,
        "A-B after mutual check: retained nearest-neighbour pairs",
        (
            f"{stats['retained_count']} retained / {stats['candidate_count']} candidates "
            f"({stats['retention_percent']:.3f}%); green wires; same candidate batch"
        ),
        PROJECT_ROOT / "imgs" / "matches_ab_after.png",
        line_color=(40, 225, 90),
    )
    logger.info("wrote imgs/matches_ab_before.png and imgs/matches_ab_after.png")

    kept_example, rejected_example = _select_examples(
        match,
        xy_a,
        xy_b,
        image_a.shape[1],
        image_a.shape[0],
        image_b.shape[1],
        image_b.shape[0],
    )
    logger.info(
        "kept example: A_%d -> B_%d -> A_%d (reverse), Hamming %d; selection=%s",
        kept_example["idx_a_forward"],
        kept_example["idx_b_candidate"],
        kept_example["idx_a_reverse"],
        kept_example["hamming_forward"],
        kept_example["selection_note"],
    )
    logger.info(
        "rejected example: A_%d -> B_%d -> A_%d (reverse), Hamming %d (reverse %d); selection=%s",
        rejected_example["idx_a_forward"],
        rejected_example["idx_b_candidate"],
        rejected_example["idx_a_reverse"],
        rejected_example["hamming_forward"],
        rejected_example["hamming_reverse"],
        rejected_example["selection_note"],
    )
    if kept_example["idx_a_forward"] != kept_example["idx_a_reverse"]:
        raise RuntimeError("kept example is not a mutual pair")
    if rejected_example["idx_a_forward"] == rejected_example["idx_a_reverse"]:
        raise RuntimeError("rejected example unexpectedly has a mutual reverse result")
    plot_texture_examples(
        [kept_example, rejected_example],
        {"A": image_a, "B": image_b},
        PROJECT_ROOT / "imgs" / "texture_examples.png",
    )
    logger.info("wrote imgs/texture_examples.png")

    manifest = {
        "pair": "A-B",
        "frame_a": FRAME_LABELS["A"],
        "frame_b": FRAME_LABELS["B"],
        "frame_gap": FRAME_LABELS["B"] - FRAME_LABELS["A"],
        "image_a": FRAME_FILES["A"],
        "image_b": FRAME_FILES["B"],
        "candidate_rule": "for every A index i, nearest B by Hamming distance; ties -> smaller B index",
        "retention_rule": "keep iff reverse nearest A of candidate j is exactly i",
        "distance_implementation": "uint8 XOR + 256-entry popcount lookup table over descriptors, no cv2 matcher",
        "tie_policy": "np.argmin returns the first occurrence, i.e. the smaller feature index",
        "statistics": stats,
        "csv_path": "matches/match_pairs_ab.csv",
        "candidate_dump": "matches/ab_candidates.npz",
        "examples": {
            "selection_rule": (
                "within-frame 64x64 windows; kept row closest to retained Hamming median; "
                "removed row with minimum forward Hamming"
            ),
            "kept": kept_example,
            "rejected": rejected_example,
        },
    }
    write_json(PROJECT_ROOT / "matches" / "ab_summary.json", manifest)
    write_json(
        PROJECT_ROOT / "matches" / "selected_examples_ab.json",
        manifest["examples"],
    )
    logger.info("wrote matches/ab_summary.json and matches/ab_candidates.npz")
    logger.info("Task 2 finished in %.2f s", time.time() - started)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
