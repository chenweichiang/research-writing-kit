"""tools/residue/ai_residue_scan, and its use in version_check and regress."""
import json
import subprocess
import time
import zipfile

import pytest
from conftest import load_tool, run_tool

ar = load_tool("residue/ai_residue_scan.py")


def levels(text, ext=".md", genre="paper"):
    return [(h["level"], h["category"]) for h in ar.scan_text(text + "\n", ext, genre)]


def fails(text, **kw):
    return [c for lv, c in levels(text, **kw) if lv == ar.FAIL]


def make_docx(path, *paragraphs):
    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="w"><w:body>{body}</w:body></w:document>')
    return path


def test_selftest_passes():
    r = run_tool("residue/ai_residue_scan.py", "--selftest")
    assert r.returncode == 0, r.stdout


# ---- wording that must not be reported ----

@pytest.mark.parametrize("text", [
    "Of course, I could have taken another route.",
    "Certainly, this approach has limits.",
    "Sure enough, the second cohort behaved differently.",
    "本研究採用 Meshy 作為 AI 建模工具。",
    "專家審查後，量表題項修改如下：第 3 題刪去「經常」。",
    "The archive is online ([source](https://example.org/a)).",
])
def test_normal_prose_is_not_a_failure(text):
    assert fails(text) == []


def test_title_and_poem_with_you_are_quoted_text():
    assert levels("夏宇《驗證您是人類》（2023）以 ChatGPT 重譯舊作。") == []
    assert levels("詩中寫道：「在你的身上，我看到那個暴君，\n我的心神專注於你的情感。」") == []


def test_typst_content_blocks():
    assert fails("#table(columns: 3, [source], [內容], [日期])", ext=".typ") == []


def test_pdf_hash_column_and_soft_hyphen():
    assert levels("# 出處 問題與處置\nbehav\u00adiour", ext=".pdf") == []


# ---- what must be reported ----

def test_markdown_only_matters_after_typesetting():
    assert (ar.WARN, "Markdown heading") in levels("## H. Materials by source", ext=".pdf")
    assert levels("## Methods\nSee **Table 2**.") == []


def test_placeholder_levels():
    assert fails("由 40 位參與者填答 [[作者確認：施測時點]]。") == ["placeholder"]
    assert levels("The template field \"[Your Name]\" was left empty.") == [(ar.WARN, "placeholder")]


def test_sentence_is_not_cut_at_a_decimal_point():
    hits = ar.scan_text("I merged section 2.1 with your section 3.5 in v0.3.0 today. Next sentence.\n")
    assert [h["match"] for h in hits] == ["I merged section 2.1 with your section 3.5 in v0.3.0 today."]


def test_letter_genre_softens_closings_only():
    assert fails("如有任何問題，歡迎告訴我。", genre="letter") == []
    assert fails("如有任何問題，歡迎告訴我。") != []
    assert "AI self-identification" in fails("As an AI language model, I cannot confirm this.", genre="letter")


def test_line_numbers_survive_masking():
    hits = ar.scan_text("---\ntitle: x\n---\n\n```\nI hope this helps\n```\nI hope this helps.\n")
    assert [h["line"] for h in hits] == [8]


def test_long_blanked_block_is_not_quadratic():
    start = time.time()
    ar.scan_text("```\n" + ("x" * 60 + "\n") * 4000 + "```\n")
    assert time.time() - start < 5      # `^\\s*` running over the blanked lines took over a minute


# ---- files, exemptions, exit codes ----

def test_docx(tmp_path):
    p = make_docx(tmp_path / "a.docx", "好的，以下是修改後的段落：", "R&amp;D")
    assert any(h["level"] == ar.FAIL for h in ar.scan_file(p))


def test_exempt_comment_and_allow_file(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".residue-allow").write_text("# quoted data\n^Participant reply\n", encoding="utf-8")
    f = tmp_path / "paper.md"
    f.write_text("Participant reply: I hope this helps.\n"
                 "I hope this helps. <!-- residue-ok: model output, study 1 -->\n"
                 "I hope this helps.\n", encoding="utf-8")
    assert [h["line"] for h in ar.scan_file(f)] == [3]


def test_folder_leaves_out_refs_and_author_reports_and_says_so(tmp_path):
    (tmp_path / "refs-journal").mkdir()
    (tmp_path / "refs-journal" / "x.md").write_text("I hope this helps.\n", encoding="utf-8")
    for n in ("author-todo.md", "paper.md", "explanation.md"):
        (tmp_path / n).write_text("ok\n", encoding="utf-8")
    files, left_out = ar.collect([str(tmp_path)])
    assert [p.name for p in files] == ["explanation.md", "paper.md"]   # "plan" inside a word is no reason to skip
    assert [p.name for p in left_out] == ["author-todo.md"]
    assert "author-todo.md" in run_tool("residue/ai_residue_scan.py", tmp_path).stdout


def test_added_from_reports_new_lines_only(tmp_path):
    def git(*a):
        subprocess.run(["git", "-c", "user.email=t@example.org", "-c", "user.name=t", *a],
                       cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q")
    f = tmp_path / "p.md"
    f.write_text("I hope this helps.\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-qm", "a")
    f.write_text("I hope this helps.\nCertainly! Here is the revised version.\n", encoding="utf-8")
    assert {h["line"] for h in ar.scan_file(f, added_from="HEAD")} == {2}
    new = tmp_path / "new.md"
    new.write_text("I hope this helps.\n", encoding="utf-8")
    r = run_tool("residue/ai_residue_scan.py", new, "--added-from", "HEAD")
    assert r.returncode == 2, r.stdout       # an untracked file has an empty diff: that is not clean


def test_exit_codes(tmp_path):
    ok, bad, warn = tmp_path / "ok.md", tmp_path / "bad.md", tmp_path / "warn.md"
    ok.write_text("The study used mixed methods.\n", encoding="utf-8")
    bad.write_text("I hope this helps!\n", encoding="utf-8")
    warn.write_text("Changes made: none.\n", encoding="utf-8")
    broken = tmp_path / "broken.docx"
    broken.write_bytes(b"x")
    tool = "residue/ai_residue_scan.py"
    assert run_tool(tool, ok).returncode == 0
    assert run_tool(tool, bad).returncode == 1
    assert run_tool(tool, warn).returncode == 0
    assert run_tool(tool, warn, "--strict").returncode == 1
    assert run_tool(tool, broken).returncode == 2
    assert run_tool(tool, tmp_path / "missing.md").returncode == 2
    assert json.loads(run_tool(tool, bad, "--json").stdout)["counts"]["FAIL"] == 1


# ---- version_check and regress ----

def test_version_check_blocks_residue_in_the_delivery(tmp_path):
    (tmp_path / "VERSION").write_text("1.2.0\n", encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text("## 1.2.0 (2026-10-04)\n", encoding="utf-8")
    latest = tmp_path / "latest"
    latest.mkdir()
    make_docx(latest / "verification-report_v1.2.0.docx", "Let me know if you want this changed.")
    make_docx(latest / "paper_v1.2.0.docx", "Certainly! Here is the revised introduction.")
    r = run_tool("versioning/version_check.py", tmp_path)
    assert r.returncode == 1 and "paper_v1.2.0.docx has 2 piece(s) of AI residue" in r.stdout, r.stdout
    assert "written for the author): verification-report_v1.2.0.docx" in r.stdout
    make_docx(latest / "paper_v1.2.0.docx", "The study used mixed methods.")
    r = run_tool("versioning/version_check.py", tmp_path)
    assert r.returncode == 0 and "no known AI residue" in r.stdout, r.stdout
    (latest / "paper_v1.2.0.docx").write_bytes(b"x")
    assert "was not scanned for AI residue" in run_tool("versioning/version_check.py", tmp_path).stdout


def test_regress_r7(tmp_path):
    def run(**cfg):
        (tmp_path / "regress.json").write_text(json.dumps({"skip_sections": ["Pending"], **cfg}), encoding="utf-8")
        out = json.loads(run_tool("regress/regress.py", "--config", tmp_path / "regress.json", "--json").stdout)
        return {lv: [d for d in out[lv] if d["rule"] == "R7"] for lv in ("fail", "warn", "info")}
    (tmp_path / "a.md").write_text("# Intro\n\nI hope this helps.\n\n# Pending items\n\n[insert citation]\n",
                                   encoding="utf-8")
    got = run()
    assert len(got["fail"]) == 1 and "a.md:3" in got["fail"][0]["where"], got
    off = run(ai_residue=False)
    assert not off["fail"] and "NOT guarding" in off["info"][0]["msg"]
