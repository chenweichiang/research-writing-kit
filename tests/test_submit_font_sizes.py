"""tools/submit/font_sizes.py: offline tests on synthetic PDFs."""
import pytest

from conftest import load_tool, run_tool

fitz = pytest.importorskip("pymupdf")


def make_pdf(path, pages):
    """pages: list of [(text, size), ...] per page."""
    d = fitz.open()
    for spans in pages:
        p = d.new_page(width=595, height=842)
        y = 72
        for text, size in spans:
            p.insert_text((72, y), text, fontsize=size)
            y += size * 2
    d.save(str(path))


def test_flags_text_below_the_minimum(tmp_path):
    # A readiness check once judged "12 pt" compliant from the body text alone; the tables,
    # the reference list and the text inside figures were 8 to 11 pt.
    pdf = tmp_path / "d.pdf"
    make_pdf(pdf, [[("Body text at twelve points " * 3, 12), ("Table cell at ten", 10)],
                   [("More body text " * 4, 12), ("Reference list entry", 9)]])
    fs = load_tool("submit/font_sizes.py")
    chars, pages, sample = fs.measure(str(pdf))
    assert set(chars) == {12.0, 10.0, 9.0}
    assert pages[9.0] == {2} and "Reference" in sample[9.0]
    r = run_tool("submit/font_sizes.py", pdf, "--min", "12")
    assert r.returncode == 1, r.stdout + r.stderr
    assert "below" in r.stdout and "Table cell" in r.stdout


def test_skip_first_and_all_compliant(tmp_path):
    pdf = tmp_path / "d.pdf"
    make_pdf(pdf, [[("Cover page small print", 8)], [("Body text " * 5, 12)]])
    assert run_tool("submit/font_sizes.py", pdf, "--min", "12").returncode == 1
    r = run_tool("submit/font_sizes.py", pdf, "--min", "12", "--skip-first", "1")
    assert r.returncode == 0, r.stdout
    assert "meet the minimum" in r.stdout


def test_no_text_layer(tmp_path):
    pdf = tmp_path / "scan.pdf"
    d = fitz.open()
    d.new_page()
    d.save(str(pdf))
    r = run_tool("submit/font_sizes.py", pdf)
    assert r.returncode == 2 and "no text" in r.stdout.lower()


def test_page_ranges():
    fs = load_tool("submit/font_sizes.py")
    assert fs.ranges({1, 2, 3, 5, 7, 8}) == "1-3, 5, 7-8"
