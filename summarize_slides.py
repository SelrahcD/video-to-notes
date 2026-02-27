#!/usr/bin/env python3
"""Generate presenter notes from merged transcript and slide images using Claude."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

PROMPT_TEMPLATE = """\
You are a training preparation assistant. Your job is to produce concise, skimmable presenter notes in Markdown format.

## Input

- Merged transcript file: {merged_path}
- Slide images directory: {frames_dir}

## Instructions

1. Read the merged transcript file. It contains blocks separated by `---` lines, each starting with `slide: <filename>`. The transcript lines for that slide follow.
2. For each slide block, use the Task tool to spawn a subagent that reads the corresponding image file from the frames directory and describes what the slide shows visually. Run these subagents in parallel when possible.
3. Once you have all image descriptions and transcript text, produce a single Markdown document following the output format below.

## Progress reporting

You MUST output progress lines to help the user track what is happening. These lines use a specific format and are interleaved with your markdown output.

- After reading the merged file, output: `[PROGRESS] Read transcript: N slides found`
- After each batch of image analyses completes, output: `[PROGRESS] Analyzed images: N/TOTAL`
- Before writing notes for each slide, output: `[PROGRESS] Writing slide N/TOTAL: <slide title>`
- At the very end, output: `[PROGRESS] Done`

These progress lines MUST appear in your text output, on their own lines. They will be stripped from the final document.

## Output format

- Start with a level-1 heading (`# Title`) that captures the overall training topic. Infer it from the content.
- For each slide, create a level-2 heading (`## Descriptive Name`) that summarizes what the slide is about. Do NOT use the filename as the heading — write a human-readable name.
- Under each heading, write bullet-point notes that are easy to scan at a glance while presenting. Be concise.
- Use Obsidian callouts to draw attention to specific types of content:
  - `> [!important]` for key concepts or takeaways the presenter must emphasize
  - `> [!question]` for questions to ask the audience or discussion prompts
  - `> [!warning]` for common mistakes, pitfalls, or caveats to mention
- Not every slide needs every callout type. Use them only when relevant.
- Write in {language}.
- Output ONLY the Markdown content (with the [PROGRESS] lines), no other preamble or explanation.
"""

PROGRESS_RE = re.compile(r"^\[PROGRESS\]\s*(.+)$", re.MULTILINE)
WRITING_SLIDE_RE = re.compile(r"Writing slide\s*(\d+)/(\d+):\s*(.+)")


def log(msg: str, end: str = "\n") -> None:
    print(msg, end=end, file=sys.stderr, flush=True)


def progress_bar(current: int, total: int, width: int = 20) -> str:
    if total == 0:
        return f"[{'?' * width}]"
    filled = int(width * current / total)
    bar = "#" * filled + "-" * (width - filled)
    pct = int(100 * current / total)
    return f"[{bar}] {pct:3d}%"


def parse_stream(process: subprocess.Popen) -> str:
    """Parse stream-json output, display progress, and return final markdown."""
    text_buffer = ""
    final_result = None

    for raw_line in process.stdout:
        line = raw_line.strip()
        if not line:
            continue

        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            continue

        msg_type = data.get("type")

        # Final result — contains the complete output text
        if msg_type == "result":
            final_result = data.get("result", "")
            continue

        # Only process stream events from the main agent
        if msg_type != "stream_event":
            continue
        if data.get("parent_tool_use_id") is not None:
            continue

        inner = data.get("event", {})
        event_type = inner.get("type")

        # Track tool use to show activity
        if event_type == "content_block_start":
            block = inner.get("content_block", {})
            if block.get("type") == "tool_use":
                tool_name = block.get("name", "")
                if tool_name == "Read":
                    log(f"  Reading file...")
                elif tool_name == "Task":
                    log(f"  Spawning subagent...")

        # Collect text deltas and check for progress lines
        delta = inner.get("delta", {})
        if delta.get("type") != "text_delta":
            continue

        chunk = delta.get("text", "")
        text_buffer += chunk

        # Process complete lines in the buffer
        while "\n" in text_buffer:
            line_text, text_buffer = text_buffer.split("\n", 1)
            handle_progress_line(line_text.strip())

    # Handle any remaining text
    if text_buffer.strip():
        handle_progress_line(text_buffer.strip())

    return final_result if final_result is not None else ""


def handle_progress_line(line: str) -> None:
    """Check a line for progress markers and display them."""
    match = PROGRESS_RE.match(line)
    if not match:
        return

    msg = match.group(1)
    writing_match = WRITING_SLIDE_RE.match(msg)

    if writing_match:
        current = int(writing_match.group(1))
        total = int(writing_match.group(2))
        title = writing_match.group(3).strip()
        bar = progress_bar(current, total)
        log(f"\r  {bar} Slide {current}/{total}: {title:<50}", end="")
    elif msg.strip() == "Done":
        log(f"\r  {progress_bar(1, 1)} Complete!{' ' * 50}")
    else:
        log(f"  {msg}")


def strip_progress_lines(text: str) -> str:
    """Remove [PROGRESS] lines from final markdown output."""
    lines = text.split("\n")
    return "\n".join(line for line in lines if not PROGRESS_RE.match(line.strip()))


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate presenter notes from slides and transcript using Claude.")
    parser.add_argument("merged", help="Path to the merged transcript file (output of merge_slides.py)")
    parser.add_argument("frames_dir", help="Directory containing frame_*.png files")
    parser.add_argument("-o", "--output", default=None, help="Output .md file path. Prints to stdout if omitted.")
    parser.add_argument("--language", default="English", help="Language for the output (default: English)")
    parser.add_argument("--model", default="sonnet", help="Claude model to use (default: sonnet)")
    args = parser.parse_args()

    merged_path = Path(args.merged).resolve()
    frames_dir = Path(args.frames_dir).resolve()

    if not merged_path.is_file():
        log(f"Error: merged transcript file not found: {merged_path}")
        sys.exit(1)
    if not frames_dir.is_dir():
        log(f"Error: frames directory not found: {frames_dir}")
        sys.exit(1)

    prompt = PROMPT_TEMPLATE.format(
        merged_path=merged_path,
        frames_dir=frames_dir,
        language=args.language,
    )

    cmd = [
        "claude",
        "-p",
        prompt,
        "--model", args.model,
        "--output-format", "stream-json",
        "--verbose",
        "--include-partial-messages",
        "--allowedTools", "Read Task",
        "--add-dir", str(frames_dir),
    ]

    log(f"Generating notes with Claude ({args.model})...")
    log(f"--- Prompt ---\n{prompt}\n--- End prompt ---")
    process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)

    raw_output = parse_stream(process)
    process.wait()

    if process.returncode != 0:
        log(f"\nClaude exited with code {process.returncode}")
        sys.exit(process.returncode)

    output = strip_progress_lines(raw_output)

    if args.output:
        with open(args.output, "w") as f:
            f.write(output)
        log(f"Notes saved to '{args.output}'")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
