#!/usr/bin/env python3
"""md_prose.py: extract the *actual prose* from a markdown / TeX / Quarto draft.

Why this exists:
Style diagnostics measure punctuation density and sentence length, so any
layout syntax that leaks in corrupts the numbers directly. Measured cases:

  · `text.count("---")` counts YAML frontmatter and table separator rows
    (`| :--- | :---: |`, six columns counted as six dashes) as em-dashes.
    Real em-dashes: 56. Reported: 73 (+30%).
  · `<!-- internal note -->` never reaches the submitted paper, yet contributed
    8 semicolons and 10 colons.
  · Semicolons inside pandoc multi-key citations `[@a; @b]` are syntax, not style.
  · Table rows get glued onto neighbouring sentences, and bold lead-ins
    (`Bold head.` wrapped in double asterisks) / `## Heading` / `![Figure]`
    defeat the "next char must be uppercase" sentence splitter, so two or three
    sentences merge into one. Mean sentence length was inflated by 50% (35.99 → 23.97 words; percentile 97th → 36th).

Both the English and the Chinese diagnostic need the *same* rules, so they live
here. Change a rule once, here.

Scope: this module only strips what is not prose. It makes no language
   judgement. Citation keys become a `[CITES]` placeholder rather than being
   deleted, so sentence structure does not collapse.
"""
import re

__all__ = ["strip_markup", "mask_nonprose"]


def mask_nonprose(txt: str, *, layout: bool = False, refs: bool = False) -> str:
    """把「不進交付版」的內容換成等長空白,保留行數與行內位移。

    給逐行報行號的工具用(`zh_localize` / `zh_term_check` / `voice_lint`):
    直接刪除會讓行號全錯,所以只遮不刪。

    遮的:HTML 註解、code fence。
    不遮表格與標題，那是讀者真的看得到的交付文字,術語與在地化必須查。
       (文風指標才要剝表格,走 `strip_markup(drop_tables=True)`。)

    不遮會誤報:註解裡當範例寫出來的陸用語,會被 zh_localize 當成正文裡真的用了,
    `voice_lint` 也會把 `<!--` `-->` 兩個註解符號本身的 `--` 當成破折號。
    """
    def blank(m):
        return "".join("\n" if c == "\n" else " " for c in m.group(0))
    txt = re.sub(r"<!--.*?-->", blank, txt, flags=re.S)
    txt = re.sub(r"```.*?```", blank, txt, flags=re.S)
    # `layout=True` additionally masks pure layout syntax that a STYLE tool must not
    # count: YAML frontmatter and table separator rows. The reader sees a rule line,
    # not text — but `---` and `:---:` read as em-dashes to a punctuation counter.
    # (Measured: a draft with frontmatter + one table reported 5 em-dashes, all fake.)
    # Terminology tools keep layout=False: table CONTENT is delivered text.
    if layout:
        txt = re.sub(r"\A\s*---\n.*?\n---[ \t]*(?=\n)", blank, txt, flags=re.S)
        txt = re.sub(r"(?m)^[ \t]*\|[\s:|-]+\|[ \t]*$", blank, txt)
    # refs=True: the reference list becomes empty lines, line count unchanged. Titles there are
    # quoted as published; their dashes and semicolons cannot be edited, so flagging them only
    # leaves a gate permanently red.
    if refs:
        txt = "\n".join(ln if k else "" for ln, k in _drop_refs_lines(txt.split("\n")))
    return txt


_REFS_HEAD = re.compile(r"參考文獻|參考書目|引用文獻|References|Bibliography|Works Cited", re.I)
# A bare-line heading in plain text (corpus papers converted from PDF): optional numbering, then
# the heading word and nothing else. A sentence that merely mentions the word does not match.
_NUM = r"(?:[（(]?[一二三四五六七八九十\dIVXivx]+[）)、.．]?\s*)?"
_PLAIN_REFS = re.compile(r"\s*" + _NUM + r"(?:參考文獻|參考書目|引用文獻|References|Bibliography|Works Cited)\s*[:：]?\s*$", re.I)
_PLAIN_END = re.compile(r"\s*" + _NUM + r"(?:附錄|附件|Appendix|Appendices)[\sA-Za-z\d一二三四五六七八九十:：.．]{0,12}$", re.I)


def _drop_refs_lines(lines):
    """Mark each line kept (True) or inside the reference list (False).

    Markdown: from a heading that names the reference list to the next heading of the same or
    a higher level. Plain text: from a bare-line heading to the next bare appendix heading or
    markdown heading, otherwise to the end. Sections after the list (appendices) are kept."""
    out, skip_lv = [], None          # skip_lv: markdown level, 0 = plain-text section, None = keeping
    for ln in lines:
        m = re.match(r"\s*(#{1,6})\s+(.*)", ln)
        if m:
            lv = len(m.group(1))
            if skip_lv is not None and (skip_lv == 0 or lv <= skip_lv) and not _REFS_HEAD.search(m.group(2)):
                skip_lv = None
            elif skip_lv is None and _REFS_HEAD.search(m.group(2)):
                out.append((ln, False))
                skip_lv = lv
                continue
        elif skip_lv is None and _PLAIN_REFS.fullmatch(ln):
            out.append((ln, False))
            skip_lv = 0
            continue
        elif skip_lv == 0 and _PLAIN_END.fullmatch(ln):
            skip_lv = None
        out.append((ln, skip_lv is None))
    return out


def _drop_refs(txt: str) -> str:
    """Drop the reference list (see _drop_refs_lines). Chinese tools turn this on for both the
    draft and the corpus: titles quoted in the reference list carry their own dashes and
    semicolons, and measuring them on one side only makes the comparison lopsided (a draft's
    dash rate once sat at p96 for three versions, all of it from the reference list). The
    English tools leave it off."""
    return "\n".join(ln for ln, k in _drop_refs_lines(txt.split("\n")) if k)


def strip_markup(txt: str, *, tex: bool = False, drop_tables: bool = True,
                 drop_headings: bool = True, cite_placeholder: str = "[CITES]",
                 drop_refs: bool = False) -> str:
    """回傳只剩散文的文字。各步驟為何存在見模組 docstring。"""
    if drop_refs:
        txt = _drop_refs(txt)
    if tex:
        txt = re.sub(r"(?m)%.*$", "", txt)
        txt = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?(\{[^}]*\})?", " ", txt)

    # ① HTML 註解:交付版看不到它,算它的標點是純灌水
    txt = re.sub(r"<!--.*?-->", " ", txt, flags=re.S)
    # ② 程式碼區塊
    txt = re.sub(r"```.*?```", " ", txt, flags=re.S)
    # ③ YAML frontmatter(檔首 --- … ---)
    txt = re.sub(r"\A\s*---\n.*?\n---\s*\n", "\n", txt, flags=re.S)
    # ④ pandoc 多鍵引用 [@a; @b] → 佔位(分號是語法不是文風)
    if cite_placeholder is not None:
        txt = re.sub(r"\[-?@[^\];]+(?:;\s*-?@[^\];]+)+\]", cite_placeholder, txt)
    # ⑤ 圖片與連結(連結保留文字,圖片整個丟)
    txt = re.sub(r"!\[[^\]]*\]\([^)]*\)(\{[^}]*\})?", " ", txt)
    txt = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", txt)
    # ⑥ 待補標記
    txt = re.sub(r"【[^】]*】", " ", txt)

    lines = txt.split("\n")
    if drop_tables:      # 表格整列(分隔列與內容列都不是散文)
        lines = [ln for ln in lines if not ln.lstrip().startswith("|")]
    if drop_headings:    # 標題行:留著會讓「下一字大寫」的斷句規則黏住句子
        lines = [ln for ln in lines if not ln.lstrip().startswith("#")]
    # 水平分隔線
    lines = [ln for ln in lines if not re.fullmatch(r"\s*([-*_])\1{2,}\s*", ln)]
    txt = "\n".join(lines)

    # ⑦ 強調標記:粗體開頭句的 `*` 不是大寫字母 → 斷句失效
    txt = re.sub(r"\*\*|\*|__|(?<=\s)_(?=\w)|(?<=\w)_(?=\s)", "", txt)
    return txt


if __name__ == "__main__":                      # 自測:雜訊不該改變散文內容
    base = "這是一段中文正文。它有一個分號；還有一個破折號——就這樣。"
    noisy = ("---\ntitle: t\n---\n" + base +
             "\n<!-- 註解；破折號——甲、乙、丙 -->\n| a | b |\n| :--- | ---: |\n| 甲；乙 | c——d |\n## 標題：測\n")
    a, b = strip_markup(base), strip_markup(noisy)
    same = a.strip() == b.strip()
    print(("✅" if same else "🔴") + " 差分自測:加入註解/表格/frontmatter/標題後,散文"
          + ("一致" if same else f"不一致\n  base ={a.strip()!r}\n  noisy={b.strip()!r}"))
