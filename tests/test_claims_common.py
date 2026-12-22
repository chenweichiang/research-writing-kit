"""tools/claims (overclaim_lint, uncited_claims_scan) and tools/common/md_prose."""
import json
import time

from conftest import load_tool, run_tool


def test_overclaim_lint_en(tmp_path):
    f = tmp_path / "draft.md"
    f.write_text("This result proves that all participants improved.\n"
                 "<!-- this comment clearly proves nothing -->\n", encoding="utf-8")
    out = tmp_path / "hits.json"
    r = run_tool("claims/overclaim_lint.py", f, "--json", out)
    assert r.returncode == 0, "report-only by default"
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["lang"] == "en"
    assert {h["line"] for h in data["hits"]} == {1}
    assert run_tool("claims/overclaim_lint.py", f, "--strict").returncode == 1


def test_overclaim_lint_zh_and_clean(tmp_path):
    f = tmp_path / "draft.md"
    f.write_text("這個結果證明了教學介入完全有效。\n", encoding="utf-8")
    r = run_tool("claims/overclaim_lint.py", f)
    assert "lang=zh" in r.stdout and "0 candidate" not in r.stdout
    f.write_text("The scores rose in the second session.\n", encoding="utf-8")
    r = run_tool("claims/overclaim_lint.py", f, "--strict")
    assert r.returncode == 0 and "0 candidate(s)" in r.stdout


def test_uncited_claims_scan(tmp_path):
    f = tmp_path / "paper.md"
    f.write_text("# Results\n\nScores improved by 23% after the workshop.\n\n"
                 "Prior work reported similar gains (Chen, 2024).\n", encoding="utf-8")
    out = tmp_path / "r.json"
    r = run_tool("claims/uncited_claims_scan.py", "--src", f, "--json", out)
    assert r.returncode == 1
    res = json.loads(out.read_text(encoding="utf-8"))
    assert len(res["findings"]) == 1 and "23%" in res["findings"][0]["text"]
    assert res["findings"][0]["line"] == 3 and "quant" in res["findings"][0]["categories"]


def test_uncited_claims_scan_waiver(tmp_path):
    f = tmp_path / "paper.md"
    f.write_text("Scores improved by 23% after the workshop. <!--uncited-ok: own data run3.csv-->\n",
                 encoding="utf-8")
    r = run_tool("claims/uncited_claims_scan.py", "--src", f)
    assert r.returncode == 0, r.stdout


def test_md_prose_strip_and_mask():
    mp = load_tool("common/md_prose.py")
    src = "---\ntitle: x\n---\n# Head\n\nReal sentence here.<!-- note; note -->\n```\ncode;\n```\n"
    stripped = mp.strip_markup(src)
    assert "Real sentence here." in stripped
    assert "note" not in stripped and "code;" not in stripped and "title" not in stripped
    masked = mp.mask_nonprose(src)
    assert masked.count("\n") == src.count("\n"), "masking keeps line numbers"
    assert "note; note" not in masked and "code;" not in masked


def _cats(tmp_path, text, lang):
    f = tmp_path / "gap.md"
    f.write_text(text, encoding="utf-8")
    out = tmp_path / "gap.json"
    run_tool("claims/overclaim_lint.py", f, "--lang", lang, "--json", out)
    return [h["category"] for h in json.loads(out.read_text(encoding="utf-8"))["hits"]]


def test_overclaim_lint_nobody_did_it(tmp_path):
    for s in ["就作者所知，這是第一個把聲音原型放進課堂的研究。", "目前尚無研究探討這個問題。",
              "國內外均未見相關研究。", "本研究填補了這一領域的空白。", "迄今缺乏實證支持。"]:
        assert "沒人做過" in _cats(tmp_path, s, "zh"), s
    # reported even with a citation next to it: a citation cannot carry "nobody has done this"
    assert "沒人做過" in _cats(tmp_path, "就筆者所知（王，2020），尚無研究處理此事。", "zh")
    for s in ["To the best of our knowledge, this is the first study of its kind.",
              "No prior research has examined voice prototyping in class.",
              "This question has not yet been investigated.",
              "Our work fills an important gap in the literature.",
              "The topic remains understudied."]:
        assert "nobody-did-it" in _cats(tmp_path, s, "en"), s
    assert "沒人做過" not in _cats(tmp_path, "我們以三個資料庫查詢，結果列於附錄。", "zh")
    assert "nobody-did-it" not in _cats(
        tmp_path, "We searched three databases; results are listed in Appendix A.", "en")


def test_overclaim_lint_undated_official_document(tmp_path):
    assert "官方文件未標年" in _cats(tmp_path, "依據教育部《教學實踐研究計畫申請要點》辦理。", "zh")
    for s in ["依據教育部《教學實踐研究計畫申請要點》（2025）辦理。",
              "依據 114 年度《教學實踐研究計畫申請要點》辦理。",
              "依據民國 113 年修正之《著作權法》。"]:
        assert "官方文件未標年" not in _cats(tmp_path, s, "zh"), s
    assert "official-doc-undated" in _cats(
        tmp_path, "UNESCO guidance on generative AI in education stresses age limits.", "en")
    assert "official-doc-undated" not in _cats(
        tmp_path, "UNESCO (2023) guidance on generative AI in education stresses age limits.", "en")


def test_md_prose_multi_key_citation_is_fast():
    mp = load_tool("common/md_prose.py")
    assert mp.strip_markup("見 [@a; @b ; -@c] 一文。") == "見 [CITES] 一文。"
    t = time.monotonic()
    mp.strip_markup("[@a" + " ; @a" * 40 + " x")  # unterminated: used to backtrack exponentially
    assert time.monotonic() - t < 2


def _scan(tmp_path, text, ext):
    f = tmp_path / ("draft" + ext)
    f.write_text(text, encoding="utf-8")
    return load_tool("claims/uncited_claims_scan.py").scan(str(f))


def _open(tmp_path, text, ext):
    return sum(not f["waived"] for f in _scan(tmp_path, text, ext)["findings"])


def test_uncited_typst_comments_and_waiver(tmp_path):
    """Typst comments are not delivered prose; the // of a URL is not a comment."""
    assert _open(tmp_path, "這段沒有宣稱而已。 // 舊稿：提升 90 倍\n/* 首次發現\n提升 80 倍 */\n", ".typ") == 0
    assert _open(tmp_path, "見 https://example.org/a 的紀錄，成效提升 3 倍。\n", ".typ") == 1
    assert _open(tmp_path, "成效提升 3 倍。 // uncited-ok: own data a.csv\n", ".typ") == 0
    assert _open(tmp_path, "成效提升 3 倍，見 https://uncited-ok: x\n", ".md") == 1, "a URL is not a waiver"


def test_uncited_percent_sign_is_a_comment_only_in_latex(tmp_path):
    text = "超過 70% 的受試者同意，這是首次發現。另有研究指出效果提升 3 倍。\n"
    for ext in (".md", ".qmd", ".typ", ".txt"):
        assert _open(tmp_path, text, ext) == 2, ext
    for ext in (".tex", ".ltx"):
        assert _open(tmp_path, "這段沒有宣稱而已。% 舊稿：提升 90 倍，首次發現\n", ext) == 0, ext


def test_uncited_recognises_full_width_and_narrative_citations(tmp_path):
    cited = ["效果提升 3 倍（Chen，2021）。", "效果提升 3 倍（Chen et al., 2021）。",
             "效果提升 3 倍（陳，2026）。", "王小明（2020）發現效果提升 3 倍。",
             "王小明與李大華（2020）發現效果提升 3 倍。", "王小明等人（2020）發現效果提升 3 倍。",
             "Chen（2021）發現效果提升 3 倍。", "Chen 等人（2021）發現效果提升 3 倍。",
             "教育部（2020）統計，人數增加 3 倍。"]
    for s in cited:
        assert _scan(tmp_path, s + "\n", ".md")["stats"]["cited"] == 1, s
    s = "效果提升 3 倍 #cite(<chen2021>, supplement: [p. 5])。\n"
    assert _scan(tmp_path, s, ".typ")["stats"]["cited"] == 1
    for s in ("第三屆雙年展（2020）的觀眾增加 3 倍。", "作品〈光〉（2020）的觀眾增加 3 倍。",
              "觀眾增加 3 倍（詳見下節）。", "觀眾在展期內（2020 年 5 月）增加 3 倍。"):
        assert _scan(tmp_path, s + "\n", ".md")["stats"]["cited"] == 0, s


def test_uncited_dimensions_and_first_author_are_not_claims(tmp_path):
    for s in ("The first author checked every formula by hand.",
              "The window measures 600 × 800 pixels in total.",
              "每張輸出為 3000 × 3000 像素的影像檔案。",
              "ORCID 0000-0002-1825-009X belongs to the author."):
        assert _open(tmp_path, s + "\n", ".md") == 0, s
    for s in ("This is the first system to do so in the field.",
              "The method was 3 × faster than the baseline here.",
              "It ran 2.5x faster than the older version did.", "成效提升為原本的 3 倍左右。"):
        assert _open(tmp_path, s + "\n", ".md") == 1, s
