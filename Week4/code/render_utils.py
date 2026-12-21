"""Draw the Week 4 evidence figures without changing any measured coordinates."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HEADER_COLOR = (28, 31, 38)
TEXT_COLOR = (240, 240, 240)
ACCENT_COLOR = (80, 220, 255)
MUTUAL_COLOR = (60, 230, 90)
KEYPOINT_COLOR = (255, 210, 50)


def _title_bar(width: int, title: str, subtitle: str) -> np.ndarray:
    bar = np.full((70, width, 3), HEADER_COLOR, dtype=np.uint8)
    cv2.putText(
        bar,
        title,
        (18, 29),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.72,
        TEXT_COLOR,
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        bar,
        subtitle,
        (18, 56),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.49,
        (200, 205, 215),
        1,
        cv2.LINE_AA,
    )
    return bar


def draw_keypoints(
    image: np.ndarray,
    xy: np.ndarray,
    title: str,
    subtitle: str,
    output_path: Path,
    scale: int = 2,
) -> None:
    """Mark all stored keypoints, using the raster's own coordinate convention."""
    height, width = image.shape[:2]
    canvas = cv2.resize(image, (width * scale, height * scale), interpolation=cv2.INTER_CUBIC)
    origin_y = 70
    full = np.full((origin_y + height * scale, width * scale, 3), HEADER_COLOR, dtype=np.uint8)
    full[origin_y:] = canvas
    full[:origin_y] = _title_bar(width * scale, title, subtitle)

    overlay = full.copy()
    for point in xy:
        x = int(round(float(point[0]) * scale))
        y = int(round(float(point[1]) * scale)) + origin_y
        if not (0 <= x < full.shape[1] and 0 <= y < full.shape[0]):
            continue
        cv2.circle(overlay, (x, y), 4, (0, 0, 0), 1, cv2.LINE_AA)
        cv2.circle(overlay, (x, y), 2, KEYPOINT_COLOR, 1, cv2.LINE_AA)
    full = cv2.addWeighted(overlay, 0.95, full, 0.05, 0)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(output_path), full):
        raise OSError(f"could not write {output_path}")


def draw_matches(
    image_left: np.ndarray,
    image_right: np.ndarray,
    xy_left: np.ndarray,
    xy_right: np.ndarray,
    indices_left: np.ndarray,
    indices_right: np.ndarray,
    title: str,
    subtitle: str,
    output_path: Path,
    line_color: tuple[int, int, int] = ACCENT_COLOR,
    scale: int = 2,
    gap: int = 18,
) -> None:
    """Side-by-side candidate/mutual wires with native-coordinate endpoints.

    The canvas offset and the 2x scale are presentation-only.  The matching and
    displacement statistics elsewhere always use the unmodified pixel arrays.
    """
    left = cv2.resize(
        image_left,
        (image_left.shape[1] * scale, image_left.shape[0] * scale),
        interpolation=cv2.INTER_CUBIC,
    )
    right = cv2.resize(
        image_right,
        (image_right.shape[1] * scale, image_right.shape[0] * scale),
        interpolation=cv2.INTER_CUBIC,
    )
    left_width = left.shape[1]
    header_height = 70
    width = left_width + gap + right.shape[1]
    height = header_height + max(left.shape[0], right.shape[0])
    canvas = np.full((height, width, 3), HEADER_COLOR, dtype=np.uint8)
    canvas[header_height : header_height + left.shape[0], :left_width] = left
    canvas[
        header_height : header_height + right.shape[0], left_width + gap :
    ] = right
    canvas[:header_height] = _title_bar(width, title, subtitle)

    overlay = canvas.copy()
    marker_points: list[tuple[int, int]] = []
    for i, j in zip(indices_left, indices_right):
        x1 = int(round(float(xy_left[i, 0]) * scale))
        y1 = int(round(float(xy_left[i, 1]) * scale)) + header_height
        x2 = left_width + gap + int(round(float(xy_right[j, 0]) * scale))
        y2 = int(round(float(xy_right[j, 1]) * scale)) + header_height
        cv2.line(overlay, (x1, y1), (x2, y2), line_color, 1, cv2.LINE_AA)
        marker_points.append((x1, y1))
        marker_points.append((x2, y2))

    canvas = cv2.addWeighted(overlay, 0.38, canvas, 0.62, 0)
    for x, y in marker_points:
        cv2.circle(canvas, (x, y), 3, (20, 20, 20), 1, cv2.LINE_AA)
        cv2.circle(canvas, (x, y), 2, line_color, -1, cv2.LINE_AA)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(output_path), canvas):
        raise OSError(f"could not write {output_path}")


def crop_patch(
    image: np.ndarray, u: float, v: float, radius: int = 32
) -> np.ndarray:
    """Return a (2*radius)x(2*radius) patch centred on the rounded keypoint."""
    height, width = image.shape[:2]
    center_x, center_y = int(round(u)), int(round(v))
    top = center_y - radius
    bottom = center_y + radius
    left = center_x - radius
    right = center_x + radius
    pad_top = max(0, -top)
    pad_bottom = max(0, bottom - height)
    pad_left = max(0, -left)
    pad_right = max(0, right - width)
    clipped = image[max(0, top) : min(height, bottom), max(0, left) : min(width, right)]
    if pad_top or pad_bottom or pad_left or pad_right:
        clipped = cv2.copyMakeBorder(
            clipped,
            pad_top,
            pad_bottom,
            pad_left,
            pad_right,
            cv2.BORDER_CONSTANT,
            value=(0, 0, 0),
        )
    return clipped


def _patch_with_cross(image: np.ndarray, u: float, v: float) -> np.ndarray:
    patch = crop_patch(image, u, v)
    display = cv2.resize(
        patch,
        (patch.shape[1] * 3, patch.shape[0] * 3),
        interpolation=cv2.INTER_NEAREST,
    )
    center = (display.shape[1] // 2, display.shape[0] // 2)
    cv2.drawMarker(display, center, (0, 0, 0), cv2.MARKER_CROSS, 20, 3, cv2.LINE_AA)
    cv2.drawMarker(display, center, (255, 255, 255), cv2.MARKER_CROSS, 20, 1, cv2.LINE_AA)
    return cv2.cvtColor(display, cv2.COLOR_BGR2RGB)


def plot_texture_examples(
    examples: Sequence[Mapping[str, Any]],
    images: Mapping[str, np.ndarray],
    output_path: Path,
) -> None:
    """Two rows (kept/rejected) x three local textures (A_i, B_j, A_i')."""
    fig, axes = plt.subplots(
        len(examples),
        3,
        figsize=(10.0, 3.2 * len(examples) + 1.55),
        dpi=180,
    )
    if len(examples) == 1:
        axes = np.asarray([axes])
    column_titles = [
        "A: forward point i",
        "B: forward candidate j",
        "A: reverse result i'",
    ]
    for column, text in enumerate(column_titles):
        axes[0, column].set_title(text, fontsize=12, fontweight="bold", pad=10)

    for row, example in enumerate(examples):
        row_label = (
            "KEPT" if example["is_mutual"] else "REJECTED"
        )
        record = example
        patches = [
            (images["A"], record["u_a"], record["v_a"]),
            (images["B"], record["u_b"], record["v_b"]),
            (images["A"], record["u_a_reverse"], record["v_a_reverse"]),
        ]
        labels = [
            f"idx {record['idx_a_forward']}  ({record['u_a']:.1f}, {record['v_a']:.1f})",
            f"idx {record['idx_b_candidate']}  ({record['u_b']:.1f}, {record['v_b']:.1f})",
            f"idx {record['idx_a_reverse']}  ({record['u_a_reverse']:.1f}, {record['v_a_reverse']:.1f})",
        ]
        for column in range(3):
            image, u, v = patches[column]
            axes[row, column].imshow(_patch_with_cross(image, u, v))
            axes[row, column].axis("off")
            axes[row, column].text(
                0.5,
                -0.10,
                labels[column],
                transform=axes[row, column].transAxes,
                ha="center",
                va="top",
                fontsize=9,
            )
        axes[row, 0].text(
            -0.17,
            0.5,
            f"{row_label}\nHamming {record['hamming_forward']}",
            transform=axes[row, 0].transAxes,
            rotation=90,
            ha="right",
            va="center",
            fontsize=11,
            fontweight="bold",
            color=("#178C46" if example["is_mutual"] else "#BE2D2D"),
        )

    notation = (
        "Pixels around ORB keypoint centres; display is 3x nearest-neighbour. "
        "i -> j and j -> i' are both lower-index nearest-neighbour results. "
        "For the kept row i' = i, so the third patch is the same A location."
    )
    fig.text(0.5, 0.015, notation, ha="center", va="bottom", fontsize=8.5, color="#444444")
    fig.suptitle(
        "Local texture comparison for one retained and one removed candidate",
        fontsize=14,
        y=0.985,
    )
    fig.tight_layout(rect=(0.04, 0.055, 0.99, 0.955))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def plot_displacement_distribution(
    displacement_ab: np.ndarray,
    displacement_ac: np.ndarray,
    stats_ab: Mapping[str, Any],
    stats_ac: Mapping[str, Any],
    output_path: Path,
) -> None:
    """Full-range histogram (log y), near-zero zoom and empirical CDF."""
    ab = np.asarray(displacement_ab, dtype=np.float64)
    ac = np.asarray(displacement_ac, dtype=np.float64)
    maximum = max(float(ab.max()), float(ac.max()))
    full_bins = np.linspace(0.0, maximum, 31)
    zoom_limit = 60.0
    zoom_bins = np.linspace(0.0, zoom_limit, 13)
    colors = {"A-B": "#377eb8", "A-C": "#e07b39"}
    labels = {
        "A-B": f"A-B (12 frames), n={ab.size}, median={stats_ab['retained_displacement_px']['p50']:.2f} px",
        "A-C": f"A-C (37 frames), n={ac.size}, median={stats_ac['retained_displacement_px']['p50']:.2f} px",
    }

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.5), dpi=170)
    axes[0].hist(
        [ab, ac],
        bins=full_bins,
        color=[colors["A-B"], colors["A-C"]],
        alpha=0.55,
        label=[labels["A-B"], labels["A-C"]],
    )
    axes[0].set_yscale("log")
    axes[0].set_title("Full range (log counts)")
    axes[0].set_xlabel("Pixel displacement (px)")
    axes[0].set_ylabel("Retained matches (log scale)")
    axes[0].axvline(stats_ab["retained_displacement_px"]["p50"], color=colors["A-B"], ls="--", lw=1.2)
    axes[0].axvline(stats_ac["retained_displacement_px"]["p50"], color=colors["A-C"], ls="--", lw=1.2)
    axes[0].set_xlim(0, maximum * 1.03)

    zoom_counts = [ab[ab <= zoom_limit], ac[ac <= zoom_limit]]
    axes[1].hist(
        zoom_counts,
        bins=zoom_bins,
        color=[colors["A-B"], colors["A-C"]],
        alpha=0.55,
        label=["A-B", "A-C"],
    )
    axes[1].set_title("Zoom: 0-60 px")
    axes[1].set_xlabel("Pixel displacement (px)")
    axes[1].set_ylabel("Retained matches")
    axes[1].axvline(stats_ab["retained_displacement_px"]["p50"], color=colors["A-B"], ls="--", lw=1.2)
    axes[1].axvline(stats_ac["retained_displacement_px"]["p50"], color=colors["A-C"], ls="--", lw=1.2)
    text = (
        f"A-B >60 px: {int(np.sum(ab > zoom_limit))}\n"
        f"A-C >60 px: {int(np.sum(ac > zoom_limit))}"
    )
    axes[1].text(0.03, 0.97, text, transform=axes[1].transAxes, va="top", fontsize=9)

    for values, key in ((ab, "A-B"), (ac, "A-C")):
        ordered = np.sort(values)
        y = np.arange(1, ordered.size + 1, dtype=np.float64) / ordered.size
        axes[2].plot(ordered, y, color=colors[key], lw=1.7, label=labels[key])
        median = float(np.median(ordered))
        axes[2].axvline(median, color=colors[key], ls=":", lw=1.1)
    axes[2].set_title("Empirical CDF")
    axes[2].set_xlabel("Pixel displacement (px)")
    axes[2].set_ylabel("Cumulative fraction")
    axes[2].set_ylim(0, 1.02)
    axes[2].set_xlim(0, maximum * 1.03)
    axes[2].grid(alpha=0.18)
    axes[2].legend(fontsize=8, loc="lower right")

    fig.suptitle(
        "Distribution of retained-point displacement in original image coordinates "
        "(no collage offset)",
        fontsize=13,
        y=0.99,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
