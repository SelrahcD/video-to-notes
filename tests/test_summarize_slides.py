from summarize_slides import extract_slide_names, insert_slide_images, copy_slides_to_attachements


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


def test_copy_slides_to_attachements(tmp_path):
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
