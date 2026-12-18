#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""version_check.py: pre-delivery version check for a manuscript or deliverable project.

Checks VERSION, CHANGELOG, the delivery folder, PDF metadata, the body text of the
submission copy, and git tag reuse. The rules are in method/VERSIONING.md. Why a
mechanical check: version drift raises no error; it surfaces the day a co-author
asks "which version am I looking at?" or a reviewer sees "v0.29.1" in the body text.

What is checked:
  - VERSION exists and is X.Y.Z (a two-part X.Y is accepted with a warning)
  - the newest CHANGELOG.md section is the same version (write the changelog first, then build)
  - the delivery folder holds exactly one version, and it is VERSION
  - delivered PDFs carry the version in Title / Subject / Keywords (needs pdfinfo)
  - the body text of each submission file has no version string and no review-copy footer
    (needs pdftotext for PDFs)
  - the VERSION tag (vX.Y.Z) has not been changed since it was tagged: a tagged version
    is a delivered one and must not be reused
  - the delivered files are not older than VERSION (bumped but not rebuilt = FAIL) or than
    any manuscript source file (.md .typ .qmd .tex .bib .csl .yaml; notes, ledgers and the
    changelog do not count) (edited but maybe not rebuilt = WARN)
  - no text left behind by an AI session in the delivered and submission files: chat replies,
    tool citation markers, unfilled placeholders = FAIL, the uncertain kinds = WARN
    (tools/residue/ai_residue_scan.py; reports written for the author are left out by name)
  - at the end it prints the absolute path of every delivered file: quote those lines when
    reporting a delivery, so nobody has to ask "where is the file, is it the latest one?"

Delivery folders: `latest/` (also `latest-submission/`) and snapshots in
`versions/vX.Y.Z/`. The Chinese names `最新交付/`、`最新投稿檔/` and `版本/` are
accepted too; whichever exists is used.

Usage:
  version_check.py <project or manuscript dir> [--latest latest] [--submission submission.pdf ...] [--json]
Exit code: 0 = no FAIL; 1 = at least one FAIL
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "residue"))
try:
    import ai_residue_scan as residue
except ImportError:
    residue = None   # reported as a WARN, never as a pass

SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
LEGACY = re.compile(r"^(\d+)\.(\d+)$")
VER_IN_TEXT = re.compile(r"(?<![\d.])v?(\d+\.\d+(?:\.\d+)?)(?!\d|\.\d)")  # a version followed by an extension (.docx) still counts
REVIEW_FOOTER = re.compile(r"review copy|審閱稿|draft v\d", re.I)
LATEST_NAMES = ("latest", "latest-submission", "最新交付", "最新投稿檔")
VERSIONS_NAMES = ("versions", "版本")
FAIL, WARN, OK = [], [], []
DELIVERED = []   # absolute paths of the delivered files, printed last
# Manuscript sources: editing one means the deliverable has to be rebuilt. Notes, ledgers and
# review records are not sources.
SOURCE_RE = re.compile(r"\.(md|typ|qmd|tex|bib|csl|yaml|yml)$", re.I)
NOT_SOURCE = {"CHANGELOG.md", "README.md", "CLAUDE.md", "ADJUDICATED.md", "skeleton.md", "venue-notes.md",
              "search-log.md", "method-decision.md", "analysis-plan.md", "TODO.md", "NOTES.md"}
SKIP_DIRS = {"versions", "版本", "docs", "node_modules", "__pycache__", "out", "build", "_build", "regress",
             "tests", "references-pdf", "refs-pdf", "notes"} | set(LATEST_NAMES)


def find_up(start, name):
    d = os.path.abspath(start)
    for _ in range(4):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
        d = os.path.dirname(d)
    return None


def changelog_top(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^#{2,3}\s+v?(\d+\.\d+(?:\.\d+)?)\b", line)
            if m:
                return m.group(1)
    return None


def pdf_meta(path):
    try:
        out = subprocess.run(["pdfinfo", path], capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return None            # pdfinfo missing: the caller reports it once
    return " ".join(ln for ln in out.splitlines() if ln.split(":")[0] in ("Title", "Subject", "Keywords"))


def pdf_text(path):
    try:
        return subprocess.run(["pdftotext", path, "-"], capture_output=True, text=True, timeout=60).stdout
    except Exception:
        return None


def residue_check(delivered, submissions):
    """Scan the delivered files for AI residue. A file that cannot be read is a WARN, not a pass."""
    if residue is None:
        WARN.append("tools/residue/ai_residue_scan.py not found: the delivery was not scanned for AI residue")
        return
    seen, left_out = set(), []
    for f in [os.path.realpath(s) for s in submissions] + delivered:
        name = os.path.basename(f)
        if f in seen or os.path.splitext(f)[1].lower() not in residue.TEXT_EXT | residue.RENDERED_EXT:
            continue
        seen.add(f)
        if f in delivered and residue.SKIP_NAME.search(name):
            left_out.append(name)
            continue
        try:
            hits = residue.scan_file(f)
        except Exception as e:  # noqa: BLE001 (any unreadable file has to surface)
            WARN.append(f"{name} was not scanned for AI residue ({str(e)[:80]}): scan or read it by hand")
            continue
        bad = [h for h in hits if h["level"] == residue.FAIL]
        maybe = [h for h in hits if h["level"] == residue.WARN]
        if bad:
            FAIL.append(f"{name} has {len(bad)} piece(s) of AI residue (line {bad[0]['line']}: "
                        f"\"{bad[0]['match'][:40]}\"): run ai_residue_scan.py, fix the source and rebuild")
        elif maybe:
            WARN.append(f"{name} has {len(maybe)} possible piece(s) of AI residue to judge "
                        f"(line {maybe[0]['line']}: {maybe[0]['category']})")
        else:
            OK.append(f"{name} has no known AI residue")
    if left_out:
        OK.append("not scanned for AI residue (written for the author): " + ", ".join(left_out))


def git(root, *args):
    try:
        r = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True)
    except FileNotFoundError:
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def main():
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("root", help="project or manuscript directory")
    ap.add_argument("--latest", default="",
                    help="the folder holding only the current version (default: latest/ or latest-submission/, "
                         "or the Chinese names, in the directory or its parent)")
    ap.add_argument("--submission", nargs="*", default=[],
                    help="submission copies: the body text must not carry a version")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    root = os.path.realpath(a.root)   # macOS /var is /private/var: without normalising both sides, relative paths come out wrong

    vf = find_up(root, "VERSION")
    ver = None
    if not vf:
        FAIL.append("no VERSION file (the single source of the version, see method/VERSIONING.md)")
    else:
        with open(vf, encoding="utf-8") as f:
            ver = f.read().strip().lstrip("v")
        if SEMVER.match(ver):
            OK.append(f"VERSION = {ver} ({os.path.relpath(vf, root)})")
        elif LEGACY.match(ver):
            WARN.append(f"VERSION = {ver} is the old two-part convention; use X.Y.Z for new projects")
        else:
            FAIL.append(f"VERSION content \"{ver}\" is not a version")
            ver = None

    cl = find_up(root, "CHANGELOG.md")
    if ver and cl:
        top = changelog_top(cl)
        if top is None:
            FAIL.append("CHANGELOG.md has no \"## X.Y.Z (date)\" version heading")
        elif top != ver:
            FAIL.append(f"CHANGELOG top section is {top} but VERSION is {ver}: write the CHANGELOG first, then build")
        else:
            OK.append("CHANGELOG top section = VERSION")
    elif ver:
        WARN.append("no CHANGELOG.md (every version needs a record of what changed, on what basis, for whom)")

    latest = a.latest or next((os.path.join(d, n) for d in (root, os.path.dirname(root))
                               for n in LATEST_NAMES if os.path.isdir(os.path.join(d, n))), "")
    if latest and ver:
        files = [f for f in os.listdir(latest) if not f.startswith(".")]
        seen = set()
        for f in files:
            for m in VER_IN_TEXT.finditer(f):
                if "." in m.group(1) and not re.fullmatch(r"(19|20)\d{2}\.\d+", m.group(1)):
                    seen.add(m.group(1))
        rel = os.path.relpath(latest, root)
        vdir = next((n for n in VERSIONS_NAMES if os.path.isdir(os.path.join(os.path.dirname(latest), n))),
                    "版本" if re.search(r"[一-鿿]", os.path.basename(latest)) else "versions")
        if not files:
            WARN.append(f"{rel} is empty")
        elif seen - {ver}:
            FAIL.append(f"{rel} mixes in other versions: {', '.join(sorted(seen - {ver}))} "
                        f"(it holds only the current version; move old ones to {vdir}/)")
        elif ver not in seen:
            FAIL.append(f"no file name in {rel} carries {ver}: has the deliverable been rebuilt?")
        else:
            OK.append(f"{rel} has only {ver}")
        no_meta_tool = False
        for f in files:
            if f.lower().endswith(".pdf"):
                meta = pdf_meta(os.path.join(latest, f))
                if meta is None:
                    no_meta_tool = True
                elif ver not in meta:
                    WARN.append(f"PDF metadata (Title / Subject / Keywords) of {f} has no version")
        if no_meta_tool:
            WARN.append("pdfinfo (poppler) not found: PDF metadata was not checked")
        # Is the delivery current? Asked again and again ("is this the latest version, where is
        # the file?"): VERSION newer than the delivered files = bumped but not rebuilt (FAIL); a
        # manuscript source newer than them = edited but maybe not rebuilt (WARN, with file names).
        if files:
            oldest = min(os.path.getmtime(os.path.join(latest, f)) for f in files)
            if vf and os.path.getmtime(vf) > oldest + 1:
                FAIL.append(f"VERSION is newer than the files in {rel}: the version was bumped but the "
                            "deliverable has not been rebuilt")
            newer = []
            for d, dirs, fs in os.walk(root):
                dirs[:] = [x for x in dirs if not x.startswith(".") and x not in SKIP_DIRS
                           and os.path.realpath(os.path.join(d, x)) != os.path.realpath(latest)]
                for f in fs:
                    if SOURCE_RE.search(f) and not f.startswith(".") and f not in NOT_SOURCE:
                        fp = os.path.join(d, f)
                        if os.path.getmtime(fp) > oldest + 1:
                            newer.append(os.path.relpath(fp, root))
            if newer:
                WARN.append("these sources are newer than the delivered files (edited but not rebuilt?): "
                            + ", ".join(sorted(newer)[:8])
                            + (f" and {len(newer) - 8} more" if len(newer) > 8 else ""))
            for f in sorted(files):
                DELIVERED.append(os.path.join(os.path.realpath(latest), f))

    for s in a.submission:
        if s.lower().endswith(".pdf"):
            txt = pdf_text(s)
            if txt is None:
                WARN.append(f"pdftotext (poppler) not found: body text of {os.path.basename(s)} was not checked")
                continue
        else:
            with open(s, encoding="utf-8", errors="ignore") as f:
                txt = f.read()
        hits = {m.group(0) for m in VER_IN_TEXT.finditer(txt) if ver and m.group(1) == ver}
        if hits or (ver and REVIEW_FOOTER.search(txt)):
            FAIL.append(f"body text of submission copy {os.path.basename(s)} shows a version or a review-copy marker: "
                        "a submission copy carries the version only in its file name and metadata")
        else:
            OK.append(f"submission copy {os.path.basename(s)} has no version in its body")

    residue_check(DELIVERED, a.submission)

    gr = git(root, "rev-parse", "--show-toplevel")
    if ver and gr:
        gr = os.path.realpath(gr)
        tag = "v" + ver
        if git(gr, "rev-parse", "-q", "--verify", f"refs/tags/{tag}") is not None:
            rel = os.path.relpath(root, gr)
            changed = git(gr, "diff", "--name-only", tag, "HEAD", "--", rel)
            dirty = git(gr, "status", "--porcelain", "--", rel)
            if changed is None or dirty is None:
                FAIL.append(f"git failed to list changes since {tag}: the tag-reuse check did not run")  # a failure must not read as "no changes"
            elif changed or dirty:
                FAIL.append(f"{tag} is tagged (= delivered) and has changed since: bump the version, do not reuse {ver}")
            else:
                OK.append(f"{tag} is tagged, no changes since")

    if a.json:
        print(json.dumps({"version": ver, "fail": FAIL, "warn": WARN, "ok": OK, "delivered": DELIVERED},
                         ensure_ascii=False, indent=1))
    else:
        for x in OK:
            print("  ✓ " + x)
        for x in WARN:
            print("  🟡 " + x)
        for x in FAIL:
            print("  🔴 " + x)
        if DELIVERED:
            print("  delivered files (quote these lines when you report the delivery):")
            for x in DELIVERED:
                print("    " + x)
        print(f"-- version {ver or '?'} | FAIL {len(FAIL)} | WARN {len(WARN)} --")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
