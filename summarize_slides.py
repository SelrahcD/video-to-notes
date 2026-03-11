#!/usr/bin/env python3
"""Generate presenter notes from merged transcript and slide images using Claude."""

import argparse
import json
import re
import shutil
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
- For each slide, create exactly one level-2 heading (`## Descriptive Name`) that summarizes what the slide is about. Do NOT use the filename as the heading — write a human-readable name. Do NOT create additional `## ` headings — use `###` or deeper for any sub-sections within a slide.
- Under each heading, write bullet-point notes that are easy to scan at a glance while presenting. Be concise.
- Include all talking points from the transcript
- Add sub level for details or examples if needed, but keep the main bullet points high-level.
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
SLIDE_NAME_RE = re.compile(r"^slide:\s*(.+)$", re.MULTILINE)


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


def extract_slide_names(merged_text: str) -> list[str]:
    """Extract ordered slide filenames from merged transcript text."""
    return SLIDE_NAME_RE.findall(merged_text)


def insert_slide_images(markdown: str, slide_count: int) -> str:
    """Insert ![[attachements/slide-N.png]] after each ## heading."""
    lines = markdown.split("\n")
    result = []
    slide_idx = 0
    for line in lines:
        result.append(line)
        if line.startswith("## ") and slide_idx < slide_count:
            slide_idx += 1
            result.append(f"![[attachements/slide-{slide_idx}.png]]")
    return "\n".join(result)


def copy_slides_to_attachements(
    slide_names: list[str], frames_dir: Path, attachements_dir: Path
) -> None:
    """Copy frame files to attachements/ as slide-1.png, slide-2.png, etc."""
    attachements_dir.mkdir(parents=True, exist_ok=True)
    for i, name in enumerate(slide_names, start=1):
        src = frames_dir / name
        if not src.exists():
            log(f"Warning: frame not found: {src}")
            continue
        shutil.copy2(src, attachements_dir / f"slide-{i}.png")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate presenter notes from slides and transcript using Claude.")
    parser.add_argument("merged", help="Path to the merged transcript file (output of merge_slides.py)")
    parser.add_argument("frames_dir", help="Directory containing frame_*.png files")
    parser.add_argument("-o", "--output", default=None, help="Output .md file path. Prints to stdout if omitted.")
    parser.add_argument("--language", default="English", help="Language for the output (default: English)")
    parser.add_argument("--model", default="sonnet", help="Claude model to use (default: sonnet)")
    parser.add_argument("--with-slides", action="store_true", default=False,
                        help="Copy slide images to attachements/ and embed Obsidian image links in output.")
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

    if args.with_slides:
        merged_text = merged_path.read_text()
        slide_names = extract_slide_names(merged_text)

        if args.output:
            attachements_dir = Path(args.output).resolve().parent / "attachements"
        else:
            attachements_dir = Path.cwd() / "attachements"

        copy_slides_to_attachements(slide_names, frames_dir, attachements_dir)
        output = insert_slide_images(output, len(slide_names))

        heading_count = sum(1 for line in output.split("\n") if line.startswith("## "))
        if heading_count != len(slide_names):
            log(f"Warning: {heading_count} ## headings but {len(slide_names)} slides")

    if args.output:
        with open(args.output, "w") as f:
            f.write(output)
        log(f"Notes saved to '{args.output}'")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
