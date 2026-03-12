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

### pipeline.py — One command to do it all

Runs all 5 steps (transcribe, extract frames, dedup, merge, summarize) in a single command. Intermediate artifacts are cached so re-runs skip completed steps.

```bash
uv run pipeline.py lecture.mp4
```

This creates a `lecture_notes/` directory with all intermediate files and the final `notes.md`.

```bash
# With all options
uv run pipeline.py lecture.mp4 -o my_notes/ --language-in fr --language-out French --whisper-model medium --model sonnet --no-slides
```

| Flag | Description |
|------|-------------|
| `-o, --output-dir` | Working/output directory (default: `<video_name>_notes/`) |
| `--language-in` | Whisper language code for transcription (e.g. `fr`, `en`). Auto-detected if omitted |
| `--language-out` | Language name for summarization output (default: `English`) |
| `--whisper-model` | Whisper model size: `tiny`, `base` (default), `small`, `medium`, `large` |
| `--model` | Claude model for summarization (default: `sonnet`) |
| `--threshold` | SSIM similarity % above which a frame is considered duplicate (default: 95) |
| `--no-slides` | Disable slide image embedding (enabled by default) |

#### Output directory structure

```
lecture_notes/
  transcript.txt      — timestamped transcript
  frames_raw/         — raw extracted frames (one per minute)
  frames/             — deduplicated frames
  merged.txt          — transcript merged with slides
  notes.md            — final presenter notes
  attachements/       — slide images (if slides enabled)
```

#### Caching and re-runs

The pipeline checks for existing artifacts and skips steps that are already done. If an artifact is missing, that step and all downstream steps re-run.

```
transcript.txt ─────────────────────┐
                                    ├──► merged.txt ──► notes.md
frames_raw/ ──► frames/ (dedup) ────┘
```

For example, deleting `frames/` re-runs dedup, merge, and summarize — but reuses the existing transcript and raw frames. To force re-transcription with a different model, delete `transcript.txt`.

### Manual step-by-step

You can also run each step individually:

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

## Model sizes

| Model | VRAM | Relative speed | Best for |
|-------|------|----------------|----------|
| tiny | ~1 GB | fastest | Quick drafts |
| base | ~1 GB | fast | General use |
| small | ~2 GB | moderate | Better accuracy |
| medium | ~5 GB | slow | High accuracy |
| large | ~10 GB | slowest | Best accuracy |
