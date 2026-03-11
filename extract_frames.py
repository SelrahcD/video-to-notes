#!/usr/bin/env python3
"""Extract one frame per interval from a video file using ffmpeg."""

import argparse
import subprocess
import sys
from pathlib import Path


def get_duration(video: str) -> float:
    result = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            video,
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0 or not result.stdout.strip():
        sys.exit(f"Error: could not read duration from '{video}'. Check that the file exists and ffprobe is installed.\n{result.stderr.strip()}")
    return float(result.stdout.strip())


def seconds_to_timestamp(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def extract_frames(video: str, output_dir: Path, interval: int) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    duration = get_duration(video)
    print(f"Video duration: {seconds_to_timestamp(duration)}", file=sys.stderr)

    t = 0.0
    frame_count = 0
    while t < duration:
        timestamp = seconds_to_timestamp(t)
        output_file = output_dir / f"frame_{timestamp}.png"

        print(f"Extracting frame at {timestamp}...", file=sys.stderr)
        subprocess.run(
            [
                "ffmpeg",
                "-ss", str(t),
                "-i", video,
                "-frames:v", "1",
                "-y",
                "-loglevel", "error",
                str(output_file),
            ],
            check=True,
        )
        frame_count += 1
        t += interval

    print(f"Extracted {frame_count} frames to {output_dir}", file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract frames from a video at regular intervals.")
    parser.add_argument("video", help="Path to the video file")
    parser.add_argument("-o", "--output-dir", default="./frames", help="Output directory (default: ./frames)")
    parser.add_argument("--interval", type=int, default=60, help="Seconds between frames (default: 60)")
    args = parser.parse_args()

    extract_frames(args.video, Path(args.output_dir), args.interval)


if __name__ == "__main__":
    main()
