"""Shared constants and helpers for the Week 4 ORB assignment.

The project root is the directory that contains ``project1_camera_loop.bag``.
Generated files use paths relative to that root so that the report and CSV files
remain portable after the large bag is removed from the submitted repository.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.metadata
import json
import logging
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence
from zoneinfo import ZoneInfo

import cv2
import numpy as np

# Assignment constants -------------------------------------------------------
BAG_NAME = "project1_camera_loop.bag"
EXPECTED_BAG_SHA256 = "800e211820b4312325470c9653a8589960d1f41782dc99062a236a093c36ea1f"
EXPECTED_BAG_SIZE = 608_548_031
IMAGE_TOPIC = "/ascamera_hp60c_ln_1/rgb/image0"
INFO_TOPIC = "/ascamera_hp60c_ln_1/rgb/camera_info"
FRAME_LABELS = {"A": 162, "B": 174, "C": 199}
TARGET_FRAMES = tuple(FRAME_LABELS.items())
FRAME_FILES = {label: f"frames/{index:06d}.png" for label, index in FRAME_LABELS.items()}
CSV_FIELDS = [
    "image_a",
    "image_b",
    "idx_a",
    "idx_b",
    "u_a",
    "v_a",
    "u_b",
    "v_b",
    "hamming",
]

# Tasks 1 and 3 require all other ORB parameters to stay at their defaults.
ORB_PARAMETERS = {
    "nfeatures": 1000,
    "WTA_K": 2,
}
ORB_DEFAULTS = {
    "scaleFactor": 1.2,
    "nlevels": 8,
    "edgeThreshold": 31,
    "firstLevel": 0,
    "patchSize": 31,
    "fastThreshold": 20,
    "scoreType": "ORB::HARRIS_SCORE",
}

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BAG_PATH = PROJECT_ROOT / BAG_NAME
FRAMES_JSON = PROJECT_ROOT / "frames.json"
BAG_AUDIT_JSON = PROJECT_ROOT / "bag_audit.json"
FEATURES_NPZ = PROJECT_ROOT / "features" / "orb_features.npz"
RUN_LOG_DIR = PROJECT_ROOT / "logs"

# Local time used only when a human-readable clock is shown in a report.
LOCAL_TZ = ZoneInfo("Asia/Shanghai")


class CalibrationMissingError(RuntimeError):
    """Raised when an image has no camera_info with exactly the same stamp."""


def ensure_project_dirs() -> None:
    for name in ("frames", "features", "matches", "imgs", "logs", "doc"):
        (PROJECT_ROOT / name).mkdir(parents=True, exist_ok=True)


def setup_logger(name: str, log_name: str) -> logging.Logger:
    """Create a fresh logger that writes both to the console and a UTF-8 log."""
    ensure_project_dirs()
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(formatter)
    file_handler = logging.FileHandler(
        RUN_LOG_DIR / log_name, mode="w", encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(stream)
    logger.addHandler(file_handler)
    return logger


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def package_version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "not-installed"


def software_versions() -> dict[str, str]:
    return {
        "python": platform.python_version(),
        "opencv": cv2.__version__,
        "numpy": np.__version__,
        "rosbags": package_version("rosbags"),
        "matplotlib": package_version("matplotlib"),
        "pillow": package_version("pillow"),
        "operating_system": platform.platform(),
        "machine": platform.machine(),
    }


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(jsonable(obj), stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def jsonable(obj: Any) -> Any:
    """Recursively turn NumPy scalars/arrays and tuples into JSON values."""
    if isinstance(obj, np.ndarray):
        return jsonable(obj.tolist())
    if isinstance(obj, np.generic):
        return obj.item()
    if isinstance(obj, Mapping):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(v) for v in obj]
    if isinstance(obj, Path):
        return obj.as_posix()
    if isinstance(obj, (datetime,)):
        return obj.isoformat()
    return obj


def msg_stamp_ns(stamp: Any) -> int:
    """Return a ROS1 Time as a signed 64-bit-friendly integer number of ns."""
    return int(stamp.sec) * 1_000_000_000 + int(stamp.nanosec)


def stamp_to_iso(ns: int) -> dict[str, str]:
    """Human-readable UTC and Asia/Shanghai forms of a stamp (for reports)."""
    seconds = ns / 1_000_000_000
    utc = datetime.fromtimestamp(seconds, tz=timezone.utc)
    local = utc.astimezone(LOCAL_TZ)
    return {
        "utc": utc.isoformat(timespec="microseconds"),
        "asia_shanghai": local.isoformat(timespec="microseconds"),
    }


def load_npz(path: Path = FEATURES_NPZ) -> dict[str, np.ndarray]:
    with np.load(path, allow_pickle=False) as data:
        return {key: data[key] for key in data.files}


def image_msg_to_bgr(msg: Any) -> np.ndarray:
    """Decode an 8-bit sensor_msgs/Image into contiguous OpenCV BGR order.

    The supplied bag uses bgr8, 640x480 and step=1920.  The other common 8-bit
    sensor encodings are handled so that the code fails explicitly, rather than
    silently producing a colour-swapped or misaligned image, on a different bag.
    """
    encoding = str(msg.encoding)
    height, width, step = int(msg.height), int(msg.width), int(msg.step)
    if int(msg.is_bigendian) != 0:
        raise ValueError(
            f"unsupported big-endian image: encoding={encoding!r}, "
            f"is_bigendian={msg.is_bigendian}"
        )

    specs = {
        "bgr8": (3, "bgr"),
        "rgb8": (3, "rgb"),
        "bgra8": (4, "bgra"),
        "rgba8": (4, "rgba"),
        "mono8": (1, "mono"),
    }
    if encoding not in specs:
        raise ValueError(f"unsupported image encoding: {encoding!r}")
    channels, order = specs[encoding]
    row_bytes = width * channels
    if step < row_bytes:
        raise ValueError(f"invalid step {step} < {row_bytes}")
    raw = np.asarray(msg.data, dtype=np.uint8).reshape(-1)
    needed = step * height
    if raw.size < needed:
        raise ValueError(f"image payload too short: {raw.size} < {needed}")
    rows = raw[:needed].reshape(height, step)[:, :row_bytes]
    pixels = rows.reshape(height, width, channels)

    if order == "bgr":
        bgr = pixels
    elif order == "rgb":
        bgr = cv2.cvtColor(pixels, cv2.COLOR_RGB2BGR)
    elif order == "bgra":
        bgr = cv2.cvtColor(pixels, cv2.COLOR_BGRA2BGR)
    elif order == "rgba":
        bgr = cv2.cvtColor(pixels, cv2.COLOR_RGBA2BGR)
    else:
        bgr = cv2.cvtColor(pixels[:, :, 0], cv2.COLOR_GRAY2BGR)
    return np.ascontiguousarray(bgr)


def bgr_to_gray(bgr: np.ndarray) -> np.ndarray:
    """Convert BGR to 8-bit gray exactly as required by the task book."""
    if bgr.ndim != 3 or bgr.shape[2] != 3 or bgr.dtype != np.uint8:
        raise ValueError(f"expected uint8 BGR image, got {bgr.shape} {bgr.dtype}")
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)


def write_csv(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    """Write retained matches with the exact column order required by Week 4."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row[field] for field in CSV_FIELDS})


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def project_relative(path: Path) -> str:
    """POSIX relative path from the Week4 root (used in JSON/CSV)."""
    return path.resolve().relative_to(PROJECT_ROOT).as_posix()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pair_info_by_stamp(
    stamp_ns_value: int,
    info_by_stamp: Mapping[int, Mapping[str, Any]],
    image_index: int,
) -> Mapping[str, Any]:
    """Exact-stamp pairing with an explicit, named failure for missing calibration."""
    try:
        return info_by_stamp[stamp_ns_value]
    except KeyError as exc:
        raise CalibrationMissingError(
            f"image0 frame {image_index} (stamp {stamp_ns_value} ns) has no "
            "camera_info with the exact same header.stamp"
        ) from exc


def finite_float(value: Any) -> float:
    result = float(value)
    if not np.isfinite(result):
        raise ValueError(f"non-finite number: {value!r}")
    return result
