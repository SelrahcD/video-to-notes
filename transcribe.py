#!/usr/bin/env python3
"""Extract transcript from a video file using OpenAI's Whisper model."""

import argparse
import sys

import whisper


def format_timestamp(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def main():
    parser = argparse.ArgumentParser(description="Extract transcript from a video file.")
    parser.add_argument("video", help="Path to the video file")
    parser.add_argument(
        "--model",
        default="base",
        choices=["tiny", "base", "small", "medium", "large"],
        help="Whisper model size (default: base)",
    )
    parser.add_argument("--language", default=None, help="Language code (e.g. 'en', 'fr'). Auto-detected if omitted.")
    parser.add_argument("-o", "--output", default=None, help="Output file path. Prints to stdout if omitted.")
    args = parser.parse_args()

    print(f"Loading Whisper '{args.model}' model...", file=sys.stderr)
    model = whisper.load_model(args.model)

    print(f"Transcribing '{args.video}'...", file=sys.stderr)
    result = model.transcribe(args.video, language=args.language, verbose=True)

    lines = []
    for segment in result["segments"]:
        start = format_timestamp(segment["start"])
        end = format_timestamp(segment["end"])
        text = segment["text"].strip()
        lines.append(f"[{start} -> {end}] {text}")

    output_text = "\n".join(lines)

    if args.output:
        with open(args.output, "w") as f:
            f.write(output_text)
        print(f"Transcript saved to '{args.output}'", file=sys.stderr)
    else:
        print(output_text)


if __name__ == "__main__":
    main()
