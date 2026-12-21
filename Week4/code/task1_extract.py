"""Task 1: audit the bag, pair Image/CameraInfo by stamp, extract ORB features.

Run from anywhere:
    python code/task1_extract.py
"""
from __future__ import annotations

import json
import time
from collections import Counter
from datetime import datetime
from typing import Any

import cv2
import numpy as np
from rosbags.rosbag1 import Reader
from rosbags.typesys import Stores, get_typestore

from common import (
    BAG_AUDIT_JSON,
    BAG_NAME,
    BAG_PATH,
    EXPECTED_BAG_SHA256,
    EXPECTED_BAG_SIZE,
    FEATURES_NPZ,
    FRAME_FILES,
    FRAME_LABELS,
    FRAMES_JSON,
    IMAGE_TOPIC,
    INFO_TOPIC,
    LOCAL_TZ,
    ORB_DEFAULTS,
    ORB_PARAMETERS,
    PROJECT_ROOT,
    TARGET_FRAMES,
    CalibrationMissingError,
    bgr_to_gray,
    ensure_project_dirs,
    image_msg_to_bgr,
    msg_stamp_ns,
    pair_info_by_stamp,
    sha256_file,
    setup_logger,
    software_versions,
    stamp_to_iso,
    write_json,
)
from render_utils import draw_keypoints


def _camera_info_record(msg: Any, order: int, bag_time_ns: int) -> dict[str, Any]:
    stamp_ns = msg_stamp_ns(msg.header.stamp)
    roi = msg.roi
    return {
        "order": order,
        "stamp_ns": stamp_ns,
        "bag_time_ns": int(bag_time_ns),
        "frame_id": str(msg.header.frame_id),
        "width": int(msg.width),
        "height": int(msg.height),
        "distortion_model": str(msg.distortion_model),
        "K": [float(value) for value in msg.K],
        "D": [float(value) for value in msg.D],
        "R": [float(value) for value in msg.R],
        "P": [float(value) for value in msg.P],
        "binning_x": int(msg.binning_x),
        "binning_y": int(msg.binning_y),
        "roi": {
            "x_offset": int(roi.x_offset),
            "y_offset": int(roi.y_offset),
            "height": int(roi.height),
            "width": int(roi.width),
            "do_rectify": bool(roi.do_rectify),
        },
    }


def _matrix(values: list[float], rows: int, columns: int) -> list[list[float]]:
    return [values[row * columns : (row + 1) * columns] for row in range(rows)]


def _record_has_calibration(info: dict[str, Any]) -> bool:
    return all(key in info for key in ("K", "D", "R", "P", "distortion_model"))


def _check_calibration_is_constant(records: list[dict[str, Any]], logger: Any) -> bool:
    keys = ("width", "height", "frame_id", "distortion_model", "K", "D", "R", "P")
    first = {key: records[0][key] for key in keys}
    constant = all(all(record[key] == first[key] for key in keys) for record in records)
    if constant:
        logger.info("camera_info calibration fields are identical for all %d messages", len(records))
    else:
        logger.warning(
            "camera_info calibration fields vary across messages; each frame still uses "
            "the record with the exact same header.stamp"
        )
    return constant


def main() -> int:
    ensure_project_dirs()
    logger = setup_logger("week4.task1", "task1_extract.log")
    started = time.time()
    logger.info("Task 1 started; project root: %s", PROJECT_ROOT)

    # ----------------------------- bag identity ----------------------------
    if not BAG_PATH.exists():
        raise FileNotFoundError(
            f"{BAG_NAME} was not found at {BAG_PATH}; place the teacher-provided "
            "bag beside the code/ and doc/ directories"
        )
    bag_size = BAG_PATH.stat().st_size
    digest = sha256_file(BAG_PATH)
    logger.info("bag size: %d bytes (expected %d)", bag_size, EXPECTED_BAG_SIZE)
    logger.info("bag SHA-256: %s", digest)
    logger.info("expected SHA-256: %s", EXPECTED_BAG_SHA256)
    if bag_size != EXPECTED_BAG_SIZE:
        raise ValueError(f"unexpected bag size: {bag_size} != {EXPECTED_BAG_SIZE}")
    if digest != EXPECTED_BAG_SHA256:
        raise ValueError(f"unexpected bag SHA-256: {digest} != {EXPECTED_BAG_SHA256}")
    logger.info("bag identity check passed")
    write_json(
        PROJECT_ROOT / "bag_sha256.json",
        {
            "file_name": BAG_NAME,
            "size_bytes": bag_size,
            "sha256": digest,
            "expected_sha256": EXPECTED_BAG_SHA256,
            "matches_expected": True,
        },
    )

    typestore = get_typestore(Stores.ROS1_NOETIC)
    frame_payload: dict[str, dict[str, Any]] = {}
    npz_arrays: dict[str, Any] = {}
    image_stamps: list[int] = []
    extra_info_records: list[dict[str, Any]] = []
    image_count = 0
    info_count = 0
    last_image_bag_time = -1
    topic_rows: list[dict[str, Any]] = []
    bag_audit: dict[str, Any] = {}
    last_image_info: dict[str, Any] | None = None
    software = software_versions()
    orb = cv2.ORB_create(
        nfeatures=int(ORB_PARAMETERS["nfeatures"]),
        WTA_K=int(ORB_PARAMETERS["WTA_K"]),
    )

    with Reader(BAG_PATH) as reader:
        connections = list(reader.connections)
        by_topic = {connection.topic: connection for connection in connections}
        if IMAGE_TOPIC not in by_topic or INFO_TOPIC not in by_topic:
            raise RuntimeError(
                f"required topics missing; found: {[c.topic for c in connections]}"
            )
        image_connection = by_topic[IMAGE_TOPIC]
        info_connection = by_topic[INFO_TOPIC]
        if image_connection.msgtype != "sensor_msgs/msg/Image":
            raise RuntimeError(f"unexpected image0 type: {image_connection.msgtype}")
        if info_connection.msgtype != "sensor_msgs/msg/CameraInfo":
            raise RuntimeError(f"unexpected camera_info type: {info_connection.msgtype}")
        logger.info(
            "bag topics: %s",
            ", ".join(
                f"{connection.topic} [{connection.msgtype}] x{connection.msgcount}"
                for connection in connections
            ),
        )
        for connection in connections:
            topic_rows.append(
                {
                    "topic": connection.topic,
                    "message_type": connection.msgtype,
                    "connection_message_count": int(connection.msgcount),
                }
            )

        # --------------------------- camera_info ---------------------------
        info_records: list[dict[str, Any]] = []
        info_by_stamp: dict[int, dict[str, Any]] = {}
        for order, (connection, bag_time, raw) in enumerate(
            reader.messages(connections=[info_connection])
        ):
            message = typestore.deserialize_ros1(raw, connection.msgtype)
            info = _camera_info_record(message, order, int(bag_time))
            if not _record_has_calibration(info):
                raise RuntimeError(f"camera_info message {order} lacks calibration fields")
            if info["stamp_ns"] in info_by_stamp:
                raise RuntimeError(
                    f"duplicate camera_info header.stamp: {info['stamp_ns']} ns"
                )
            info_records.append(info)
            info_by_stamp[info["stamp_ns"]] = info
        info_count = len(info_records)
        logger.info("camera_info messages: %d", info_count)
        if info_count != int(info_connection.msgcount):
            raise RuntimeError("camera_info count differs from connection metadata")
        calibration_constant = _check_calibration_is_constant(info_records, logger)

        # ----------------------------- images ------------------------------
        for connection, bag_time, raw in reader.messages(connections=[image_connection]):
            image_count += 1
            message = typestore.deserialize_ros1(raw, image_connection.msgtype)
            stamp_ns = msg_stamp_ns(message.header.stamp)
            image_stamps.append(stamp_ns)
            last_image_bag_time = int(bag_time)

            # Exact header.stamp pairing.  Missing calibration is a hard error.
            info = pair_info_by_stamp(stamp_ns, info_by_stamp, image_count - 1)
            last_image_info = info
            if int(message.width) != info["width"] or int(message.height) != info["height"]:
                raise RuntimeError(
                    f"frame {image_count - 1}: image {message.width}x{message.height} "
                    f"does not match calibrated {info['width']}x{info['height']}"
                )
            if str(message.header.frame_id) != info["frame_id"]:
                raise RuntimeError(
                    f"frame {image_count - 1}: frame_id {message.header.frame_id!r} "
                    f"does not match camera_info {info['frame_id']!r}"
                )

            target_label = next(
                (label for label, index in TARGET_FRAMES if index == image_count - 1), None
            )
            if target_label is None:
                continue

            bgr = image_msg_to_bgr(message)
            gray = bgr_to_gray(bgr)
            output_path = PROJECT_ROOT / FRAME_FILES[target_label]
            output_path.parent.mkdir(parents=True, exist_ok=True)
            if not cv2.imwrite(
                str(output_path), bgr, [cv2.IMWRITE_PNG_COMPRESSION, 3]
            ):
                raise OSError(f"could not write {output_path}")
            reloaded = cv2.imread(str(output_path), cv2.IMREAD_COLOR)
            if reloaded is None or not np.array_equal(reloaded, bgr):
                raise RuntimeError(f"PNG round-trip is not lossless for {output_path}")

            keypoints, descriptors = orb.detectAndCompute(gray, None)
            if keypoints is None or descriptors is None or not len(keypoints):
                raise RuntimeError(f"ORB returned no features for frame {target_label}")
            descriptors = np.asarray(descriptors, dtype=np.uint8)
            if descriptors.ndim != 2 or descriptors.shape[1] != 32:
                raise RuntimeError(f"unexpected descriptor shape {descriptors.shape}")
            if len(keypoints) != descriptors.shape[0]:
                raise RuntimeError(
                    f"keypoint/descriptor row mismatch: {len(keypoints)} vs {descriptors.shape[0]}"
                )
            xy = np.array([kp.pt for kp in keypoints], dtype=np.float32)
            sizes = np.array([kp.size for kp in keypoints], dtype=np.float32)
            angles = np.array([kp.angle for kp in keypoints], dtype=np.float32)
            responses = np.array([kp.response for kp in keypoints], dtype=np.float32)
            octaves = np.array([kp.octave for kp in keypoints], dtype=np.int32)
            logger.info(
                "frame %s (index %d): stamp %d ns, %dx%d %s, step %d, frame_id %s, "
                "keypoints x%d, descriptors %s",
                target_label,
                image_count - 1,
                stamp_ns,
                message.width,
                message.height,
                message.encoding,
                message.step,
                message.header.frame_id,
                len(keypoints),
                descriptors.shape,
            )
            logger.info("frame %s K=%s", target_label, info["K"])
            logger.info("frame %s D=%s model=%s", target_label, info["D"], info["distortion_model"])

            payload = {
                "label": target_label,
                "frame_index": image_count - 1,
                "image_path": FRAME_FILES[target_label],
                "timestamp_ns": stamp_ns,
                "bag_time_ns": int(bag_time),
                "header_frame_id": str(message.header.frame_id),
                "camera_info": info,
                "image_message": {
                    "width": int(message.width),
                    "height": int(message.height),
                    "encoding": str(message.encoding),
                    "step": int(message.step),
                    "is_bigendian": int(message.is_bigendian),
                },
                "keypoint_count": len(keypoints),
                "png_roundtrip_exact": True,
                "gray_conversion": "cv2.cvtColor(BGR, cv2.COLOR_BGR2GRAY)",
            }
            frame_payload[target_label] = payload
            npz_arrays[f"xy_{target_label}"] = xy
            npz_arrays[f"sizes_{target_label}"] = sizes
            npz_arrays[f"angles_{target_label}"] = angles
            npz_arrays[f"responses_{target_label}"] = responses
            npz_arrays[f"octaves_{target_label}"] = octaves
            npz_arrays[f"descriptors_{target_label}"] = descriptors
            npz_arrays[f"timestamp_ns_{target_label}"] = np.array(
                [stamp_ns], dtype=np.int64
            )

        if image_count != int(image_connection.msgcount):
            raise RuntimeError("image0 count differs from connection metadata")
        if image_count != 1248:
            logger.warning("image0 count is %d, expected 1248 for the supplied bag", image_count)

        image_stamp_counter = Counter(image_stamps)
        duplicate_image_stamps = [
            stamp for stamp, count in image_stamp_counter.items() if count > 1
        ]
        if duplicate_image_stamps:
            raise RuntimeError(f"duplicate image0 header.stamp values: {duplicate_image_stamps[:5]}")

        image_stamp_set = set(image_stamps)
        extra_info_records = [
            record for record in info_records if record["stamp_ns"] not in image_stamp_set
        ]
        unmatched_images = [
            stamp for stamp in image_stamps if stamp not in info_by_stamp
        ]
        if unmatched_images:
            raise CalibrationMissingError(
                f"{len(unmatched_images)} image(s) lack camera_info with the exact same stamp; "
                f"first: {unmatched_images[0]} ns"
            )
        logger.info(
            "pairing: images=%d, camera_info=%d, matched_images=%d, extra_camera_info=%d",
            image_count,
            info_count,
            image_count,
            len(extra_info_records),
        )
        for extra in extra_info_records:
            position = "after_last_image" if extra["bag_time_ns"] > last_image_bag_time else "before_last_image"
            extra["position_relative_to_images"] = position
            logger.info(
                "extra camera_info: order=%d stamp=%d ns bag_time=%d ns (%s); "
                "recorded then ignored, never used for positional pairing",
                extra["order"],
                extra["stamp_ns"],
                extra["bag_time_ns"],
                position,
            )
        logger.info(
            "extra-info handling rule: every image0 requires one camera_info with the identical "
            "header.stamp; unmatched image -> CalibrationMissingError; unmatched camera_info -> "
            "log and ignore. Positional indices are never shifted."
        )
        logger.info(
            "A/B/C stamps: %s",
            json.dumps(
                {
                    label: stamp_to_iso(frame_payload[label]["timestamp_ns"])
                    for label in ("A", "B", "C")
                },
                ensure_ascii=False,
            ),
        )
        bag_audit = {
            "bag": {
                "file_name": BAG_NAME,
                "size_bytes": bag_size,
                "sha256": digest,
                "expected_sha256": EXPECTED_BAG_SHA256,
                "identity_matches": True,
            },
            "reader": {
                "total_messages": int(reader.message_count),
                "start_time_ns": int(reader.start_time),
                "end_time_ns": int(reader.end_time),
                "duration_ns": int(reader.duration),
                "start_utc": stamp_to_iso(int(reader.start_time))["utc"],
                "end_utc": stamp_to_iso(int(reader.end_time))["utc"],
            },
            "topics": topic_rows,
            "camera_info_count": info_count,
            "image0_count": image_count,
            "image0_order": "zero-based, in the order image0 messages are read from the bag",
            "pairing_rule": "exact equality of header.stamp in nanoseconds",
            "paired_image_count": image_count,
            "image_without_calibration_count": 0,
            "extra_camera_info_count": len(extra_info_records),
            "extra_camera_info": [
                {
                    "order": extra["order"],
                    "stamp_ns": extra["stamp_ns"],
                    "stamp_utc": stamp_to_iso(extra["stamp_ns"])["utc"],
                    "bag_time_ns": extra["bag_time_ns"],
                    "position_relative_to_images": extra["position_relative_to_images"],
                    "handling": "logged and ignored; does not shift any frame index",
                }
                for extra in extra_info_records
            ],
            "missing_camera_info_behavior": "raise CalibrationMissingError naming frame and stamp",
            "calibration_fields_constant": calibration_constant,
            "last_image_info": None if last_image_info is None else {
                "stamp_ns": last_image_info["stamp_ns"],
                "camera_info_order": last_image_info["order"],
            },
        }

    # ----------------------- NPZ and feature images ------------------------
    if set(frame_payload) != {"A", "B", "C"}:
        raise RuntimeError(f"could not extract all target frames: {sorted(frame_payload)}")
    npz_arrays["frame_indices"] = np.array(
        [FRAME_LABELS[label] for label in ("A", "B", "C")], dtype=np.int32
    )
    npz_arrays["frame_labels"] = np.array(["A", "B", "C"])
    npz_arrays["frame_timestamps_ns"] = np.array(
        [frame_payload[label]["timestamp_ns"] for label in ("A", "B", "C")],
        dtype=np.int64,
    )
    npz_arrays["image_paths"] = np.array(
        [frame_payload[label]["image_path"] for label in ("A", "B", "C")]
    )
    np.savez_compressed(FEATURES_NPZ, **npz_arrays)
    with np.load(FEATURES_NPZ, allow_pickle=False) as saved:
        for label in ("A", "B", "C"):
            if not np.array_equal(saved[f"descriptors_{label}"], npz_arrays[f"descriptors_{label}"]):
                raise RuntimeError(f"NPZ descriptor round-trip failed for {label}")
            if not np.array_equal(saved[f"xy_{label}"], npz_arrays[f"xy_{label}"]):
                raise RuntimeError(f"NPZ coordinate round-trip failed for {label}")
    logger.info("saved %s", FEATURES_NPZ.relative_to(PROJECT_ROOT))

    for label in ("A", "B", "C"):
        image_path = PROJECT_ROOT / FRAME_FILES[label]
        image = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
        if image is None:
            raise OSError(f"could not read {image_path}")
        record = frame_payload[label]
        title = (
            f"{label} | frame index {record['frame_index']} | "
            f"{record['keypoint_count']} ORB keypoints"
        )
        subtitle = (
            f"Source {record['image_message']['width']}x{record['image_message']['height']} "
            f"{record['image_message']['encoding']}; marker = stored keypoint row in NPZ"
        )
        draw_keypoints(
            image,
            npz_arrays[f"xy_{label}"],
            title,
            subtitle,
            PROJECT_ROOT / "imgs" / f"keypoints_{label}.png",
        )
        logger.info("wrote imgs/keypoints_%s.png", label)

    # --------------------- example descriptor and manifest -----------------
    example_xy = npz_arrays["xy_A"][0]
    example_descriptor = npz_arrays["descriptors_A"][0]
    example = {
        "label": "A",
        "frame_index": FRAME_LABELS["A"],
        "timestamp_ns": int(frame_payload["A"]["timestamp_ns"]),
        "image_path": FRAME_FILES["A"],
        "idx": 0,
        "u": float(example_xy[0]),
        "v": float(example_xy[1]),
        "descriptor_shape": [int(value) for value in npz_arrays["descriptors_A"].shape],
        "descriptor_dtype": "uint8",
        "descriptor_bytes": [int(value) for value in example_descriptor],
        "descriptor_hex": example_descriptor.tobytes().hex(),
        "read_with": "np.load('features/orb_features.npz')['descriptors_A'][0]",
    }
    write_json(PROJECT_ROOT / "features" / "example_feature_A_idx0.json", example)
    logger.info(
        "example point: A idx 0, u=%.6f v=%.6f, descriptor[0]=%s",
        example["u"],
        example["v"],
        example["descriptor_hex"],
    )

    generated_local = datetime.now(LOCAL_TZ).isoformat(timespec="seconds")
    frames_manifest = {
        "manifest_version": 1,
        "generated_at_asia_shanghai": generated_local,
        "project": "项目1 Week4｜从车载图像建立 ORB 特征对应",
        "frame_numbering": {
            "zero_based": True,
            "rule": "index of image0 messages in bag-reading order; A=162, B=174, C=199",
            "not_used_for_pairing": "header.stamp is the only Image/CameraInfo pairing key",
        },
        "bag": {
            "file_name": BAG_NAME,
            "size_bytes": bag_size,
            "sha256": digest,
            "expected_sha256": EXPECTED_BAG_SHA256,
        },
        "topics": topic_rows,
        "pairing": {
            "image0_count": image_count,
            "camera_info_count": info_count,
            "paired_image_count": image_count,
            "image_without_calibration_count": 0,
            "extra_camera_info_count": len(extra_info_records),
            "extra_camera_info": bag_audit.get("extra_camera_info", []),
            "rule": (
                "Match by exact nanosecond header.stamp. An image without a matching "
                "camera_info raises CalibrationMissingError. Extra camera_info messages "
                "are recorded and ignored, never used to renumber frames."
            ),
        },
        "frames": [
            {
                "label": label,
                "frame_index": frame_payload[label]["frame_index"],
                "image_path": frame_payload[label]["image_path"],
                "timestamp_ns": frame_payload[label]["timestamp_ns"],
                "timestamp_utc": stamp_to_iso(frame_payload[label]["timestamp_ns"])["utc"],
                "timestamp_asia_shanghai": stamp_to_iso(frame_payload[label]["timestamp_ns"])[
                    "asia_shanghai"
                ],
                "bag_time_ns": frame_payload[label]["bag_time_ns"],
                "width": frame_payload[label]["image_message"]["width"],
                "height": frame_payload[label]["image_message"]["height"],
                "encoding": frame_payload[label]["image_message"]["encoding"],
                "step": frame_payload[label]["image_message"]["step"],
                "is_bigendian": frame_payload[label]["image_message"]["is_bigendian"],
                "frame_id": frame_payload[label]["header_frame_id"],
                "K": _matrix(frame_payload[label]["camera_info"]["K"], 3, 3),
                "D": frame_payload[label]["camera_info"]["D"],
                "distortion_model": frame_payload[label]["camera_info"]["distortion_model"],
                "R": _matrix(frame_payload[label]["camera_info"]["R"], 3, 3),
                "P": _matrix(frame_payload[label]["camera_info"]["P"], 3, 4),
                "calibration_matched_by_stamp": True,
                "calibration_message_order": frame_payload[label]["camera_info"]["order"],
                "keypoint_count": frame_payload[label]["keypoint_count"],
                "png_roundtrip_exact": True,
            }
            for label in ("A", "B", "C")
        ],
        "features_npz": {
            "path": "features/orb_features.npz",
            "descriptor_dtype": "uint8",
            "descriptor_shape_A": list(npz_arrays["descriptors_A"].shape),
            "descriptor_shape_B": list(npz_arrays["descriptors_B"].shape),
            "descriptor_shape_C": list(npz_arrays["descriptors_C"].shape),
            "key_layout": {
                "xy_<label>": "N x 2 float32 pixel coordinates, u=column, v=row",
                "descriptors_<label>": "N x 32 uint8 ORB descriptors, row N matches xy row N",
                "sizes/angles/responses/octaves_<label>": "N underlying ORB KeyPoint fields",
                "timestamp_ns_<label>": "header.stamp of that frame",
            },
        },
        "orb": {
            "call": "cv2.ORB_create(nfeatures=1000, WTA_K=2).detectAndCompute(gray, None)",
            "parameters": ORB_PARAMETERS,
            "other_parameters": "OpenCV defaults (recorded below for this run)",
            "defaults_recorded": ORB_DEFAULTS,
            "grayscale": "BGR decoded from image0 -> cv2.cvtColor(..., cv2.COLOR_BGR2GRAY)",
            "mask": None,
            "resized": False,
        },
        "software": software,
        "notes": {
            "original_resolution_preserved": True,
            "frame_png_compression": "lossless PNG, compression level 3",
            "descriptor_row_traceability": "row N of descriptors_<label> belongs to row N of xy_<label> and to frame_<label>",
        },
    }
    write_json(FRAMES_JSON, frames_manifest)
    write_json(BAG_AUDIT_JSON, bag_audit)
    write_json(PROJECT_ROOT / "logs" / "environment.json", software)
    (PROJECT_ROOT / "logs" / "environment.txt").write_text(
        "Week4 execution environment\n"
        + "\n".join(f"{key}: {value}" for key, value in software.items())
        + "\n\nOpenCV build information:\n"
        + cv2.getBuildInformation(),
        encoding="utf-8",
    )
    logger.info("wrote frames.json, bag_audit.json, logs/environment.json, logs/environment.txt")
    logger.info("feature images and NPZ reference the saved original PNGs and stored rows")
    logger.info("Task 1 finished in %.2f s", time.time() - started)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
