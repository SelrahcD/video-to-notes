# Slide Images in Notes Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `--with-slides` flag to `summarize_slides.py` that copies deduplicated slide images to an `attachements/` directory and inserts Obsidian image links after each `## ` heading in the generated Markdown.

**Architecture:** Post-processing approach — Claude generates Markdown as before, then Python parses the merged transcript for slide order, copies frames as `slide-N.png`, and inserts `![[attachements/slide-N.png]]` after each level-2 heading. The prompt is also updated to enforce exactly one `## ` per slide.

**Tech Stack:** Python 3 (stdlib only: `shutil`, `re`, `pathlib`, `argparse`)

---

## Chunk 1: Core Functions and Prompt Update

### Task 1: `extract_slide_names` — parse merged transcript for slide filenames

**Files:**
- Create: `tests/test_summarize_slides.py`
- Modify: `summarize_slides.py`

- [ ] **Step 1: Write the failing test**

In `tests/test_summarize_slides.py`:

```python
from summarize_slides import extract_slide_names


def test_extract_slide_names_from_merged_transcript():
    merged = (
        "---\n"
        "slide: frame_00:00:00.000.png\n"
        "[00:00:00.000 --> 00:00:05.000] hello\n"
        "\n"
        "---\n"
        "slide: frame_00:01:00.000.png\n"
        "[00:01:00.000 --> 00:01:05.000] world\n"
    )
    assert extract_slide_names(merged) == [
        "frame_00:00:00.000.png",
        "frame_00:01:00.000.png",
    ]


def test_extract_slide_names_empty_blocks():
    merged = (
        "---\n"
        "slide: frame_00:00:00.000.png\n"
        "\n"
        "---\n"
        "slide: frame_00:03:00.000.png\n"
    )
    assert extract_slide_names(merged) == [
        "frame_00:00:00.000.png",
        "frame_00:03:00.000.png",
    ]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_summarize_slides.py::test_extract_slide_names_from_merged_transcript -v`
Expected: FAIL with `ImportError` (function does not exist yet)

- [ ] **Step 3: Write minimal implementation**

Add to `summarize_slides.py` (after the existing `SLIDE_RE` / imports section):

```python
SLIDE_NAME_RE = re.compile(r"^slide:\s*(.+)$", re.MULTILINE)


def extract_slide_names(merged_text: str) -> list[str]:
    """Extract ordered slide filenames from merged transcript text."""
    return SLIDE_NAME_RE.findall(merged_text)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_summarize_slides.py -v -k extract`
Expected: 2 PASS

- [ ] **Step 5: Commit**

```bash
git add tests/test_summarize_slides.py summarize_slides.py
git commit -m "feat: add extract_slide_names function"
```

---

### Task 2: `insert_slide_images` — inject image links after `## ` headings

**Files:**
- Modify: `tests/test_summarize_slides.py`
- Modify: `summarize_slides.py`

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_summarize_slides.py`:

```python
from summarize_slides import insert_slide_images


def test_insert_slide_images_basic():
    markdown = (
        "# Training Title\n"
        "\n"
        "## First Slide\n"
        "\n"
        "- point one\n"
        "\n"
        "## Second Slide\n"
        "\n"
        "- point two\n"
    )
    result = insert_slide_images(markdown, 2)
    expected = (
        "# Training Title\n"
        "\n"
        "## First Slide\n"
        "![[attachements/slide-1.png]]\n"
        "\n"
        "- point one\n"
        "\n"
        "## Second Slide\n"
        "![[attachements/slide-2.png]]\n"
        "\n"
        "- point two\n"
    )
    assert result == expected


def test_insert_slide_images_ignores_h1_and_h3():
    markdown = (
        "# Title\n"
        "\n"
        "## Slide One\n"
        "\n"
        "### Sub-section\n"
        "\n"
        "- detail\n"
    )
    result = insert_slide_images(markdown, 1)
    expected = (
        "# Title\n"
        "\n"
        "## Slide One\n"
        "![[attachements/slide-1.png]]\n"
        "\n"
        "### Sub-section\n"
        "\n"
        "- detail\n"
    )
    assert result == expected


def test_insert_slide_images_more_headings_than_slides():
    markdown = (
        "# Title\n"
        "\n"
        "## Slide One\n"
        "\n"
        "## Slide Two\n"
        "\n"
        "## Slide Three\n"
    )
    result = insert_slide_images(markdown, 2)
    expected = (
        "# Title\n"
        "\n"
        "## Slide One\n"
        "![[attachements/slide-1.png]]\n"
        "\n"
        "## Slide Two\n"
        "![[attachements/slide-2.png]]\n"
        "\n"
        "## Slide Three\n"
    )
    assert result == expected


def test_insert_slide_images_more_slides_than_headings():
    markdown = (
        "# Title\n"
        "\n"
        "## Only Slide\n"
        "\n"
        "- content\n"
    )
    result = insert_slide_images(markdown, 3)
    expected = (
        "# Title\n"
        "\n"
        "## Only Slide\n"
        "![[attachements/slide-1.png]]\n"
        "\n"
        "- content\n"
    )
    assert result == expected
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_summarize_slides.py -v -k insert`
Expected: FAIL with `ImportError`

- [ ] **Step 3: Write minimal implementation**

Add to `summarize_slides.py`:

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_summarize_slides.py -v -k insert`
Expected: 4 PASS

- [ ] **Step 5: Commit**

```bash
git add tests/test_summarize_slides.py summarize_slides.py
git commit -m "feat: add insert_slide_images function"
```

---

### Task 3: `copy_slides_to_attachements` — copy frame files as slide-N.png

**Files:**
- Modify: `tests/test_summarize_slides.py`
- Modify: `summarize_slides.py`

- [ ] **Step 1: Write the failing test**

Append to `tests/test_summarize_slides.py`:

```python
from summarize_slides import copy_slides_to_attachements


def test_copy_slides_to_attachements(tmp_path):
    # Create fake frame files
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    (frames_dir / "frame_00:00:00.000.png").write_bytes(b"img1")
    (frames_dir / "frame_00:01:00.000.png").write_bytes(b"img2")

    slide_names = ["frame_00:00:00.000.png", "frame_00:01:00.000.png"]
    attachements_dir = tmp_path / "output" / "attachements"

    copy_slides_to_attachements(slide_names, frames_dir, attachements_dir)

    assert (attachements_dir / "slide-1.png").read_bytes() == b"img1"
    assert (attachements_dir / "slide-2.png").read_bytes() == b"img2"


def test_copy_slides_missing_frame_still_gets_link(tmp_path, capsys):
    """Even when a frame is missing, insert_slide_images still inserts the link."""
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    (frames_dir / "frame_00:00:00.000.png").write_bytes(b"img1")

    slide_names = ["frame_00:00:00.000.png", "frame_00:99:00.000.png"]
    attachements_dir = tmp_path / "attachements"

    copy_slides_to_attachements(slide_names, frames_dir, attachements_dir)

    markdown = "# Title\n\n## Slide One\n\n## Slide Two\n"
    result = insert_slide_images(markdown, len(slide_names))
    assert "![[attachements/slide-1.png]]" in result
    assert "![[attachements/slide-2.png]]" in result


def test_copy_slides_missing_frame_skips_and_warns(tmp_path, capsys):
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    (frames_dir / "frame_00:00:00.000.png").write_bytes(b"img1")

    slide_names = ["frame_00:00:00.000.png", "frame_00:99:00.000.png"]
    attachements_dir = tmp_path / "attachements"

    copy_slides_to_attachements(slide_names, frames_dir, attachements_dir)

    assert (attachements_dir / "slide-1.png").read_bytes() == b"img1"
    assert not (attachements_dir / "slide-2.png").exists()
    captured = capsys.readouterr()
    assert "frame_00:99:00.000.png" in captured.err
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_summarize_slides.py -v -k copy`
Expected: FAIL with `ImportError`

- [ ] **Step 3: Write minimal implementation**

Add imports at top of `summarize_slides.py`:

```python
import shutil
```

Add function:

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_summarize_slides.py -v -k copy`
Expected: 2 PASS

- [ ] **Step 5: Commit**

```bash
git add tests/test_summarize_slides.py summarize_slides.py
git commit -m "feat: add copy_slides_to_attachements function"
```

---

### Task 4: Update `PROMPT_TEMPLATE` to enforce one `## ` per slide

**Files:**
- Modify: `summarize_slides.py`

- [ ] **Step 1: Update the prompt**

In `summarize_slides.py`, in `PROMPT_TEMPLATE`, find the line containing "For each slide, create a level-2 heading" and replace it with:

```
- For each slide, create exactly one level-2 heading (`## Descriptive Name`) that summarizes what the slide is about. Do NOT use the filename as the heading — write a human-readable name. Do NOT create additional `## ` headings — use `###` or deeper for any sub-sections within a slide.
```

- [ ] **Step 2: Run all tests to verify nothing broke**

Run: `python -m pytest tests/test_summarize_slides.py -v`
Expected: All PASS

- [ ] **Step 3: Commit**

```bash
git add summarize_slides.py
git commit -m "feat: update prompt to enforce one ## heading per slide"
```

---

## Chunk 2: CLI Integration

### Task 5: Wire `--with-slides` into `main()`

**Files:**
- Modify: `summarize_slides.py` (the `main()` function)

- [ ] **Step 1: Add `--with-slides` argument to argparse**

In `main()`, after the `parser.add_argument("--model", ...)` line, add:

```python
parser.add_argument("--with-slides", action="store_true", default=False,
                    help="Copy slide images to attachements/ and embed Obsidian image links in output.")
```

- [ ] **Step 2: Add post-processing logic after `strip_progress_lines`**

After the `output = strip_progress_lines(raw_output)` line, add:

```python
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
```

- [ ] **Step 3: Run all tests**

Run: `python -m pytest tests/test_summarize_slides.py -v`
Expected: All PASS

- [ ] **Step 4: Manual smoke test (dry run)**

Run: `python summarize_slides.py --help`
Expected: `--with-slides` appears in help output.

- [ ] **Step 5: Commit**

```bash
git add summarize_slides.py
git commit -m "feat: wire --with-slides flag into main()"
```
