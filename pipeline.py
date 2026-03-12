#!/usr/bin/env python3
"""Master pipeline: video → presenter notes in a single command."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def dir_has_frames(directory: Path) -> bool:
    """Check if a directory exists and contains at least one frame_*.png file."""
    return directory.is_dir() and any(directory.glob("frame_*.png"))


def run(cmd: list[str]) -> None:
    """Run a subprocess, forwarding stderr, and exit on failure."""
    result = subprocess.run(cmd)
    if result.returncode != 0:
        log(f"Command failed (exit {result.returncode}): {' '.join(cmd)}")
        sys.exit(result.returncode)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the full video-to-notes pipeline.")
    parser.add_argument("video", help="Path to the input video file")
    parser.add_argument("-o", "--output-dir", default=None,
                        help="Working/output directory (default: <video_name>_notes/)")
    parser.add_argument("--language-in", default=None,
                        help="Whisper language code for transcription (e.g. fr, en). Auto-detected if omitted.")
    parser.add_argument("--language-out", default="English",
                        help="Language name for summarization output (default: English)")
    parser.add_argument("--whisper-model", default="base",
                        help="Whisper model size (default: base)")
    parser.add_argument("--model", default="sonnet",
                        help="Claude model for summarization (default: sonnet)")
    parser.add_argument("--threshold", type=int, default=95,
                        help="SSIM similarity %% above which a frame is considered duplicate (default: 95)")
    parser.add_argument("--no-slides", action="store_true", default=False,
                        help="Disable slide image embedding (enabled by default)")
    args = parser.parse_args()

    video = Path(args.video).resolve()
    if not video.is_file():
        log(f"Error: video file not found: {video}")
        sys.exit(1)

    # Determine working directory
    if args.output_dir:
        work_dir = Path(args.output_dir).resolve()
    else:
        work_dir = Path.cwd() / f"{video.stem}_notes"
    work_dir.mkdir(parents=True, exist_ok=True)

    # Artifact paths
    transcript = work_dir / "transcript.txt"
    frames_raw = work_dir / "frames_raw"
    frames = work_dir / "frames"
    merged = work_dir / "merged.txt"
    notes = work_dir / "notes.md"

    # Determine which steps need to run (cascading invalidation)
    # Dependency graph:
    #   1 (transcript) ─────────────────┐
    #                                   ├──► 4 (merged) ──► 5 (notes)
    #   2 (frames_raw) ──► 3 (frames) ──┘

    need_transcribe = not transcript.is_file()
    need_extract = not dir_has_frames(frames_raw)
    need_dedup = need_extract or not dir_has_frames(frames)
    need_merge = need_transcribe or need_dedup or not merged.is_file()
    need_summarize = need_merge or not notes.is_file()

    # Step 1: Transcribe
    if need_transcribe:
        log("[1/5] Transcribing...")
        cmd = ["uv", "run", "transcribe.py", str(video),
               "--model", args.whisper_model, "-o", str(transcript)]
        if args.language_in:
            cmd.extend(["--language", args.language_in])
        run(cmd)
    else:
        log("[1/5] Transcribing... skipped (cached)")

    # Step 2: Extract frames
    if need_extract:
        log("[2/5] Extracting frames...")
        run(["uv", "run", "extract_frames.py", str(video), "-o", str(frames_raw)])
    else:
        log("[2/5] Extracting frames... skipped (cached)")

    # Step 3: Dedup frames
    if need_dedup:
        log("[3/5] Deduplicating frames...")
        if frames.exists():
            shutil.rmtree(frames)
        shutil.copytree(frames_raw, frames)
        run(["uv", "run", "dedup_frames.py", str(frames),
             "--threshold", str(args.threshold)])
    else:
        log("[3/5] Deduplicating frames... skipped (cached)")

    # Step 4: Merge transcript with slides
    if need_merge:
        log("[4/5] Merging transcript with slides...")
        run(["uv", "run", "merge_slides.py", str(transcript), str(frames),
             "-o", str(merged)])
    else:
        log("[4/5] Merging transcript with slides... skipped (cached)")

    # Step 5: Summarize
    if need_summarize:
        log("[5/5] Generating notes...")
        cmd = ["uv", "run", "summarize_slides.py", str(merged), str(frames),
               "-o", str(notes), "--language", args.language_out,
               "--model", args.model]
        if not args.no_slides:
            cmd.append("--with-slides")
        run(cmd)
    else:
        log("[5/5] Generating notes... skipped (cached)")

    log(f"\nDone! Output in {work_dir}")


if __name__ == "__main__":
    main()
