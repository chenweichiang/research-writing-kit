---
name: fetch-refs
description: Collect the PDFs of a paper's references so they can be verified. Use when the author says "get me the reference PDFs", "collect the references", "fetch references", "pull the cited papers". Also does citation snowballing (bundled `tools/refs/snowball.py`, for "who cites this paper", "find follow-up work", "snowball the references", "forward citations") and a literature map (`tools/refs/lit_map.py`, candidate classics by co-citation within a batch of literature, not global citation count; a starting point for judgment, not a verdict, for "what are the classics in this field", "who does everyone in this area cite"). Also lists what is still missing for the author to download by hand, after subtracting their own PDF library (`tools/refs/missing_refs.py`, for "what's still missing", "give me the DOIs to download"), and files what they downloaded (`tools/refs/inbox_ingest.py`, for "I downloaded them, file them", "clean up my downloads"). Multi-source, open-access first; verifies each PDF's content actually matches the citation before filing.
---

# fetch-refs: collect reference PDFs

> After the conversation has been compacted and only the top of this file is visible:
> invoke this skill again before moving on to a later step (after compaction Claude Code
> re-attaches only about the first 5,000 tokens of each invoked skill).

> Generated from the Research Writing Kit; adapt to what's installed.
> Feeds `verify-citations`. **Only download what you're authorized to**. Respect
> paywalls and licenses; prefer open access.

## Input
A `.bib` file, a reference list, or a list of DOIs/titles.

## Lite mode (no installs, Claude + web)
For each reference:
1. Resolve identity: title + authors + year + DOI (Crossref lookup). An entry that has
   only a DOI must get its title and first author from Crossref
   (`https://api.crossref.org/works/<doi>`) before anything else: without them there is
   nothing to verify a downloaded file against, and an automated check rejects every
   candidate. A title filled in this way still gets a look at the first page.
2. Find an **open-access** full text: Unpaywall / OpenAlex / Semantic Scholar /
   arXiv / the author's own page. Prefer the publisher's OA version, then a
   preprint.
   Unpaywall's API wants the author's real e-mail address in the `email` parameter and
   refuses placeholders such as `you@example.com` with HTTP 422 ("Please use your own
   email address"). A 422 means the source was never queried, not that no open-access
   copy exists; ask the author whether to use their address.
3. **Verify the file matches the citation** before trusting it: open it, confirm
   title/authors/year line up (guards against "right link, wrong file"). Compare
   **phrase sequences, not bags of words**: in HCI/design, titles are full of
   *design / human / experience / tools*, so word overlap alone passes a completely
   different paper that cites the right one (a book's record matched to a paper that
   quotes it, at 67–83 % word overlap). Tiering: phrase similarity **≥ 0.85 →
   verified**; word overlap high but phrases short → **`LOW-CONFIDENCE`, kept but
   listed visibly for the author**, never silently passed; below that → rejected.
   **Short titles need two more checks.** Phrase matching has almost no discriminating
   power on a title of two or three words: *Annotated portfolios* (Gaver & Bowers
   2012) was matched to a later paper whose title and body use those two words, at
   phrase similarity 1.00, and the wrong file was filed as verified. So even at
   ≥ 0.85, downgrade to `LOW-CONFIDENCE` and write down the reason when either fires:
   (a) the first page prints a DOI and the bib's DOI appears nowhere in the first
   pages (ignore template placeholders such as `10.1145/nnnnnnn.nnnnnnn`, and a bib
   that carries an arXiv DOI for what is now a published version); (b) the title has
   three content words or fewer and the first author's surname does not appear
   anywhere in the first eight pages (fold diacritics first: PDF text often splits
   them, as in `Vallg˚arda`). Measured on 504 already-collected PDFs from 15 paper
   projects, these two downgraded only that one wrong file. A looser third check
   (author name within the first 250 characters) misfired on 17 book covers and JSTOR
   cover pages and was dropped. (c) **The first page carries an arXiv identifier from
   three or more years after the bib year.** The first two digits of an arXiv ID are the
   upload year, and a 1991 article is not a 2023 preprint. On 733 collected PDFs this
   caught two wrong files filed for old classics (recent preprints that discuss the
   classic and share its title words and surname); one had passed as verified at
   phrase similarity 1.00. Downgrade only: authors do upload old papers years later.
   Two normalisations come before any comparison: Unicode NFKC, so publisher ligatures
   match (Elsevier prints `Ofﬂoading` with a single `ﬂ` character), with split-off
   accent marks removed first; and **Chinese or Japanese titles are compared as
   character strings** (Han characters, letters and digits only; the first 12
   characters of the title must appear in the first pages; Simplified and Traditional
   are folded together when OpenCC is installed). A word-based check scores every
   Chinese title 0 and rejects the right file.
   Honest limit: papers that cite each other share surnames and vocabulary and no
   content check catches all of them; the aim is to turn silent passes into visible
   doubt, not to claim a clean filter.
3a. 🔴 **Files already in the folder get the same check.** A file the author put
   there, a previous run's download or a copy from their library is not proof that it is
   the cited work; one proposal cited two classics from files that turned out to be other
   papers, found only when someone read them. Check them like new downloads, but **only
   flag, never move or delete**: in a measurement of 733 collected files, every file that
   failed the check was one the check cannot read (a chapter inside a proceedings volume,
   a garbled text layer, a poor OCR scan, the author's own work, a non-PDF), while the
   real wrong files had passed and were caught only by the identity checks above. List
   the flagged ones for the author to open.
3b. **An OA flag is not a download.** Index records (`oa_status=green`, a
   `best_oa_location` URL) point at institutional repositories that move or shut down
   while the index stays as it was. If the fetch fails, report "needs a browser".
   Don't argue from the flag that it should have worked, and don't retry to timeout.
4. File as `NN [Author Year] Title.pdf`; keep a manifest (what was found, what
   wasn't, and why; verification tier per file).
5. Paywalled with no OA version → record it as **not obtained**; do not fabricate
   content from the abstract.
6. **Mark the author's own works** (self-citations, co-authored prior work, an
   anonymous poster) in the manifest. If the collection is later fed into a style
   corpus as the "other people's writing" baseline, **remove those first**: a
   baseline containing the author's own prose cancels out the de-AI diagnosis.

## Full mode (bundled `tools/refs/pdf_fetch.py` + two installs)
`pip install curl_cffi patchright`, then:

```bash
python3 tools/refs/pdf_fetch.py --bib references.bib --out refs-pdf
python3 tools/refs/pdf_fetch.py --no-browser --out refs-pdf   # OA sources only, fast
```

It layers three ways of getting a file: open-access resolvers (incl. **Europe PMC,
CORE, OpenAIRE**, which the usual four miss), then a browser-like HTTP client,
then **your own Chrome on a persistent profile**, using your own access.

At the end of a run it lists sources that hit a quota (429), refused requests (4xx) or
**timed out or failed on the network**. The items those sources should have covered are
"lookup failed", not "no open-access copy": rerun later before handing the entry to the
author. (A timeout used to read as "no results": Europe PMC's search answers in 13 to
20 seconds, the timeout was 20, and papers with an open copy were reported as missing. It
now gets 45 seconds.)

🔴 **No DOI is not "unobtainable".** Bib entries without a `doi` field used to be
skipped before any source was tried, and arXiv preprints, whose bib carries only an
`eprint`, are exactly that case (measured: 13 of 24 entries in one bib, all freely
available, all skipped; 10/24 → 23/24 obtained after the fix). The tool now reads
`eprint` / arXiv URLs and, failing that, resolves the title on arXiv then OpenAlex:
**exact title match only**, because near-matches are collisions (`LoRA` vs `QA-LoRA`;
a three-word title vs an unrelated 1969 paper). Only books and chapters without a DOI
are handed back as `MANUAL` (find by ISBN). In lite mode do the same by hand: search
the title before declaring an entry unobtainable.

⚠️ **"The file matches the citation" does not mean "the file is complete."** Some
publisher links for books return a *preview*: front matter, chapter 1, and the full
bibliography (MIT Press: 245-page book → 51 pages; the title page is there, so a title
check passes). Used for citation verification, such a file gives **false negatives**:
a sentence cited from chapter 4 is not found, and the citation is wrongly marked
unsupported. Note the page count against the book's length in the manifest, mark
`PREVIEW-ONLY`, and say so when reporting. The verify-the-file-matches step
above stays mandatory either way. Only fetch what you are entitled to: this uses
*your own* access in a real browser session, exactly as you would by hand.

### Publisher pages behind a browser check (measured, 2026-08-30)
- **The HTTP client alone does not open them.** curl_cffi rescues edge-403s (T&F),
  but ACM / Wiley / SAGE / AIP / Elsevier still answer `cf-mitigated: challenge` +
  "Just a moment...".
- **Your own browser does.** The same pages load in your installed Chrome on a
  persistent profile, as they do when you open them by hand; ACM yields the PDF
  directly.
- **Responsible use.** Publishers' terms allow downloading single articles for your own
  research and prohibit systematic or bulk downloading, even with valid access. Keep a
  run to one paper's references. The browser layer pauses between items (`--pause`,
  default 5 s), stops at `--max-browser` (default 100) and never clicks a "verify you
  are human" check; if one appears, you click it in the window or the item is reported.

### The part that matters more than the hit rate: say *why* it failed
Reporting everything unobtained as one "needs a browser" bucket is what makes a
collection run useless. The author cannot tell which items deserve five more
minutes. Classify instead:

| tag | meaning | what the author should do |
|---|---|---|
| `PAYWALL` | no entitlement | no tool fixes this — ILL, ask the author, look for an author-hosted copy |
| `CAPTCHA` | a human must clear it once | clear it in the profile, then re-run (it expires — warm right before the batch) |
| `NO-LINK` | page rendered, no PDF found | **the only bucket where the tooling can still improve** |
| `CHALLENGE`/`TIMEOUT`/`ERROR` | transient | re-run |

On a real 46-reference bibliography this moved 11/46 → 30/46, and, more usefully,
left **zero** items in `NO-LINK`: every remaining miss was a genuine entitlement gap
the author could act on.

### Field notes worth knowing before you write your own
- **`/doi/pdf/` is often not a PDF.** Wiley's returns a 49 KB HTML viewer shell (the
  file is at `/doi/pdfdirect/`); SAGE's `/doi/reader/` and `/doi/epub/` are shells too;
  T&F's returns the landing page itself. **Always check the `%PDF-` magic bytes**.

- 🔴 **A source can return HTTP 200 and still be dead (measured 2026-09-19).**
  OpenAIRE was parsed with a `\.pdf` regex over the whole JSON blob: zero hits on
  every DOI tried, because what it returns are repository **landing pages**. The
  call succeeded, the list came back empty, and nothing ever looked wrong. If a
  source has never produced a file, test it with a DOI you know it holds before
  assuming the source simply has poor coverage.
- **Landing pages belong to the browser layer, not the HTTP layer.** Downloading one
  gives HTML that fails the magic-byte check, and the trail ends there. Pass them as
  `extra_urls`, and — because the fetch order is "in-page fetch → return on paywall →
  navigate" — also retry each repository page as a landing page of its own, or the
  big publishers short-circuit before those urls are ever tried.
- **Pin the identifier on anything fuzzy.** Loose matching in repository APIs
  returns other papers; drop any url that embeds a different DOI.
  Never the extension or the content-type.
- **You cannot build Elsevier's URL.** It is `/pii/{PII}/pdfft?md5=…`, a one-time
  per-session token readable only off the rendered page, and it then returns an HTML
  interstitial that hops once more. Capture the response body instead.
- **Link discovery needs three signals**: URL shape, link text, **and class /
  aria-label / title**. An icon link has empty `textContent`: one journal portal
  ships `<a href="/submission/api/download?id=…" class="icon pdf"></a>`, where only
  the class gives it away. Missing that signal missed the article 100% of the time.
- **Scope the candidates.** SAGE reference lists link other papers' PDFs; without a
  same-host-or-contains-our-DOI filter you cheerfully download the wrong file.
- **Hanging is worse than failing**: a failure moves on, a hang takes the batch with
  it. Three guards earn their keep: an `AbortController` on the in-page fetch (the
  browser's `fetch()` has no timeout; one non-responding URL hung a run for 193 s), a
  dialog/popup handler on every page (a login dialog freezes the whole tab), and
  downloads on a throwaway page (navigating the main page can make Chrome close it,
  after which *every* remaining item fails).
- ❌ **Zotero translation-server cannot do this.** It looks like the perfect answer
  (700+ publisher translators), and its metadata is excellent, but `attachments` is
  always null in every output format: the server has no attachment-download capability
  at all. It is a metadata service, not a retrieval service.

## The missing list and filing manual downloads (bundled, zero-install)

Whatever the fetcher could not get, the author downloads by hand. The same exchange
repeats on every project: "what's still missing?", "list the DOIs", "isn't that one
already in my library?", a pile of publisher-named files in the downloads folder, "file
them and clean up". Two tools fix the routine.

🔴 **Subtract the author's own library before handing them a missing list.** A
hand-written list will contain papers they already hold.

```bash
# 1) what is really missing: entries with no refs-pdf/<citekey>.pdf (or a hand-filed "NN [Author Year] Title.pdf"
#    matching it), minus the author's library
python3 tools/refs/missing_refs.py --bib references.bib --pdfdir refs-pdf --library ~/papers
#    library match = year + first-author surname + title similarity (three gates);
#    --apply copies unique library matches into refs-pdf/; ambiguous matches are listed for you, not the author
#    writes refs-pdf/_missing.md (for the author: doi.org links, URLs, ISBNs) and _missing.tsv
#    also content-checks the PDFs already in refs-pdf/ (rule 3a): doubtful ones are listed on screen and in
#    refs-pdf/_check_present.md, never moved; --no-check-present skips it
#    @software / @dataset / @online entries are listed as "no full text needed", not as missing;
#    Chinese titles and names are matched (two-character tokens), and BibTeX accents are decoded first
#    ({\'e} → e), so a Chinese or accented title in the library is no longer reported missing

# 2) after the author has downloaded them (default: ~/Downloads, last 72 hours; preview first, no --apply)
python3 tools/refs/inbox_ingest.py --bib references.bib --pdfdir refs-pdf
#    --apply                      file each match as refs-pdf/<citekey>.pdf, log it in refs-pdf/_inbox_log.tsv
#    --library DIR --to-library   also copy into the library as "<Surname> <Year> - <Title>.pdf" (skips duplicates by SHA-256)
#    --clean                      move only the filed sources (and identical copies) to the Trash; needs --apply
#    --all / --hours N            widen or narrow the download window
```

Downloads are verified like any fetched PDF (phrase match, identity doubts, preview
flag): a file is not trusted because the author supplied it. Publisher-style file names
and the DOI on the first page are both matched. Without `pdftotext` the content check
is skipped and matches fall back to DOI and file name, marked unverified. Four cases are
not filed and go back to the author: the DOI matches but the content is another item
(supplementary file, erratum, wrong download); one file looks like two missing entries;
a file matches no missing entry (left untouched in the downloads folder); the content
does not match.

Report: how many were filed (and how many low-confidence or preview-only), which files
fell into each of the four not-filed cases, how many entries are still missing, how many
were added to or skipped in the library, and how many downloads were cleaned up.

## Citation snowballing (bundled, zero-install)
Collecting reference PDFs is *backward* (what the draft cites). The kit's
`tools/refs/snowball.py` (Python stdlib only, kit path is in CLAUDE.md) adds three
directions: **forward** (who cites X: for related work, and for "you missed recent
work" checks), **backward** (what X cites), **related** (OpenAlex similar works).
With a whole `.bib` as seeds it aggregates: papers hitting more seeds (`seed_hits`)
are the most likely should-have-read literature.

```bash
# one paper: who cites it (sorted by citation count, top 30 printed)
python3 tools/refs/snowball.py --doi 10.1145/1240624.1240704 --direction forward --limit 100
# a whole bib as seeds: aggregate + dedupe, read high seed_hits first
python3 tools/refs/snowball.py --bib references.bib --direction forward --limit 50 --out snowball.csv
```

- Primary source OpenAlex; on 429 (daily quota, resets midnight UTC) forward falls
  back to Semantic Scholar automatically. backward/related need OpenAlex itself:
  a 429 there means **quota, not "no results"**; rerun after the reset. Without a key
  OpenAlex returns only the first 200 records of a query (401 after that): for a larger
  `--limit`, set `OPENALEX_API_KEY` (a free account); otherwise the run says it is incomplete.
- forward and backward also query **OpenCitations** (keyless, open CC0 citation data),
  independently of OpenAlex, so one source failing does not hide the other. It returns
  DOIs only: rows that only OpenCitations knows have an empty title. The `sources`
  column says which services returned each row; a source that failed is listed as
  "not checked" at the end, never counted as zero.
- Semantic Scholar's shared keyless pool is often full. A free key (`S2_API_KEY` in the
  environment) gives you your own limit; the script spaces calls about a second apart
  and backs off on 429/503 either way.
- Passing `--email you@example.org` is optional but polite (OpenAlex's faster pool).
- Once candidates are chosen, add their DOIs to the `.bib` and run the collection
  flow above, discovery and fetching chain into one line.

## Literature map (`lit_map.py`): candidate classics and recent high-impact work
Snowballing answers "who does this one paper connect to"; `lit_map.py` answers
"**who does this whole batch of literature co-cite**". A starting point for judging
what counts as a classic (a classic is not just "highest global citation count"; see
`method/RIGOR_PROCESS.md` stage 3).

```bash
python3 tools/refs/lit_map.py --query "research through design" --from-year 2007 --limit 200 --out map.md --csv refs.csv
python3 tools/refs/lit_map.py --dois seeds.txt --out map.md      # a hand-picked seed set instead
```

- Output: a co-citation ranking (count, share, number of distinct venues citing it) +
  the most-cited recent work in the window.
- **This is a candidate list, not a verdict**: still check by hand whether each one is
  cited across different camps, whether it's been replicated or overturned, and whether
  it's since been retracted: "cited by N distinct venues" is a rough proxy, not proof.
- `--save-json` saves the raw OpenAlex data if you want to hand it to a full
  bibliometric mapping tool (e.g. R's `bibliometrix`) for a complete science map.
  **Query with `title_and_abstract`**, not full-text search. Full-text search surfaces
  cross-field high-citation noise (a methodology paper used everywhere, unrelated to
  your topic). **OpenAlex bills by usage**; a 429 means the day's quota is spent.
- When the candidate list runs into the hundreds and you need a systematic or scoping
  review, screen with **ASReview** (`asreview lab`, local, optional install, see
  `setup/TOOLS.md`) rather than reading all of them.

## Output
A folder of named PDFs + a manifest table (obtained / OA / paywalled-missing),
ready for `verify-citations`. When reporting, give how many were obtained and, of
those, how many are `LOW-CONFIDENCE` and how many `PREVIEW-ONLY` (list both by name,
since each needs a human look); count the unobtained separately as `PAYWALL` /
`CAPTCHA` / `NO-LINK`; and say how many books without a DOI are left for a manual
ISBN search. Snowballing adds a ranked candidate list (or CSV); the
literature map adds a co-citation ranking.
