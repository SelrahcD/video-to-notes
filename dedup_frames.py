#!/usr/bin/env python3
"""Remove near-duplicate frames by comparing consecutive images with SSIM."""

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity as ssim


def load_image_gray(path: Path) -> np.ndarray:
    return np.array(Image.open(path).convert("L"))


def dedup_frames(directory: Path, threshold: float) -> None:
    frames = sorted(directory.glob("frame_*.png"))

    if len(frames) < 2:
        print(f"Found {len(frames)} frame(s), nothing to deduplicate.", file=sys.stderr)
        return

    print(f"Found {len(frames)} frames. Threshold: {threshold}%", file=sys.stderr)

    prev_image = load_image_gray(frames[0])
    kept = 1
    removed = 0

    for frame in frames[1:]:
        current_image = load_image_gray(frame)
        similarity = ssim(prev_image, current_image) * 100

        if similarity >= threshold:
            print(f"Removing {frame.name} (similarity: {similarity:.1f}%)", file=sys.stderr)
            frame.unlink()
            removed += 1
        else:
            print(f"Keeping  {frame.name} (similarity: {similarity:.1f}%)", file=sys.stderr)
            prev_image = current_image
            kept += 1

    print(f"\nDone: kept {kept}, removed {removed}", file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(description="Remove near-duplicate frames using SSIM comparison.")
    parser.add_argument("directory", help="Directory containing frame_*.png files")
    parser.add_argument("--threshold", type=float, default=95, help="Similarity threshold %% (default: 95)")
    args = parser.parse_args()

    dedup_frames(Path(args.directory), args.threshold)


if __name__ == "__main__":
    main()
