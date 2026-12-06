#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["pymupdf"]
# ///
"""font_sizes.py: how much of a PDF's text is set at each font size, on which pages, and
which sizes fall below a required minimum.

Why it exists: a readiness check judged a proposal's "12 pt minimum" as met from the body
text alone. The tables were 11 pt, two large tables 10 pt, the reference list 9 pt and the
text inside figures 8 to 9.5 pt: over a third of the characters were below the rule.
pdffonts lists fonts but not sizes, and nobody can tell 11 pt from 12 pt by eye, so measure.

Usage:
  font_sizes.py draft.pdf                          # default minimum 12 pt
  font_sizes.py draft.pdf --min 11 --skip-first 1  # do not count the cover page

Output: characters per size (rounded to 0.5 pt), share of all text, page ranges; every size
below --min comes with a sample of its text, so you can tell whether it is body text, a
table, the reference list or a figure. Page numbers and running heads often have their own
rule: read the sample before calling a small size a violation.

Exit codes: 0 all text meets the minimum, 1 some text is below it, 2 no text layer found.
"""
import argparse
import collections
import sys

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz  # older package name
    except ImportError:
        print("font_sizes.py needs PyMuPDF: pip install pymupdf", file=sys.stderr)
        sys.exit(2)


def measure(path, skip_first=0):
    """(chars, pages, sample): characters per size, the pages each size occurs on, and up to
    about 40 characters of sample text per size."""
    doc = fitz.open(path)
    chars = collections.Counter()
    pages = collections.defaultdict(set)
    sample = {}
    for pno, page in enumerate(doc, start=1):
        if pno <= skip_first:
            continue
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    t = span["text"].strip()
                    if not t:
                        continue
                    sz = round(span["size"] * 2) / 2
                    chars[sz] += len(t)
                    pages[sz].add(pno)
                    if len(sample.get(sz, "")) < 30:
                        sample[sz] = (sample.get(sz, "") + " " + t).strip()[:40]
    return chars, pages, sample


def ranges(ps):
    """{1, 2, 3, 5} -> '1-3, 5'."""
    ps = sorted(ps)
    out, start = [], ps[0]
    for a, b in zip(ps, ps[1:] + [None]):
        if b != a + 1:
            out.append(str(start) if start == a else "%d-%d" % (start, a))
            start = b
    return ", ".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pdf")
    ap.add_argument("--min", type=float, default=12.0, help="required minimum size in pt (default 12)")
    ap.add_argument("--skip-first", type=int, default=0, help="skip the first N pages (a cover, say)")
    a = ap.parse_args()
    chars, pages, sample = measure(a.pdf, a.skip_first)
    if not chars:
        print("No text found (a scanned or image-only PDF?): font sizes cannot be measured.")
        return 2
    total = sum(chars.values())
    print("%7s  %7s  %6s  pages" % ("size", "chars", "share"))
    below = 0
    for sz in sorted(chars, reverse=True):
        low = sz < a.min
        below += chars[sz] if low else 0
        print("%5gpt  %7d  %6.1f%%  %s%s" % (sz, chars[sz], 100 * chars[sz] / total, ranges(pages[sz]),
                                             "  <- below the minimum" if low else ""))
        if low:
            print("%26s e.g. %s" % ("", sample[sz]))
    if below:
        print("\n%.1f%% of the text is below %g pt. Where the venue sets a minimum size, this item is "
              "not 'compliant': list which elements are small and let the author decide."
              % (100 * below / total, a.min))
        return 1
    print("\nAll text sizes meet the minimum of %g pt." % a.min)
    return 0


if __name__ == "__main__":
    sys.exit(main())
