# Master Pipeline Script Design

## Goal

Add a `pipeline.py` master script that runs the entire video-to-notes pipeline in a single command, with smart caching of intermediate artifacts.

## Interface

```
uv run pipeline.py lecture.mp4 -o work_dir/ --language-in fr --language-out French --whisper-model medium --model sonnet --no-slides
```

### Arguments

| Argument | Default | Description |
|---|---|---|
| `video` (positional) | required | Input video file |
| `-o, --output-dir` | `<video_name>_notes/` | Working/output directory |
| `--language-in` | auto-detect | Whisper language code for transcription (e.g. `fr`, `en`). Auto-detected if omitted |
| `--language-out` | `English` | Language name for summarization output |
| `--whisper-model` | `base` | Whisper model size (`tiny`, `base`, `small`, `medium`, `large`) |
| `--model` | `sonnet` | Claude model for summarization |
| `--no-slides` | off (slides enabled by default) | Disable slide image embedding |

## Working Directory Structure

```
lecture_notes/
  transcript.txt      (step 1 — transcription)
  frames_raw/         (step 2 — raw extracted frames)
  frames/             (step 3 — deduplicated frames)
  merged.txt          (step 4 — transcript merged with slides)
  notes.md            (step 5 — final presenter notes)
  attachements/       (step 5, if slides enabled)
```

## Pipeline Steps

1. **Transcribe** — `uv run transcribe.py video --model <whisper-model> [--language <language-in>] -o transcript.txt`
2. **Extract frames** — `uv run extract_frames.py video -o frames_raw/`
3. **Dedup frames** — copy `frames_raw/` to `frames/`, then `uv run dedup_frames.py frames/`
4. **Merge** — `uv run merge_slides.py transcript.txt frames/ -o merged.txt`
5. **Summarize** — `uv run summarize_slides.py merged.txt frames/ -o notes.md --language <language-out> --model <model> --with-slides`

Steps 1 and 2 are independent and can run in parallel. Step 3 depends on step 2. Step 4 depends on steps 1 and 3. Step 5 depends on step 4.

When `--no-slides` is passed, the `--with-slides` flag is omitted from the summarize command.

## Cascading Invalidation

The dependency graph is:

```
1 (transcript.txt)  ──────────────────┐
                                      ├──► 4 (merged.txt) ──► 5 (notes.md)
2 (frames_raw/) ──► 3 (frames/) ─────┘
```

If a step's output is missing, that step and all downstream steps run. Existing upstream outputs are reused.

Artifact checks (a directory "exists" if it contains at least one `frame_*.png` file):
- Step 1: `transcript.txt` exists → skip
- Step 2: `frames_raw/` exists and non-empty → skip
- Step 3: `frames/` exists and non-empty → skip
- Step 4: `merged.txt` exists → skip
- Step 5: `notes.md` exists → skip

Caching is based on file existence only, not on parameter matching. If the user changes `--whisper-model`, they must delete `transcript.txt` to force re-transcription.

## Progress Reporting

The pipeline prints which step is currently running (e.g. `[1/5] Transcribing...`, `[3/5] Deduplicating frames...`) and which steps are skipped due to cached artifacts.

## Dedup Is Non-Destructive

Raw frames live in `frames_raw/`. Dedup copies `frames_raw/` to `frames/` and then removes duplicates from `frames/`. This means deleting `frames/` re-runs dedup without re-extracting frames from the video.

## Tech Stack

Python 3, stdlib only (`subprocess`, `shutil`, `argparse`, `pathlib`). Calls existing scripts via `subprocess` using `uv run`.
