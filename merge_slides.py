#!/usr/bin/env python3
"""Merge timestamped transcript with deduplicated slide images."""

import argparse
import re
import sys
from pathlib import Path


def timestamp_to_seconds(ts: str) -> float:
    h, m, s = ts.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def parse_transcript(path: Path) -> list[tuple[float, str]]:
    pattern = re.compile(r"\[(\d{2}:\d{2}:\d{2}\.\d{3})")
    lines = []
    for line in path.read_text().splitlines():
        match = pattern.match(line)
        if match:
            lines.append((timestamp_to_seconds(match.group(1)), line))
    return lines


def list_slides(frames_dir: Path) -> list[tuple[float, str]]:
    pattern = re.compile(r"frame_(\d{2}:\d{2}:\d{2}\.\d{3})\.png")
    slides = []
    for f in sorted(frames_dir.glob("frame_*.png")):
        match = pattern.match(f.name)
        if match:
            slides.append((timestamp_to_seconds(match.group(1)), f.name))
    return slides


def merge(transcript_lines: list[tuple[float, str]], slides: list[tuple[float, str]]) -> str:
    blocks = []
    for i, (slide_time, slide_name) in enumerate(slides):
        next_time = slides[i + 1][0] if i + 1 < len(slides) else float("inf")
        matched = [line for start, line in transcript_lines if slide_time <= start < next_time]
        block = f"---\nslide: {slide_name}\n"
        if matched:
            block += "\n" + "\n".join(matched)
        blocks.append(block)
    return "\n".join(blocks) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge transcript with slide images.")
    parser.add_argument("transcript", help="Path to the transcript file")
    parser.add_argument("frames_dir", help="Directory containing frame_*.png files")
    parser.add_argument("-o", "--output", default=None, help="Output file path. Prints to stdout if omitted.")
    args = parser.parse_args()

    transcript_lines = parse_transcript(Path(args.transcript))
    slides = list_slides(Path(args.frames_dir))

    if not slides:
        print("No frame_*.png files found in the frames directory.", file=sys.stderr)
        sys.exit(1)

    result = merge(transcript_lines, slides)

    if args.output:
        with open(args.output, "w") as f:
            f.write(result)
        print(f"Merged output saved to '{args.output}'", file=sys.stderr)
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
