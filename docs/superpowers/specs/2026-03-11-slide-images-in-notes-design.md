# Slide Images in Generated Notes

## Problem

When reviewing generated presenter notes, there is no visual reference to what each slide looks like. The user must cross-reference the notes with the original slide images manually.

## Solution

Add a `--with-slides` flag to `summarize_slides.py` that embeds slide images in the generated Markdown using Obsidian-style image links (`![[attachements/slide-1.png]]`).

## CLI Interface

- New flag: `--with-slides` (boolean, default `False`)
- When combined with `-o notes.md`: creates `attachements/` as a sibling directory to the output file
- When used without `-o` (stdout mode): prints Markdown to stdout and creates `attachements/` in the current working directory

## Prompt Change

Add an explicit constraint to the Claude prompt: exactly one `## ` heading per slide, no extra level-2 headings. Use `###` or deeper for any sub-sections within a slide. This ensures a reliable 1:1 positional mapping between `## ` headings and slides.

## Post-Processing Logic

After receiving Claude's output, the script performs three steps:

### 1. Extract slide order from merged transcript

Parse the merged transcript file for `slide: frame_*.png` lines to build an ordered list of slide filenames. This gives the canonical slide ordering.

### 2. Copy slides to attachements/

For each slide in order:
- Copy `frames_dir/frame_HH:MM:SS.mmm.png` to `attachements/slide-N.png` (N starting at 1)
- Use `shutil.copy2` to preserve metadata
- Create the directory with `os.makedirs(exist_ok=True)`

### 3. Insert image links into Markdown

Scan Claude's output line by line. For each `## ` heading (level-2 only), insert `![[attachements/slide-N.png]]` on the line immediately after it, incrementing N for each heading found. The `# ` title heading (level-1) is skipped.

## Example Output

```markdown
# Training Topic Title

## Introduction to the Framework
![[attachements/slide-1.png]]

- Key concept explained here
- Another talking point

> [!important]
> Critical takeaway

## Architecture Overview
![[attachements/slide-2.png]]

- Component A handles X
  - Detail about A
- Component B handles Y
```

## Directory Layout (with -o)

```
path/to/notes.md
path/to/attachements/
  slide-1.png
  slide-2.png
  slide-3.png
  ...
```

## Directory Layout (without -o, stdout mode)

```
./attachements/
  slide-1.png
  slide-2.png
  ...
```

Markdown is printed to stdout.

## Edge Cases

- `--with-slides` without frames: if a slide file referenced in the merged transcript does not exist in `frames_dir`, log a warning to stderr and skip that image (still insert the link for consistency, so the user knows one is missing)
- Mismatch between `## ` count and slide count: log a warning to stderr if they differ, but proceed with as many mappings as possible
