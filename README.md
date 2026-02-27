# video-to-text

Extract transcripts and slides from video files, and generate presenter notes.

## Prerequisites

### uv (Python manager)

[uv](https://docs.astral.sh/uv/) is a fast Python package and project manager. It handles Python installation, virtual environments, and dependencies in one tool.

```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# or with Homebrew
brew install uv
```

### ffmpeg

Required for extracting audio from video files.

```bash
brew install ffmpeg
```

### Claude Code

Required for `summarize_slides.py`. Install from [Claude Code docs](https://docs.anthropic.com/en/docs/claude-code).

```bash
npm install -g @anthropic-ai/claude-code
```

## Install

```bash
uv venv
uv pip install -r requirements.txt
```

## Scripts

### transcribe.py — Extract timestamped transcript

```bash
uv run transcribe.py video.mp4
```

Output format:

```
[00:00:00.000 -> 00:00:05.200] First sentence of the transcript.
[00:00:05.200 -> 00:00:12.800] Second sentence continues here.
```

| Flag | Description |
|------|-------------|
| `--model` | Whisper model size: `tiny`, `base` (default), `small`, `medium`, `large` |
| `--language` | Language code (e.g. `en`, `fr`). Auto-detected if omitted |
| `-o, --output` | Output file path. Prints to stdout if omitted |

### extract_frames.py — Extract screenshots from video

Extracts one frame per interval (default: every 60 seconds) using ffmpeg.

```bash
uv run extract_frames.py video.mp4 -o frames
```

| Flag | Description |
|------|-------------|
| `-o, --output-dir` | Output directory (default: `./frames`) |
| `--interval` | Seconds between frames (default: 60) |

### dedup_frames.py — Remove duplicate frames

Compares consecutive frames using SSIM and removes near-duplicates, keeping only frames where the slide changed.

```bash
uv run dedup_frames.py frames --threshold 95
```

| Flag | Description |
|------|-------------|
| `--threshold` | Similarity percentage above which a frame is considered a duplicate (default: 95) |

### merge_slides.py — Merge transcript with slides

Assigns each transcript line to the slide that was visible at that time, producing a text file with slide separators.

```bash
uv run merge_slides.py transcript.txt frames/ -o merged.txt
```

| Flag | Description |
|------|-------------|
| `-o, --output` | Output file path. Prints to stdout if omitted |

### summarize_slides.py — Generate presenter notes

Uses Claude to produce skimmable Markdown presenter notes from the merged transcript and slide images. Requires [Claude Code](https://docs.anthropic.com/en/docs/claude-code) CLI.

```bash
uv run summarize_slides.py merged.txt frames/ -o notes.md
```

| Flag | Description |
|------|-------------|
| `-o, --output` | Output `.md` file path. Prints to stdout if omitted |
| `--language` | Language for the output (default: `English`) |
| `--model` | Claude model to use (default: `sonnet`) |

### Examples

```bash
# Transcribe to stdout
uv run transcribe.py lecture.mp4

# Save transcript to file with a larger model
uv run transcribe.py lecture.mp4 --model medium -o transcript.txt

# Extract slides: one frame per minute, then remove duplicates
uv run extract_frames.py lecture.mp4 -o frames
uv run dedup_frames.py frames

# Merge transcript with slides
uv run merge_slides.py transcript.txt frames/ -o merged.txt

# Generate presenter notes
uv run summarize_slides.py merged.txt frames/ -o notes.md
```

## Full pipeline

From a video file to presenter notes in 5 steps:

```bash
# 1. Transcribe the video
uv run transcribe.py lecture.mp4 --model medium --output transcript.txt

# 2. Extract one frame per minute
uv run extract_frames.py lecture.mp4 --output-dir frames

# 3. Remove duplicate frames (keeps only slide changes)
uv run dedup_frames.py frames

# 4. Merge transcript with slide images
uv run merge_slides.py transcript.txt frames/ --output merged.txt

# 5. Generate presenter notes (requires Claude Code)
uv run summarize_slides.py merged.txt frames/ --language French --output notes.md
```

Steps 1 and 2 are independent and can run in parallel. Each subsequent step depends on the previous one:

```
video.mp4
  ├── transcribe.py ──────► transcript.txt ─┐
  └── extract_frames.py ──► frames/ ────────┤
                                            │
                  dedup_frames.py ◄─────────┘ (uses frames/)
                        │
                        ▼
                  merge_slides.py ──► merged.txt
                        │
                        ▼
               summarize_slides.py ──► notes.md
```

## Model sizes

| Model | VRAM | Relative speed | Best for |
|-------|------|----------------|----------|
| tiny | ~1 GB | fastest | Quick drafts |
| base | ~1 GB | fast | General use |
| small | ~2 GB | moderate | Better accuracy |
| medium | ~5 GB | slow | High accuracy |
| large | ~10 GB | slowest | Best accuracy |
