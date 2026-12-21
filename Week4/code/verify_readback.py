"""Read back both match tables and independently re-check pixels and distances."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from common import (
    BAG_AUDIT_JSON,
    CalibrationMissingError,
    CSV_FIELDS,
    FEATURES_NPZ,
    FRAMES_JSON,
    PROJECT_ROOT,
    load_npz,
    pair_info_by_stamp,
    read_csv,
    setup_logger,
    write_json,
)
from match_core import hamming_pair_independent, nearest_with_lower_index


def _independent_nearest(
    query: np.ndarray, database: np.ndarray
) -> tuple[int, int]:
    """Exhaustive Python-integer nearest neighbour (ties -> lower index)."""
    query_int = int.from_bytes(np.ascontiguousarray(query).tobytes(), "big")
    best_distance = 257
    best_index = -1
    for index, row in enumerate(database):
        candidate = int.from_bytes(np.ascontiguousarray(row).tobytes(), "big")
        distance = (query_int ^ candidate).bit_count()
        if distance < best_distance:
            best_distance = distance
            best_index = index
    if best_index < 0:
        raise RuntimeError("empty database")
    return best_index, best_distance


def _read_header(path: Path) -> str:
    with path.open("r", encoding="utf-8", newline="") as stream:
        return stream.readline().rstrip("\r\n")


def _pixel_bgr(image: np.ndarray, u: float, v: float) -> tuple[list[int], int, int]:
    x, y = int(round(u)), int(round(v))
    height, width = image.shape[:2]
    if not (0 <= x < width and 0 <= y < height):
        raise RuntimeError(f"pixel ({x}, {y}) outside {width}x{height}")
    pixel = image[y, x]
    return [int(value) for value in pixel.tolist()], x, y


def _verify_pair(
    pair_name: str,
    csv_path: Path,
    candidate_path: Path,
    label_a: str,
    label_b: str,
    frame_a: int,
    frame_b: int,
    features: dict[str, np.ndarray],
) -> dict[str, Any]:
    logger = logging.getLogger("week4.verify")
    rows = read_csv(csv_path)
    header = _read_header(csv_path)
    expected_header = ",".join(CSV_FIELDS)
    if header != expected_header:
        raise AssertionError(f"unexpected CSV header in {csv_path}: {header!r}")
    if not rows:
        raise AssertionError(f"{csv_path} has no retained rows")

    xy_a = features[f"xy_{label_a}"]
    xy_b = features[f"xy_{label_b}"]
    desc_a = features[f"descriptors_{label_a}"]
    desc_b = features[f"descriptors_{label_b}"]
    image_a_path = PROJECT_ROOT / f"frames/{frame_a:06d}.png"
    image_b_path = PROJECT_ROOT / f"frames/{frame_b:06d}.png"
    image_a = cv2.imread(str(image_a_path), cv2.IMREAD_COLOR)
    image_b = cv2.imread(str(image_b_path), cv2.IMREAD_COLOR)
    if image_a is None or image_b is None:
        raise OSError("could not reload saved frame PNGs")
    if image_a.shape[1] != 640 or image_a.shape[0] != 480:
        raise AssertionError("saved frame is not the original 640x480 image")

    candidate = np.load(candidate_path, allow_pickle=False)
    idx_forward = candidate["idx_b"]
    keep = candidate["keep"]
    reverse_idx = candidate["reverse_idx"]
    hamming_dump = candidate["hamming"]
    candidate_count = int(idx_forward.size)
    seen_a: set[int] = set()
    seen_b: set[int] = set()
    checked = 0
    for row in rows:
        i = int(row["idx_a"])
        j = int(row["idx_b"])
        if not (0 <= i < len(desc_a) and 0 <= j < len(desc_b)):
            raise AssertionError(f"{pair_name}: index out of range i={i} j={j}")
        if i in seen_a or j in seen_b:
            raise AssertionError(f"{pair_name}: duplicate retained index i={i} j={j}")
        seen_a.add(i)
        seen_b.add(j)
        if not bool(keep[i]) or int(idx_forward[i]) != j or int(reverse_idx[j]) != i:
            raise AssertionError(f"{pair_name}: row i={i} j={j} is not mutual")
        if int(hamming_dump[i]) != int(row["hamming"]):
            raise AssertionError(f"{pair_name}: dump/CSV Hamming mismatch at i={i}")
        if row["image_a"] != f"frames/{frame_a:06d}.png" or row["image_b"] != f"frames/{frame_b:06d}.png":
            raise AssertionError(f"{pair_name}: unexpected image columns in CSV")
        for key, expected_xy, source_image in (
            ("a", xy_a, image_a),
            ("b", xy_b, image_b),
        ):
            index = i if key == "a" else j
            u = float(row[f"u_{key}"])
            v = float(row[f"v_{key}"])
            if abs(u - float(expected_xy[index, 0])) > 1e-5 or abs(v - float(expected_xy[index, 1])) > 1e-5:
                raise AssertionError(f"{pair_name}: coordinate differs from NPZ for row i={i} j={j}")
            image_height, image_width = source_image.shape[:2]
            if not (0 <= u < image_width and 0 <= v < image_height):
                raise AssertionError(f"{pair_name}: coordinate outside image i={i} j={j}")
        computed = hamming_pair_independent(desc_a[i], desc_b[j])
        if computed != int(row["hamming"]):
            raise AssertionError(
                f"{pair_name}: independent Hamming {computed} != CSV {row['hamming']} at i={i} j={j}"
            )
        checked += 1

    sample_row = rows[0]
    i = int(sample_row["idx_a"])
    j = int(sample_row["idx_b"])
    independent_forward_idx, independent_forward_dist = _independent_nearest(desc_a[i], desc_b)
    independent_reverse_idx, independent_reverse_dist = _independent_nearest(desc_b[j], desc_a)
    if independent_forward_idx != j or independent_forward_dist != int(sample_row["hamming"]):
        raise AssertionError(f"{pair_name}: independent forward nearest-neighbour differs")
    if independent_reverse_idx != i:
        raise AssertionError(f"{pair_name}: independent reverse nearest-neighbour differs")
    ua, va = float(sample_row["u_a"]), float(sample_row["v_a"])
    ub, vb = float(sample_row["u_b"]), float(sample_row["v_b"])
    bgr_a, xa, ya = _pixel_bgr(image_a, ua, va)
    bgr_b, xb, yb = _pixel_bgr(image_b, ub, vb)
    sample = {
        "pair": pair_name,
        "csv_row": sample_row,
        "row_count": len(rows),
        "candidate_count": candidate_count,
        "retained_rate": len(rows) / candidate_count,
        "csv_header": header,
        "coordinate_a_npz": [float(xy_a[i, 0]), float(xy_a[i, 1])],
        "coordinate_b_npz": [float(xy_b[j, 0]), float(xy_b[j, 1])],
        "pixel_a_bgr": bgr_a,
        "pixel_a_row_col": [ya, xa],
        "pixel_b_bgr": bgr_b,
        "pixel_b_row_col": [yb, xb],
        "descriptor_a_hex": np.asarray(desc_a[i]).tobytes().hex(),
        "descriptor_b_hex": np.asarray(desc_b[j]).tobytes().hex(),
        "independent_hamming_from_integers": int(
            hamming_pair_independent(desc_a[i], desc_b[j])
        ),
        "csv_hamming": int(sample_row["hamming"]),
        "independent_forward_nearest_idx": int(independent_forward_idx),
        "independent_forward_nearest_distance": int(independent_forward_dist),
        "independent_reverse_nearest_idx": int(independent_reverse_idx),
        "independent_reverse_nearest_distance": int(independent_reverse_dist),
        "all_rows_checked": checked,
        "all_rows_coordinates_match_npz": True,
        "all_rows_hamming_match_independent_popcount": True,
        "all_rows_mutual": True,
    }
    logger.info(
        "%s readback: rows=%d/%d (%.3f%% retained); header OK; all rows match NPZ and independent Hamming",
        pair_name,
        len(rows),
        candidate_count,
        100.0 * len(rows) / candidate_count,
    )
    logger.info("%s first CSV row: %s", pair_name, dict(sample_row))
    logger.info(
        "%s independent check: A_%d nearest %s=%d (distance %d), %s_%d nearest A=%d; "
        "CSV says idx_b=%d hamming=%d",
        pair_name,
        i,
        label_b,
        independent_forward_idx,
        independent_forward_dist,
        label_b,
        j,
        independent_reverse_idx,
        j,
        int(sample_row["hamming"]),
    )
    logger.info(
        "%s original-PNG pixels: A idx %d (%s) BGR %s, B idx %d (%s) BGR %s",
        pair_name,
        i,
        f"col={ua:.3f},row={va:.3f}",
        bgr_a,
        j,
        f"col={ub:.3f},row={vb:.3f}",
        bgr_b,
    )
    logger.info("%s A descriptor[%d]=%s", pair_name, i, sample["descriptor_a_hex"])
    logger.info("%s B descriptor[%d]=%s", pair_name, j, sample["descriptor_b_hex"])
    return sample


def main() -> int:
    logger = setup_logger("week4.verify", "verify_readback.log")
    started = time.time()
    logger.info("Readback verification started")
    features = load_npz(FEATURES_NPZ)
    with FRAMES_JSON.open("r", encoding="utf-8") as stream:
        frames_manifest = json.load(stream)
    with BAG_AUDIT_JSON.open("r", encoding="utf-8") as stream:
        bag_audit = json.load(stream)

    # Manifest and count contract checks.
    required_frame_fields = {
        "label",
        "frame_index",
        "image_path",
        "timestamp_ns",
        "width",
        "height",
        "frame_id",
        "K",
        "D",
        "distortion_model",
    }
    frame_map = {frame["label"]: frame for frame in frames_manifest["frames"]}
    if set(frame_map) != {"A", "B", "C"}:
        raise AssertionError("frames.json must contain A, B and C")
    for label, frame in frame_map.items():
        if required_frame_fields - set(frame):
            raise AssertionError(f"frames.json frame {label} lacks fields")
        if frame["keypoint_count"] != len(features[f"xy_{label}"]):
            raise AssertionError(f"keypoint count/metadata mismatch for {label}")
        if frame["keypoint_count"] != len(features[f"descriptors_{label}"]):
            raise AssertionError(f"keypoint/descriptor row mismatch for {label}")
        if not (PROJECT_ROOT / frame["image_path"]).exists():
            raise AssertionError(f"missing PNG {frame['image_path']}")
    if frames_manifest["orb"]["parameters"] != {"nfeatures": 1000, "WTA_K": 2}:
        raise AssertionError("ORB parameters are not the required nfeatures=1000, WTA_K=2")
    if bag_audit["image0_count"] != 1248 or bag_audit["camera_info_count"] != 1249:
        raise AssertionError("unexpected topic counts")
    if bag_audit["paired_image_count"] != 1248 or bag_audit["extra_camera_info_count"] != 1:
        raise AssertionError("unexpected stamp-pairing counts")
    logger.info(
        "manifest checks passed: A/B/C row counts=%s; bag images=%d, camera_info=%d, "
        "paired=%d, extra_info=%d",
        [frame_map[label]["keypoint_count"] for label in ("A", "B", "C")],
        bag_audit["image0_count"],
        bag_audit["camera_info_count"],
        bag_audit["paired_image_count"],
        bag_audit["extra_camera_info_count"],
    )

    # Explicit tie-policy unit test: np.argmin must return the smaller index.
    tie_matrix = np.array([[5, 3, 3], [4, 4, 1], [9, 9, 9]], dtype=np.int32)
    forward = nearest_with_lower_index(tie_matrix, axis=1)
    reverse = nearest_with_lower_index(tie_matrix, axis=0)
    if not np.array_equal(forward, [1, 2, 0]) or not np.array_equal(reverse, [1, 0, 1]):
        raise AssertionError(f"tie policy failed: forward={forward}, reverse={reverse}")
    logger.info(
        "tie-policy test passed: forward nearest indices %s, reverse nearest indices %s; "
        "both lower-index for tied minima",
        forward.tolist(),
        reverse.tolist(),
    )

    # Missing calibration must be a named, explicit error.  Use the real A stamp.
    missing_error = None
    try:
        pair_info_by_stamp(int(frame_map["A"]["timestamp_ns"]), {}, 162)
    except CalibrationMissingError as exc:
        missing_error = str(exc)
    if missing_error is None:
        raise AssertionError("missing camera_info did not raise CalibrationMissingError")
    logger.info("missing-calibration test passed: %s", missing_error)

    samples = [
        _verify_pair(
            "A-B",
            PROJECT_ROOT / "matches" / "match_pairs_ab.csv",
            PROJECT_ROOT / "matches" / "ab_candidates.npz",
            "A",
            "B",
            162,
            174,
            features,
        ),
        _verify_pair(
            "A-C",
            PROJECT_ROOT / "matches" / "match_pairs.csv",
            PROJECT_ROOT / "matches" / "ac_candidates.npz",
            "A",
            "C",
            162,
            199,
            features,
        ),
    ]
    # Include the selected kept/rejected examples' distances using the independent
    # integer XOR method so the report can cite a second, non-vectorized route.
    with (PROJECT_ROOT / "matches" / "selected_examples_ab.json").open(
        "r", encoding="utf-8"
    ) as stream:
        examples = json.load(stream)
    for role in ("kept", "rejected"):
        record = examples[role]
        i = record["idx_a_forward"]
        j = record["idx_b_candidate"]
        independent = hamming_pair_independent(
            features["descriptors_A"][i], features["descriptors_B"][j]
        )
        if independent != record["hamming_forward"]:
            raise AssertionError(f"{role} example independent Hamming mismatch")
        logger.info(
            "%s example A_%d <-> B_%d independent Hamming=%d",
            role,
            i,
            j,
            independent,
        )
        record["independent_hamming"] = int(independent)

    evidence = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "samples": samples,
        "selected_examples": examples,
        "missing_calibration_error": missing_error,
        "tie_policy_test": {
            "matrix": tie_matrix.tolist(),
            "forward_indices": forward.tolist(),
            "reverse_indices": reverse.tolist(),
        },
        "checks": {
            "all_csv_headers_exact": True,
            "all_retained_rows_read_back": True,
            "all_hamming_distances_match_independent_bitcount": True,
            "all_retained_rows_are_mutual_in_candidate_dumps": True,
            "frames_manifest_fields_present": True,
            "missing_calibration_raises_explicit_error": True,
        },
    }
    write_json(PROJECT_ROOT / "logs" / "readback_evidence.json", evidence)
    logger.info("wrote logs/readback_evidence.json")
    logger.info("Readback verification finished in %.2f s", time.time() - started)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
