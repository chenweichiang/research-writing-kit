#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""ai_residue_scan.py: finds text that an AI session left behind in a manuscript.

Chat replies ("Certainly, here is the revised version", 「您說得對」), tool citation markers
(oaicite, turn0search0), unfilled placeholders, revision notes, Markdown symbols that
survived typesetting, and invisible characters. This is not the de-AI pass: the style tools
measure prose against a corpus, this one looks for text that was never part of the
manuscript, where a single occurrence is already a mistake. The method is in
method/AI_RESIDUE.md. Covers English and Chinese.

Levels:
  FAIL  almost certainly residue: tool markers, chat replies, refusals and knowledge-cutoff
        sentences, placeholders ([Your Name], [插入引用], XX%), hidden tag characters
  WARN  a human decides: revision notes ("Changes made:", 「（已修改）」), "I" and "you" in one
        sentence of a paper, Markdown symbols in a .pdf / .docx / .tex / .typ, zero-width
        characters and narrow no-break spaces, emoji, and chat replies or placeholders
        inside quotation marks or a block quote (a study quoting AI output)
  INFO  a soft phrase inside quotation marks in a letter

Exemptions: put `residue-ok: reason` in a comment on that line (<!-- -->, // or %), or a
`.residue-allow` file in the project root with one regex per line, matched against the line
that was hit. A paper that quotes model output as data uses these; give the reason, and do
not switch the whole file off.

Usage:
  ai_residue_scan.py <file or folder ...> [--genre paper|letter] [--added-from REF] [--json] [--strict]
  ai_residue_scan.py --selftest
  Reads .md .txt .typ .tex .qmd .docx .pdf (PDF needs pdftotext from poppler). A folder is
  searched for these, leaving out reference collections, notes and reports written for the
  author; what was left out is listed. A file named on the command line is always scanned.
  --added-from v0.3.0   only lines added since that git ref (each revision round); run
                        without it before a delivery
  --genre letter        closings that are normal in a letter ("let me know if...") drop to WARN

Exit codes: 0 no FAIL (with --strict, no WARN either); 1 found some; 2 a file could not be
read, or bad arguments. No hits means no known pattern, not a clean manuscript: someone
still reads the PDF before it goes out.
"""
import argparse
import bisect
import html
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

FAIL, WARN, INFO = "FAIL", "WARN", "INFO"
ORDER = {FAIL: 0, WARN: 1, INFO: 2}
TEXT_EXT = {".md", ".markdown", ".txt", ".typ", ".tex", ".qmd", ".rmd"}
RENDERED_EXT = {".docx", ".pdf"}
MARKUP_STRICT_EXT = {".typ", ".tex", ".docx", ".pdf"}   # Markdown syntax has no business in these
# Folder searches only: reference PDFs, notes and reports written for the author address the
# author by design and would drown the real hits. Also matched on the part before "-"
# (refs-journal). Files named on the command line are scanned regardless.
SKIP_DIRS = {"node_modules", "__pycache__", "versions", "版本", "archive", "refs", "references", "lit", "notes",
             "docs", "analysis", "build", "out", "regress", "tools", "scripts", "templates", "figures", "tests"}
# Whole words only: a bare "plan" would also skip explanation.pdf, and a skipped file looks clean.
SKIP_NAME = re.compile(r"(?<![a-z])(?:change-?log|readme|claude|agents|adjudicated|skeleton|venue-notes|search-log|"
                       r"method-decision|analysis-plan|author-to-?do|to-?do|notes|verification-report|review-rounds|"
                       r"back-?translation|template|licen[cs]e|notice)(?![a-z])|作者待辦|待辦|查驗報告|回譯|範本", re.I)

# 1. Tool and interface markers: FAIL, also inside quotation marks.
TOOL = [
    ("ChatGPT citation marker", r"oaicite|oai_citation|contentReference\s*\[|:contentReference|attributableIndex"),
    ("ChatGPT search marker", r"\bturn\d+(?:search|news|view|fetch|file|image|product|finance|forecast|sports|time|calc)\d+\b|\bciteturn\d|\bfilecite\b|\bnavlist\b"),
    ("ChatGPT file marker", r"【\d+(?::\d+)?†[^】\n]{0,40}】"),
    ("AI tracking parameter in a URL", r"utm_source=(?:chatgpt\.com|openai|copilot\.com|perplexity(?:\.ai)?|claude\.ai|gemini)|referrer=grok\.com"),
    ("tool-call tag", r"</?antml:[a-z_]+|<function_calls>|</?invoke\b|<parameter name=|</?system-reminder>|</?thinking>|</?artifact\b"),
    ("terminal interface symbol", r"^[^\S\n]*[⏺⎿]\s"),
    ("chat interface button", r"^[^\S\n]*(?:regenerate response|copy code|copy\s*edit|重新生成回應|複製程式碼)\s*$|\bregenerate response\b"),
    ("chat speaker label", r"^[^\S\n]*(?:ChatGPT said|You said|ChatGPT 說|你說|Claude 說|Assistant|User|使用者|助理)\s*[:：]\s*$"),
]

# 2. Chat replies: FAIL; WARN inside quotes. (category, regex, soft); soft = normal closing in a letter.
CHAT_ZH = [
    ("AI self-identification", r"(?:作為|身為|我是)(?:一個|一名)?\s*(?:AI|人工智(?:慧|能))\s*(?:語言模型|助理|助手|模型(?!工具))|(?:作為|身為)一個\s*AI[，,]|我是(?:一個)?\s*AI(?![\w建繪生工])|(?:作為|身為)(?:一個)?(?:大型)?語言模型", False),
    ("knowledge cutoff or no web access", r"截至我(?:的|最後的?)?(?:知識|訓練)|我的(?:知識|訓練資料)(?:截止|更新)|我(?:無法|不能)(?:即時|存取|瀏覽|連上網|上網)|我沒有(?:即時|存取網路)", False),
    ("refusal", r"(?:很)?抱歉，?我(?:無法|不能)(?:協助|提供|回答|幫)|我無法協助", False),
    ("agreeing with the user", r"(?:您|你)說得(?:對|沒錯|很對|是)|(?:您|你)說的(?:對|沒錯|是)|(?:您|你)是對的|(?:您|你)(?:講|提醒)得(?:對|好)|謝謝(?:您|你)的?(?:指正|提醒|糾正)|感謝(?:您|你)的?(?:指正|提醒|糾正)", False),
    ("reply opener", r"(?:^|(?<=[。！？!?]))[^\S\n]*(?:好的|沒問題|收到|明白了|我知道了|我明白了|了解了)[，,！!。\s]", False),
    ("handing over a rewrite", r"以下(?:是|為)(?:我)?(?:修改|改寫|潤飾|潤色|修訂|調整|優化|整理|重寫|精簡|擴寫)(?:過|後)?的|這是(?:修改|改寫|潤飾|潤色|修訂|調整|優化)(?:過|後)的(?:版本|段落|內容|文字|稿)|(?:改寫|潤飾|潤色)(?:後的(?:版本|段落|內容))?如下[：:]|(?:修改|修訂|調整)後的(?:版本|段落)如下[：:]", False),
    ("reporting an edit", r"我(?:已經?|已)?(?:幫|為)(?:您|你)(?:修改|改寫|潤飾|調整|整理|更新|補上)|我已(?:經)?(?:修改|改寫|潤飾|調整|更新)(?:了)?(?:這|上|以下|您|你)|讓我(?:來)?(?:幫|為)(?:您|你)", False),
    ("apology for confusion", r"抱歉(?:造成|帶來|引起)?(?:了)?(?:您的|你的)?(?:混淆|困擾|誤會|不便)", False),
    ("offering a next step", r"(?:需要|要不要|是否需要|需不需要)我(?:再|幫|為|繼續)|我(?:可以|能)(?:再)?(?:幫|為)(?:您|你)|請(?:隨時)?告訴我|歡迎(?:隨時)?(?:告訴我|提出|詢問|再問)", True),
    ("hope this helps", r"希望(?:這|以上|這些|上述)?(?:對(?:您|你)|能)(?:有)?(?:所)?幫助|希望對(?:您|你)有(?:所)?(?:幫助|助益)", True),
    ("offer of further help", r"如(?:果)?(?:您|你)(?:還)?(?:需要|想要|希望)(?:進一步|更多|其他|我)|如(?:有|需)(?:任何)?(?:需要|問題|疑問)[，,]?\s*(?:請|歡迎)", True),
]
CHAT_EN = [
    ("AI self-identification", r"\bas an? (?:AI|artificial intelligence)(?: language model| assistant| model)?\b|\bas a large language model\b|\bI(?:'m| am) an AI\b", False),
    ("knowledge cutoff or no web access", r"\b(?:as of|up to) my (?:last )?(?:knowledge|training)(?: data)?(?: cut-?off| update)?\b|\bmy (?:knowledge|training) cut-?off\b|\bI (?:don't|do not|cannot|can't) (?:have )?(?:access|browse)(?: to)? (?:real-time|the internet|current)", False),
    ("refusal", r"\bI(?:'m| am) sorry,? but I (?:can't|cannot)\b|\bI (?:can't|cannot) (?:assist|help) with (?:that|this)\b", False),
    ("agreeing with the user", r"\byou(?:'re| are) (?:absolutely |completely |totally )?right\b|\bgreat question\b|\bgood catch\b|\bthanks? (?:you )?for (?:pointing|catching|the feedback|clarifying)\b", False),
    ("reply opener", r"(?:^|(?<=[.!?]\s))[^\S\n]*(?:Certainly|Sure|Absolutely|Of course|Great)(?:!|[,.]\s.{0,60}?\b(?:here(?:'s| is| are)|I(?:'ll| will| can| have|'ve)|let me)\b)", False),
    ("handing over a rewrite", r"\bhere(?:'s| is) (?:a |an |the |your |my )?(?:revised|rewritten|polished|edited|updated|improved|refined|possible|shortened|expanded|cleaner|draft|summary|rewrite|version)\b|\b(?:below|above) is (?:a |the )?(?:revised|rewritten|polished|edited|updated)\b", False),
    ("reporting an edit", r"\bI(?:'ve| have) (?:revised|rewritten|updated|edited|polished|adjusted|made the (?:changes|edits))\b|\bI(?:'ll| will) (?:now )?(?:revise|rewrite|update|polish)\b", False),
    ("apology for confusion", r"\bI apologi[sz]e for (?:the|any) (?:confusion|oversight|error|inconvenience)\b", False),
    ("offering a next step", r"\blet me know if you(?:'d)? (?:like|want|need|have)\b|\bwould you like me to\b|\bif you(?:'d)? like,? I can\b|\bfeel free to (?:ask|let me know|reach out|adjust|modify|tweak)\b|\bhappy to help\b|\bis there anything else (?:I can|you(?:'d)? (?:like|want|need))\b", True),
    ("hope this helps", r"\bI hope (?:this|that|it) helps\b|\bhope this helps\b", True),
]

# 3. Placeholders: FAIL; WARN inside quotes.
PLACEHOLDER = [
    ("placeholder", r"\[(?:your|author'?s?|insert|add|placeholder|name|date|citation|reference|source|year|institution|university|company|title)\b[^\]\n]{0,40}\](?!\()|\((?:Author|Name),? (?:Year|20XX|n\.d\.)\)|\blorem ipsum\b"),
    ("placeholder", r"[\[【〔［](?:插入|請填|填入|待填|待補|作者姓名|作者名|作者確認|姓名|日期|引用|出處|來源|單位名稱|機構名稱|年份|文獻|數據|數字|此處)[^\]】〕］\n]{0,30}[\]】〕］]"),
    ("unfilled number", r"(?<![A-Za-z])(?:XX|xx|ＸＸ|X\.X|N\.N)(?=\s?(?:%|％|年|月|日|人|位|篇|件|名|筆|次|元|萬|個|分|秒))|\b20XX\b|\b19XX\b"),
]

# 4. Revision notes: WARN.
EDITNOTE = [
    ("revision note", r"[（(](?:已|新)(?:修改|修訂|改寫|調整|補充|潤飾|刪除|更新)(?:處)?[）)]|[（(](?:新增|刪除|修改|修訂|改寫|潤飾)[）)]|(?:修改|修訂|潤飾|調整)(?:說明|重點|摘要|要點|紀錄)[:：]|主要(?:修改|調整|改動)(?:如下|包括|有)?[:：]|原(?:文|句)[:：].{0,80}?(?:改為|修改為|建議改為)[:：]"),
    ("revision note", r"^[^\S\n]*(?:\*\*)?(?:changes made|key changes|summary of changes|what I changed|edits made)(?:\*\*)?\s*:|\((?:revised|edited|rewritten|newly added)\)"),
    ("alternative versions side by side", r"^[^\S\n]*(?:\*\*)?(?:版本|選項)\s*[一二三四ABCD1-4][\s:：）)]|^[^\S\n]*(?:\*\*)?(?:option|version|alternative)\s*[1-4A-D]\s*[:)]"),
]

# 5. Markdown left after typesetting: WARN, only in .typ .tex .docx .pdf.
MARKUP = [
    ("Markdown bold", r"\*\*[^*\n]{1,80}\*\*"),
    ("Markdown heading", r"^[^\S\n]{0,3}#{1,6}[^\S\n]+\S"),
    ("Markdown link", r"\[[^\]\n]{1,80}\]\((?:https?://|#|www\.)[^)\s]+\)"),
    ("Markdown inline code", r"(?<![`\w])`[^`\n]{1,60}`(?![`\w])"),
]

# 6. Characters: invisible ones and emoji.
HIDDEN_FAIL = [
    ("Unicode tag character (can carry hidden text)", re.compile("[\U000E0000-\U000E007F]")),
              ("supplementary variation selector (can carry hidden data)", re.compile("[\U000E0100-\U000E01EF]"))]
HIDDEN_WARN = [
    ("zero-width character", re.compile("[\u200b\u200c\u200d\u2060\u2063]")),
    ("BOM inside the text", re.compile("(?<!^)\ufeff")),
    ("bidirectional control character", re.compile("[\u202a-\u202e\u2066-\u2069]")),
    ("narrow no-break space U+202F", re.compile("\u202f")),
    ("soft hyphen U+00AD", re.compile("\u00ad")),
    ("line or paragraph separator", re.compile("[\u2028\u2029]")),
]
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u26FF\u2B50\u2B55\u2705\u274C\u274E\u2757]")

QUOTE_SPANS = re.compile(r"「[^」]{0,400}」|『[^』]{0,400}』|“[^”]{0,400}”|\"[^\"\n]{1,300}\"|‘[^’\n]{0,200}’|《[^》\n]{0,60}》|〈[^〉\n]{0,60}〉")
EXEMPT = re.compile(r"residue-ok")
HASH_COLUMN = re.compile(r"\s*#(?!#)")


def _compile(rows):
    """Case-insensitive, with ^ and $ matching at every line."""
    return [(r[0], re.compile(r[1], re.I | re.M)) + tuple(r[2:]) for r in rows]


C_TOOL, C_PH, C_EDIT, C_MARK = map(_compile, (TOOL, PLACEHOLDER, EDITNOTE, MARKUP))
C_CHAT = _compile(CHAT_ZH) + _compile(CHAT_EN)


# ---- reading files ----
def docx_text(path):
    part = re.compile(r"word/(document|footnotes|endnotes|comments|header\d*|footer\d*)\.xml$")
    out = []
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if part.match(n)]
        if "word/document.xml" not in names:
            raise OSError("not a Word document (word/document.xml is missing)")
        for n in sorted(names, key=lambda x: (x != "word/document.xml", x)):
            x = z.read(n).decode("utf-8", "ignore")
            x = re.sub(r"</w:p>|<w:br[^>]*/>", "\n", x)
            x = re.sub(r"<w:tab/>", "\t", x)
            out.append(html.unescape(re.sub(r"<[^>]+>", "", x)))
    return "\n".join(out)


def pdf_text(path):
    try:
        r = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=120)
    except FileNotFoundError:
        raise OSError("pdftotext not found (install poppler)") from None
    if r.returncode != 0:
        raise OSError(f"pdftotext failed: {r.stderr.strip()[:200]}")
    if not r.stdout.strip():
        raise OSError("no text layer (a scanned or image-only PDF?)")
    return r.stdout


def read_text(path):
    ext = path.suffix.lower()
    if ext == ".docx":
        return docx_text(path)
    if ext == ".pdf":
        return pdf_text(path)
    return path.read_text(encoding="utf-8", errors="replace")


def _blank(m):
    return re.sub(r"[^\n]", " ", m.group(0))


def mask(text, ext):
    """Blank out what never reaches the deliverable (comments, code blocks, front matter),
    keeping length and line breaks so positions and line numbers stay right."""
    if ext in (".md", ".markdown", ".qmd", ".rmd", ".txt"):
        text = re.sub(r"<!--.*?-->", _blank, text, flags=re.S)
        text = re.sub(r"```.*?```", _blank, text, flags=re.S)
        text = re.sub(r"\A---\n.*?\n---[ \t]*(?=\n)", _blank, text, flags=re.S)
    elif ext == ".typ":
        text = re.sub(r"/\*.*?\*/", _blank, text, flags=re.S)
        text = re.sub(r"(?m)(?<!:)//.*$", _blank, text)
        text = re.sub(r"```.*?```", _blank, text, flags=re.S)
    elif ext == ".tex":
        text = re.sub(r"(?m)(?<!\\)%.*$", _blank, text)
        text = re.sub(r"\\begin\{(verbatim|lstlisting|minted)\}.*?\\end\{\1\}", _blank, text, flags=re.S)
    return text


def load_allow(path):
    """Patterns from the nearest .residue-allow, looking no higher than the repository root."""
    for d in Path(path).resolve().parents:
        f = d / ".residue-allow"
        if f.is_file():
            pats = []
            for line in f.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    try:
                        pats.append(re.compile(line))
                    except re.error:
                        pats.append(re.compile(re.escape(line)))
            return pats
        if (d / ".git").exists() or d == Path.home():
            break
    return []


def added_lines(path, ref):
    """Line numbers added since `ref`; None when git cannot tell (the caller reports an error)."""
    path = Path(path).resolve()
    def git(*args):
        return subprocess.run(["git", "-C", str(path.parent)] + list(args), capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
    try:
        if git("ls-files", "--error-unmatch", "--", path.name).returncode != 0:
            return None                           # untracked: the diff would be empty and look clean
        r = git("diff", "-U0", "--no-color", "--no-ext-diff", ref, "--", path.name)
    except FileNotFoundError:
        return None
    if r.returncode != 0:
        return None
    out = set()
    for m in re.finditer(r"(?m)^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", r.stdout):
        start, n = int(m.group(1)), int(m.group(2) or 1)
        out.update(range(start, start + n))
    return out


# ---- scanning ----
def scan_text(raw, ext=".md", genre="paper"):
    text = mask(raw, ext)
    lines = text.split("\n")
    starts, pos = [], 0
    for ln in lines:
        starts.append(pos)
        pos += len(ln) + 1
    quotes = [m.span() for m in QUOTE_SPANS.finditer(text)]
    quote_starts = [s for s, _ in quotes]
    blockquote = {i for i, ln in enumerate(lines, 1) if re.match(r"\s*>", ln)}
    hits = []

    def line_of(i):
        return bisect.bisect_right(starts, i)

    def in_quote(a, b):
        k = bisect.bisect_right(quote_starts, a) - 1
        return k >= 0 and b <= quotes[k][1]

    def add(level, cat, a, b, note=""):
        ln = line_of(a)
        shown = text[a:b].strip() or f"U+{ord(text[a]):04X}"
        hits.append({"level": level, "category": cat, "line": ln, "match": shown[:80],
                     "context": " ".join(text[max(0, a - 24):b + 24].split())[:140], "note": note,
                     "_line": lines[ln - 1]})

    quoted = "inside quotation marks; if it is quoted data, add residue-ok: reason"
    for cat, rx in C_TOOL:
        for m in rx.finditer(text):
            add(FAIL, cat, m.start(), m.end())
    for cat, rx in C_PH:
        for m in rx.finditer(text):
            if ext == ".typ" and m.group(0)[0] == "[":
                continue                          # [content] is Typst syntax; the built PDF is scanned instead
            if in_quote(m.start(), m.end()):
                add(WARN, cat, m.start(), m.end(), quoted)
            else:
                add(FAIL, cat, m.start(), m.end())
    for cat, rx, soft in C_CHAT:
        for m in rx.finditer(text):
            a, b = m.start(), m.end()
            while a < b and text[a].isspace():
                a += 1
            level, note = FAIL, ""
            if soft and genre == "letter":
                level, note = WARN, "may be a normal closing in a letter"
            if in_quote(a, b) or line_of(a) in blockquote:
                level, note = {FAIL: WARN, WARN: INFO}[level], quoted
            add(level, cat, a, b, note)
    for cat, rx in C_EDIT:
        for m in rx.finditer(text):
            add(WARN, cat, m.start(), m.end())
    if ext in MARKUP_STRICT_EXT:
        for cat, rx in C_MARK:
            if ext == ".typ" and cat in ("Markdown inline code", "Markdown heading"):
                continue                          # `raw` and #function are Typst syntax
            for m in rx.finditer(text):
                if ext == ".pdf" and cat == "Markdown heading" and HASH_COLUMN.match(m.group(0)):
                    continue                      # a "#" column in a table also starts a line; trust ## and up
                add(WARN, cat, m.start(), m.end())
    for level, rows in ((FAIL, HIDDEN_FAIL), (WARN, HIDDEN_WARN)):
        for cat, rx in rows:
            if ext == ".pdf" and cat.startswith("soft hyphen"):
                continue                          # pdftotext writes line-break hyphens as U+00AD
            for m in rx.finditer(text):
                add(level, cat, m.start(), m.end())
    for m in EMOJI.finditer(text):
        add(WARN, "emoji", m.start(), m.end())
    if genre == "paper":
        _scan_address(text, starts, blockquote, add)
    best = {}                                     # several rules on one spot: keep the most severe
    for h in hits:
        k = (h["line"], h["match"])
        if k not in best or ORDER[h["level"]] < ORDER[best[k]["level"]]:
            best[k] = h
    return sorted(best.values(), key=lambda h: (h["line"], ORDER[h["level"]]))


def _scan_address(text, starts, blockquote, add):
    """A paper does not say "I" and address the reader as "you" in one sentence; a chat reply
    does. This is the rule that can catch wording no list has seen. Quoted text is left out."""
    unquoted = QUOTE_SPANS.sub(_blank, text)
    for i, ln in enumerate(unquoted.split("\n"), 1):
        if i in blockquote:
            continue
        a = starts[i - 1]
        for sent in re.split(r"(?<=[。！？])|(?<=[.!?])(?=\s)", ln):
            if (re.search(r"我(?![們国國方校系輩])", sent) and re.search(r"[你您]", sent)) or \
                    (re.search(r"\bI\b", sent) and re.search(r"\byour?\b", sent, re.I)):
                add(WARN, '"I" and "you" in one sentence', a, a + len(sent))
            elif "您" in sent:
                add(WARN, "reader addressed as 您", a, a + len(sent))
            a += len(sent)


def scan_file(path, genre="paper", added_from=None):
    path = Path(path)
    raw = read_text(path)
    ext = path.suffix.lower()
    exempt = {i for i, line in enumerate(raw.split("\n"), 1) if EXEMPT.search(line)} if ext in TEXT_EXT else set()
    allow = load_allow(path)
    keep = None
    if added_from:
        if ext not in TEXT_EXT:
            raise OSError("--added-from works on text sources only (.md .typ .tex ...); scan a PDF or docx in full")
        keep = added_lines(path, added_from)
        if keep is None:
            raise OSError(f"git diff {added_from} failed (file not tracked, no such ref, or git missing)")
    out = []
    for h in scan_text(raw, ext, genre):
        line = h.pop("_line")
        if h["line"] in exempt or any(p.search(line) for p in allow) or (keep is not None and h["line"] not in keep):
            continue
        out.append(h)
    return out


def collect(paths):
    """(files to scan, files in the folders left out by name)."""
    files, left_out = [], []
    for p in map(Path, paths):
        if not p.is_dir():
            files.append(p)
            continue
        for d, dirs, names in os.walk(p):
            dirs[:] = sorted(x for x in dirs if not x.startswith((".", "_"))
                             and x not in SKIP_DIRS and x.split("-")[0] not in SKIP_DIRS)
            for n in sorted(names):
                f = Path(d) / n
                if f.suffix.lower() in TEXT_EXT | RENDERED_EXT and not n.startswith((".", "~$")):
                    (left_out if SKIP_NAME.search(n) else files).append(f)
    return files, left_out


# ---- self-test: each kind must ring once, and clean sentences must not ----
SELFTEST_HIT = [
    ("好的，以下是修改後的段落：本研究採用混合方法。", FAIL),
    ("您說得對，我知道了，這段確實需要調整。", FAIL),
    ("希望這對你有幫助！", FAIL),
    ("如果你需要，我可以再幫你精簡一點。", FAIL),
    ("作為一個 AI 語言模型，我無法確認這件事。", FAIL),
    ("截至我的知識更新日期，這項政策仍有效。", FAIL),
    ("Certainly! Here is a revised version of the introduction.", FAIL),
    ("As of my last knowledge update, the policy was in effect.", FAIL),
    ("I hope this helps. Let me know if you'd like further edits.", FAIL),
    ("This trend is well documented. :contentReference[oaicite:0]{index=0}", FAIL),
    ("Recent work confirms this citeturn0search3.", FAIL),
    ("See https://example.org/a?utm_source=chatgpt.com for details.", FAIL),
    ("如前人研究所示【4:0†source】。", FAIL),
    ("Corresponding author: [Your Name]", FAIL),
    ("受訪者共 XX 人，回收率 XX%。", FAIL),
    ("此處引用[插入引用]。", FAIL),
    ("Regenerate response", FAIL),
    ("hidden\U000E0041\U000E0042 text", FAIL),
    ("本段（已修改）說明研究限制。", WARN),
    ("Changes made: removed the repeated sentence.", WARN),
    ("我建議你把這段移到前面。", WARN),
    ("I would move this paragraph before your second section.", WARN),
    ("zero\u200bwidth", WARN),
    ("Replies such as \"Certainly, here is the revised version\" were coded as AI traces.", WARN),
]
SELFTEST_CLEAN = [
    "本研究以 72 位大學生為對象，採混合方法分析其作品。",
    "我們發現受試者在第二週後的參與度明顯回升。",
    "Participants rated the prototype on a seven-point scale (M = 4.2, SD = 1.1).",
    "收到問卷後，研究者逐份編碼。",
    "以下說明研究設計的三個階段。",
    "Of course-level outcomes, the first was retention.",
    "These findings suggest that sound prototyping supports early ideation.",
    "表 2 列出 2023 年的資料（n = 48）。",
    "專家審查後，量表題項修改如下：第 3 題刪去「經常」。",
    "如有疑問，受試者可隨時退出研究。",
    "The data are available from the [source](https://example.org/data).",
]


def selftest():
    bad = 0
    for s, want in SELFTEST_HIT:
        got = min((h["level"] for h in scan_text(s + "\n")), key=ORDER.get, default="nothing")
        bad += got != want
        print(f"  {'ok ' if got == want else 'BAD'} want {want}, got {got}: {s[:60]}")
    for s in SELFTEST_CLEAN:
        hs = scan_text(s + "\n")
        bad += bool(hs)
        print(f"  {'BAD' if hs else 'ok '} clean: {s[:60]}" + (f" -> {hs[0]['category']}" if hs else ""))
    print(f"-- self-test {'passed' if not bad else f'failed ({bad})'} --")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", metavar="PATH")
    ap.add_argument("--genre", choices=["paper", "letter"], default="paper")
    ap.add_argument("--added-from", metavar="REF", help="only lines added since this git ref")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="WARN also fails")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.paths:
        ap.print_usage(sys.stderr)
        return 2
    files, left_out = collect(a.paths)
    if not files:
        print("nothing to scan (.md .txt .typ .tex .qmd .docx .pdf)", file=sys.stderr)
        return 2
    report, unread = {}, []
    for f in files:
        try:
            report[str(f)] = scan_file(f, a.genre, a.added_from)
        except (OSError, zipfile.BadZipFile, subprocess.SubprocessError) as e:   # unread must not pass as clean
            unread.append(str(f))
            print(f"could not read {f}: {e}", file=sys.stderr)
    n = {lv: sum(h["level"] == lv for hs in report.values() for h in hs) for lv in ORDER}
    if a.json:
        print(json.dumps({"files": report, "counts": n, "unread": unread, "left_out": [str(f) for f in left_out]},
                         ensure_ascii=False, indent=1))
    else:
        for f, hs in report.items():
            if hs:
                print(f"\n{f}")
            for h in hs:
                print(f"  [{h['level']}] L{h['line']} {h['category']}: {h['match']}")
                print(f"         ...{h['context']}..." + (f" ({h['note']})" if h["note"] else ""))
        if left_out:
            print("\nleft out by file name (name a file on the command line to scan it): "
                  + ", ".join(f.name for f in left_out))
        print(f"\n-- AI residue | {len(report)} file(s) scanned | FAIL {n[FAIL]} | WARN {n[WARN]} | INFO {n[INFO]} --")
        if not n[FAIL] and not n[WARN]:
            print("   No hits means no known pattern. Someone still reads the PDF before it goes out.")
    if unread:
        return 2
    return 1 if n[FAIL] or (a.strict and n[WARN]) else 0


if __name__ == "__main__":
    sys.exit(main())
