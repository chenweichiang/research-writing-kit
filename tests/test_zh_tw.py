"""tools/zh-tw: zh_localize, zh_tw_terms, voice_lint, zh_ai_style, zh_gloss_scan."""
import time

from conftest import load_tool, run_tool

SENTENCE = "本研究的{}很重要。"


def _reported_term(mode=None):
    """A term from the shipped table that the matcher reports in a plain sentence.
    Read from the TSV at test time so this file never spells a mainland term out."""
    zt = load_tool("zh-tw/zh_tw_terms.py")
    terms, allow = zt.load()
    for t in terms:
        if mode and t.mode != mode:
            continue
        if [x.cn for _, x in zt.find(SENTENCE.format(t.cn), terms, allow)] == [t.cn]:
            return t
    raise AssertionError("no term in zh_tw_terms.tsv matches in a plain sentence")


def test_terms_table_loads():
    zt = load_tool("zh-tw/zh_tw_terms.py")
    terms, allow = zt.load()
    assert len(terms) > 50 and allow
    assert all(t.mode in ("fix", "flag") for t in terms)


def test_terms_fix_replaces_fix_mode_term():
    zt = load_tool("zh-tw/zh_tw_terms.py")
    t = _reported_term("fix")
    new, done = zt.fix(SENTENCE.format(t.cn))
    assert new == SENTENCE.format(t.tw)
    assert done == [f"{t.cn}→{t.tw}"]


def test_zh_localize_reports_term(tmp_path):
    t = _reported_term()
    f = tmp_path / "draft.md"
    f.write_text(SENTENCE.format(t.cn) + "\n", encoding="utf-8")
    r = run_tool("zh-tw/zh_localize.py", f)
    assert r.returncode == 0
    assert f"「{t.cn}」" in r.stdout
    assert "Summary: 1 mainland-term hits" in r.stdout


def test_zh_localize_clean_text_and_comment_masking(tmp_path):
    t = _reported_term()
    f = tmp_path / "draft.md"
    f.write_text(f"本研究以訪談蒐集資料。\n<!-- {t.cn} -->\n", encoding="utf-8")
    r = run_tool("zh-tw/zh_localize.py", f)
    assert "Summary: 0 mainland-term hits, 0 台→臺" in r.stdout


def test_zh_localize_reads_stdin():
    r = run_tool("zh-tw/zh_localize.py", "-", stdin="台灣的研究。\n")
    assert r.returncode == 0 and "1 台→臺" in r.stdout


def test_voice_lint_flags_em_dash(tmp_path):
    f = tmp_path / "draft.md"
    f.write_text("本研究以訪談蒐集資料" + chr(0x2014) + "並以主題分析整理結果。\n", encoding="utf-8")
    r = run_tool("zh-tw/voice_lint.py", f)
    assert r.returncode == 1
    assert "Em-dash" in r.stdout and "NOT PASSED" in r.stdout


def test_voice_lint_clean_and_custom_rules(tmp_path):
    f = tmp_path / "draft.md"
    f.write_text("本研究以訪談蒐集資料，並以主題分析整理結果。\n", encoding="utf-8")
    r = run_tool("zh-tw/voice_lint.py", f)
    assert r.returncode == 0 and "CLEAN" in r.stdout
    rules = tmp_path / "rules.json"
    rules.write_text('{"hard": [["no 訪談", "訪談"]], "soft": [], "report": [], "headings": ""}',
                     encoding="utf-8")
    r = run_tool("zh-tw/voice_lint.py", f, "--rules", rules)
    assert r.returncode == 1 and "no 訪談: 1" in r.stdout


def test_zh_ai_style_selftest():
    r = run_tool("zh-tw/zh_ai_style.py", "--selftest")
    assert r.returncode == 0 and "all passed" in r.stdout


def test_zh_ai_style_report(tmp_path, monkeypatch):
    f = tmp_path / "draft.md"
    body = "本研究以半結構訪談蒐集十二位教師的經驗，並以主題分析整理資料。" \
           "結果顯示，教師在課程設計上面臨時間與資源的限制，但也發展出各自的調適策略。"
    f.write_text("\n\n".join([body] * 6), encoding="utf-8")
    r = run_tool("zh-tw/zh_ai_style.py", f, home=tmp_path)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip()


def test_zh_gloss_scan(tmp_path):
    f = tmp_path / "draft.md"
    f.write_text("本研究採用半結構訪談（研究者依預先擬定的大綱提問，並視受訪者回應彈性追問）蒐集資料。\n"
                 "此觀點已有討論（Chen, 2024）。\n", encoding="utf-8")
    r = run_tool("zh-tw/zh_gloss_scan.py", f)
    assert r.returncode == 0
    assert "1 gloss candidate(s)" in r.stdout
    assert run_tool("zh-tw/zh_gloss_scan.py").returncode == 2


GLOSS_EN_DRAFT = """---
title: 草稿 (Draft title)
---
# 引言 (Heading gloss)

本研究採用感性工學（Kansei engineering）作為框架，這個 prompt 會影響結果。
再次談到感性工學（Kansei engineering）時，我們沿用同一個 prompt 與另一個 workflow。
如 Borsboom 等人（2004）所述，效度（validity）是核心；此觀點已有討論（Chen, 2024）。

```
代碼中的 (inline gloss) 與 codeword
```

| 表格 | 內容 (table gloss) |
|---|---|

<!-- 註解中的 hidden（comment gloss） -->

## References

評估框架（Reference gloss）與 refword。
"""


def test_zh_gloss_scan_en(tmp_path):
    f = tmp_path / "draft.md"
    f.write_text(GLOSS_EN_DRAFT, encoding="utf-8")
    r = run_tool("zh-tw/zh_gloss_scan.py", f, "--en")
    assert r.returncode == 0, r.stderr
    out = r.stdout
    assert "== 1. English glosses: first occurrence" in out
    assert "(Kansei engineering)" in out and "(validity)" in out
    assert "already glossed at first mention" in out
    assert "(kansei engineering) first at L6; repeated at L7" in out
    # bare English: lowercase-initial words ranked first by frequency, capitalised ones separately
    low = out.split("lowercase-initial")[1].split("== 2. Capitalised")[0]
    assert "prompt x2" in low and "workflow x1" in low
    assert low.index("prompt") < low.index("workflow")
    # skipped: citations, front matter, headings, code, tables, comments, anything after References
    for skipped in ("Chen", "Borsboom", "Draft title", "Heading gloss", "codeword", "table gloss",
                    "comment gloss", "Reference gloss", "refword"):
        assert skipped not in out, skipped
    # the default mode is unchanged
    assert "gloss candidate(s)" not in out
    assert "gloss candidate(s)" in run_tool("zh-tw/zh_gloss_scan.py", f).stdout


def test_zh_gloss_scan_long_and_run_is_fast(tmp_path):
    # A long English run joined by "and" with no year after it used to take exponential time.
    f = tmp_path / "draft.md"
    f.write_text("本段引用英文原句：" + "design and " * 40 + "art，沒有年份。\n"
                 "Lave 與 Wenger（1991）提出實踐社群；Smith and Jones (2020) 也有討論。\n", encoding="utf-8")
    t = time.monotonic()
    r = run_tool("zh-tw/zh_gloss_scan.py", f)
    assert r.returncode == 0
    assert time.monotonic() - t < 10
    for name in ("Lave", "Wenger", "Smith", "Jones"):
        assert name not in r.stdout, f"{name} is part of a citation, not a bare English word"


BODY = "這是一段中文正文。它有一個分號；還有一個破折號" + chr(0x2014) * 2 + "就這樣。"
REFS = "黃某（2007）。造形研究" + chr(0x2014) * 2 + "以產品為例。設計學報；12(1)。"


def test_md_prose_drop_refs_markdown_heading():
    mp = load_tool("common/md_prose.py")
    txt = BODY + "\n\n## （八）參考文獻\n\n" + REFS + "\n\n## （九）附件\n\n附件正文。\n"
    out = mp.strip_markup(txt, drop_refs=True)
    assert "造形研究" not in out and "附件正文" in out and "就這樣" in out
    assert "造形研究" in mp.strip_markup(txt)          # off by default (English side keeps it)
    masked = mp.mask_nonprose(txt, refs=True)
    assert masked.count("\n") == txt.count("\n") and "造形研究" not in masked and "附件正文" in masked


def test_md_prose_drop_refs_plain_text_heading():
    # Corpus papers converted from PDF are plain .txt: the heading is a bare line, not "## ...".
    mp = load_tool("common/md_prose.py")
    txt = BODY + "\n\n參考文獻\n" + REFS + "\nSmith, J. (2020). Title. Journal.\n\n附錄一\n附錄正文。\n"
    out = mp.strip_markup(txt, drop_refs=True)
    assert "造形研究" not in out and "Smith" not in out and "附錄正文" in out and "就這樣" in out
    # a sentence that merely mentions the word is not a heading
    txt2 = BODY + "\n本研究的參考文獻整理於附錄。\n" + BODY + "\n"
    assert mp.strip_markup(txt2, drop_refs=True).count("就這樣") == 2


def test_zh_ai_style_extract_drops_reference_list(tmp_path):
    zs = load_tool("zh-tw/zh_ai_style.py")
    f = tmp_path / "d.md"
    f.write_text(BODY + "\n\n## 參考文獻\n\n" + REFS + "\n", encoding="utf-8")
    assert "造形研究" not in zs.extract(f)


def test_zh_ai_style_corpus_drops_reference_lists(tmp_path):
    zs = load_tool("zh-tw/zh_ai_style.py")
    corpus = tmp_path / "c"
    corpus.mkdir()
    body = ("本研究以訪談蒐集資料，分析參與者的經驗。結果顯示設計介入改變了使用行為。" * 30) + "\n"
    for i in range(30):
        (corpus / f"p{i:02d}.txt").write_text(body, encoding="utf-8")
    a = zs.corpus_baseline(corpus, rebuild=True)
    for f in corpus.glob("*.txt"):
        f.write_text(body + "\n參考文獻\n" + REFS * 20 + "\n", encoding="utf-8")
    b = zs.corpus_baseline(corpus, rebuild=True)
    assert a is not None and a["dist"]["emdash"] == b["dist"]["emdash"] and a["dist"]["semi"] == b["dist"]["semi"]
