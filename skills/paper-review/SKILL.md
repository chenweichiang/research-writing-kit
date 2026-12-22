---
name: paper-review
description: Five-layer quality check for an academic draft (any language). Use when the author says "check this paper", "proofread", "catch typos", "look at this as a reviewer", "check before I submit"; asks whether an AI left chat replies or placeholders in it (Layer 1), or whether it reads as AI-written (Layer 3, change list only); asks whether the reported statistics are self-consistent or look suspicious; wants a reporting-guideline check (COREQ / SRQR / CONSORT / STROBE / PRISMA) or asks which declarations are missing; asks whether figures still read for colour-blind readers or in black and white (`tools/figures/figure_a11y.py`), whether figure and table numbers in the typeset PDF are right or a figure is shrunk past legibility or runs off the column (`tools/figures/figure_check.py`); or whether a Chinese draft carries too much English or too many parenthetical glosses (`zh_gloss_scan.py --en`). Also for someone else's manuscript or a student's draft ("a journal asked me to review", "mark up my student's proposal"; `method/REVIEWING.md`). Reads the project's `ADJUDICATED.md` first (settled items are not re-raised); logs each round and says when to stop ("how many more rounds", `tools/review/review_rounds.py`). Mechanical layers run local tools when available (statcheck + scrutiny when R is installed). Unpublished drafts never go to third-party services. Minimal edits only; a rewrite-style native polish → co-author Phase 5.5.
---

# Paper Review: five-layer quality check

> After the conversation has been compacted and only the top of this file is visible:
> invoke this skill again before moving on to a later step (after compaction Claude Code
> re-attaches only about the first 5,000 tokens of each invoked skill).

> Generated from the Research Writing Kit; adapt to the author.
> Iron rules: **unpublished drafts never go to third-party cloud services** (never
> suggest a public AI detector), **minimal-edit** (don't rewrite the author's voice), **every
> criticism carries a quote from the text**.

> Author profile (filled at setup): field `<FIELD>` · language(s) `<LANGUAGE>` ·
> venues `<VENUES>` · mode `<lite | full>`.

## Step 0: Scope
🔴 **Read the project's `ADJUDICATED.md` first** (if there is none, ask whether an
equivalent record exists). Items listed there were checked and settled: an apparent
mismatch between a data field and the paper's wording, a number format that follows a
convention, a term kept on purpose. Do not re-raise them unless you have **new
evidence, stated explicitly**. A review that rediscovers a settled item costs a round
and makes the author answer the same question twice; a clean-context reviewer is the
most likely to do this, which is exactly why the file exists (see `doc-regress` §6).

If the project keeps a round ledger (`docs/review-rounds.tsv`, see "Rounds and when to
stop" below), run `tools/review/review_rounds.py` first and put the round number and
whether the stop condition is already met at the top of the report.

Confirm (or infer): file path; language (own / second / mixed); target venue
(affects Layer 4 rubric); which layers to run (default all; "just typos" = layers 1–2).

🔴 **Whose manuscript is it?** For an invited review or a student's draft, read
`method/REVIEWING.md` first (the review form, anonymity, two-colour mark-up, the reply). When the author is **reviewing someone else's
submission** (an invitation from a journal or conference, or reviewing on a colleague's
behalf), most venues' reviewer-confidentiality rules forbid putting the manuscript into
an AI tool (ACM's policy, see Layer 4 item 7), and the text counts as handed to a cloud
model the moment it enters this conversation, including sentences quoted back in a
tool's output. Default: collect the commands for the bundled Layer 1 tools and the
Layer 5 uncited-claim scan (all run on the author's machine) and give them to the author
to run in their own terminal. Reading the manuscript yourself, running any tool on it
for them, Layers 2–4 and Layer 5 item 1 happen only when the author says so for this
review and has confirmed that the venue allows it.

> Boundary: this skill **checks and does not rewrite**. "Help me look at this" =
> paper-review; "help me fix / rewrite / resubmit" → `co-author` (Phase 0.5 onboards the
> existing draft). If the author asks for edits mid-review, hand over rather than drift.

## Layer 1: Mechanical (bundled tools first, if usable; else careful read)
- **Bundled, zero-install (Chinese drafts):** run `tools/zh-tw/zh_localize.py` (Taiwan
  terms + 台/臺) and `tools/zh-tw/zh_ai_style.py` (Chinese AI fingerprint; also reports
  the 「並非…而是」 frame density and lists sentences over 120 characters) directly.
  They need nothing installed. For the voice gate, `tools/zh-tw/voice_lint.py`
  (also flags sentence-form headings and stock closers; add `--paper` for papers,
  proposals and applications, which follow the field's register rather than the
  author's personal habits). `tools/zh-tw/zh_gloss_scan.py`
  inventories parenthetical asides of 12+ characters for the term-first-mention check
  in Layer 3; with `--en` it lists English glosses after Chinese terms (repeats after
  the first mention flagged as such) and bare English words in Chinese prose, ranked
  by frequency. Proper nouns, model and software names and file names may stay; the
  rest usually becomes Chinese.
- **Internal wording that leaked into the deliverable (any language, even without a
  doc-regress setup):** working notes and progress reports do not belong in a submitted
  text. Typical leaks: "the author's local library" in a methods section, "author review
  and the second coder are not yet complete" in a results section. A quick scan:
  `grep -nEi "TODO|TBD|to be confirmed|not yet (complete|final|confirmed)|subagent|待確認|待補|(尚未|仍待)(完成|審定|補上|確認)|子代理" <draft>`;
  add the project's own working words (internal file names, code names).
- **AI residue (bundled, any language):** `python3 tools/residue/ai_residue_scan.py <source>
  [<typeset.pdf>]` finds chat replies ("Certainly, here is"), tool citation markers
  (oaicite, turn0search0), unfilled placeholders, revision notes, Markdown that survived
  typesetting and invisible characters. Scan the source and the PDF. FAIL must be fixed,
  WARN is judged; exemptions and limits: `method/AI_RESIDUE.md`.
- **Bundled (English drafts):** `tools/en/lt_check.sh` (grammar + US/UK spelling) if
  LanguageTool is installed; `tools/en/ai_style_diag.py` if the author built a corpus.
- **Bundled, zero-install (either language):** `tools/claims/overclaim_lint.py`: the
  overclaim candidates (`all / never / the only / proves / clearly / significantly`
  non-statistically, and the Chinese equivalents). Report-only; findings are adjudicated
  in Layer 3, not auto-fixed.
- **Quantitative drafts (if R + the packages are installed, see `setup/TOOLS.md`):**
  reported statistics get *recomputed*, not eyeballed. `statcheck` re-derives each
  APA-style test report (`t(28)=2.20, p=.03`) and flags rows where the p value doesn't
  match: `decision_error=TRUE` (the significance conclusion flips) is the serious kind.
  `scrutiny`'s GRIM test checks whether a reported mean is mathematically possible given
  N (integer scales): `consistency=FALSE` means ask for the raw data. Since scrutiny 1.0
  the mean is a number, not a string, and the decimal places, the number of items
  averaged and the data type have no defaults: `grim_map(tibble::tibble(x = 3.40, n = 28),
  digits_x = 2, items_averaged = 1, data_type = "integer")`. Take `digits_x` from how the
  paper printed the mean (3.40 is 2, even though R keeps it as 3.4), and `items_averaged`
  is the number of scale items averaged into the score, not the number of scale points
  (1 for a single item). Older examples that quote `x` fail with an error asking for
  `digits_x`. Limits: statcheck
  only parses APA-style reporting; mixed-model / CLMM tables escape it, so check those
  by hand against the stated method. **Don't hand-roll the recomputation when the
  packages are available.**
- **Lite / nothing installed:** do a careful mechanical pass yourself: typos,
  spacing/punctuation consistency, agreement, article/number, tense, US/UK mixing.
  For statistics, recompute what you can from the reported numbers and mark the
  verdicts lower-confidence than a package-verified pass.
Report, don't auto-apply; show a diff before any change. Collect into a "mechanical
fixes" list; filter false positives (proper nouns, terms of art).

### 1e: Figure colour accessibility (run whenever there are figures)

```bash
python3 tools/figures/figure_a11y.py figures/*.png
```

Journals are mostly printed in black and white, and ~8% of men have a red-green colour
vision deficiency. A figure that separates series by hue alone collapses for both.
Most venues' figure guidelines say outright that colour must not be the only carrier.

- **FAIL** = two colours collapse under a CVD simulation while being far apart in the
  original → that pair is carried by hue alone. Add shape/linestyle/direct labels, or
  change palette.
- **WARN** = contrast ratio below 1.4:1 in print (WCAG suggests ≥3:1 for graphical objects).
- 🔴 **Open the simulated images it writes.** The simulation is a linear approximation:
  "these two collapse" is reliable, "this figure is fine" is not a guarantee.

### 1f: Figures and tables in the typeset PDF (whenever there is a PDF)

```bash
python3 tools/figures/figure_check.py draft.pdf --out <tmp>/figcheck
```

Needs PyMuPDF (`pip install pymupdf`). Reports numbering gaps and duplicates, figures or
tables mentioned in the text without a caption (or captioned but never mentioned),
figures running past the text column (🟡) or the page edge (🔴), text in vector figures
under 6 pt, and rasters shrunk until their text is unreadable (font size estimated from
the effective dpi; a figure squeezed to save a page once ended up with about 3 pt axis
labels). Look at the cropped PNGs it writes. Comment markers in a review copy cause
reference noise; judge on the submission build.

## Layer 2: Semantic proofreading (Claude, strictly constrained)
Constraints (counter LLM over-correction): **minimal edit**: change only what's
wrong, don't rewrite or alter the author's register; output `before → after` per
line; **never add or delete words you didn't flag**; mark uncertain ones `[?]` for the
author; put the total edit count at the top.
- This layer fixes errors only. Whole passages that read like a translation, sentences
  chopped too short, or English that does not read natural need a **rewrite**: list them
  in the report and recommend co-author Phase 5.5 native polish (`zh-tw-native-editor` /
  `en-native-editor`), rather than rewriting here.

## Layer 3: Wording (de-AI + corpus anchoring)
1. Flag **LLM convergence words** (empirically AI-tells): e.g. *delve, intricate,
   notably, crucial, pivotal, multifaceted, underscore, leverage, comprehensive, realm,
   landscape, testament, seamless, robust* (when overused), and the equivalents in the
   author's language. Suggest more natural replacements.
2. Anchor key wording (contribution sentences, method verbs) to real academic
   frequency. **Bundled:** grep `data/academic-vocab/`: `avl_core_words.tsv` /
   `awl_families.tsv` (not shipped, if absent run `tools/vocab/fetch_awl.py` once; it is git-ignored) for single-word diction (informal word not in the list + has an
   academic synonym → suggest upgrading), `acl_collocations.tsv` for phrase
   collocations. With a field corpus (full mode) also check real frequency there.
   🔴 Word lists are anchors, not auto-replace: the final call is Claude reading the
   context, minimal-edit, with a quote.
3. Term consistency across the whole draft, and **term handling at first mention**:
   one of an in-place defining sentence / a parenthetical original-language gloss / a
   pointer to the full explanation. Parenthetical plain-language notes (「缺誰就少誰」,
   "i.e. whoever is missing…") become defining sentences; do **not** gather them into a
   glossary. Chinese: `zh_gloss_scan.py` lists the candidates.
3a. **Register.** Headings are noun phrases (a full-sentence or question heading is
   rewritten; `voice_lint.py` scans heading lines); over-long sentences are split unless
   they are enumerations. These came from a co-author's "not academic enough" verdict on
   a draft that every tool had passed. The tools measure them now, the judgement is
   still yours.
3b. **Contrast-sentence total** (same rule in every language, look at the total, not
   any single form): English = *not…but* + "X, not Y" + *rather than* + *instead of* +
   *not only* (`ai_style_diag.py`'s "contrast sentence total" line, flagged above the
   baseline's 90th percentile, with every hit listed); the bundled Chinese equivalent is
   並非／不是…而是 + 而非 + 而不是 + 不在於…而在於 + 與其…不如
   (`tools/zh-tw/zh_ai_style.py`, reported per thousand Han characters against a Chinese
   baseline). Keep only load-bearing contrasts; **state everything else plainly. Do not
   swap to a different contrast shape** (*rather than* → "X, not Y" is the same tic
   wearing different clothes; a real revision drives the *total* down, not just one
   variant of it).
4. **AI syntax-fingerprint pass** (beyond convergence words): em-dash / semicolon /
   rule-of-three density, sentence-length variance; English `ai_style_diag.py` also
   reports LLM convergence-word density as a percentile against a baseline of
   **same-genre, pre-2022** published papers by other people (never the author's own
   drafts) and prints the words that carry it. **Also run the grammar layer**
   `tools/en/biber_diag.py` (dozens of Biber-style register features against the
   baseline, read by direction; `--groups <venue>` compares against the target venue.
   It flags e.g. heavy nominalization or sentence-final gerund clauses, which a
   convergence-word scan alone misses. Only when a feature sits **above** the baseline
   p90, fix by converting the nominalization back to a verb or splitting the trailing
   "-ing" clause into its own sentence; inside the band leave it alone, and below p10
   the fix runs the other way), **the bundle
   layer** `tools/en/bundle_diag.py` (lexical bundles the draft repeats far more than
   the baseline does), and **the metadiscourse layer** `tools/en/metadiscourse_en.py`
   (Hyland stance / engagement / boosting-hedging markers against the baseline. A
   draft that under-uses hedges and reader-engagement relative to the baseline reads
   more certain than the evidence supports). **Look at the multiple, not only the
   percentile**: a feature sitting at 5× the baseline median but only the 69th
   percentile still needs fixing. The percentile alone can hide a long tail. Do
   punctuation surgery only on pure fillers; keep rhetoric doing conceptual work.
   Compare before/after. ⚠️ Never use a cloud detector. Unpublished drafts stay out of third-party services,
   and academic prose gives high false positives.
5. **Overclaim pass** (`tools/claims/overclaim_lint.py` from Layer 1, judged here).
   De-AI is not finished when the convergence words are gone: a draft that still says
   *proves*, *all*, *the only*, *clearly* reads as machine-written **and** hands a
   reviewer a substantive objection. Per candidate: does the reported evidence carry
   this word? Yes → keep (a real 0/72 or 100% result is data. Softening data is its
   own error). No → converge (all→most, never→rarely, prove→show/suggest, the
   only→one of the few, clearly→delete, the most X→a more X). **Quoted source text
   and object-language in quotation marks are out of scope**: the scanner cannot tell
   whose words they are, so skip them by hand. Minimal edit, with a quote, as elsewhere
   in this layer.
6. **English drafts: a human-eye cadence review.** The fingerprint tools in step 4 can
   be all green while the prose still reads as machine-polished to a person, because
   rhythm is not something they measure. After they run, dispatch the named agent
   `de-cadencing-scholar` (template `agents/de-cadencing-scholar.md`, strongest model
   tier) with only the draft path, the venue group and where to write its list. **Ask
   it for a change list, not edits** (this skill makes minimal edits only). The main
   conversation rules on each entry and folds the accepted ones into "Wording
   suggestions". Chinese drafts skip this step.

## Layer 4: Logic / argument / RQ (reviewer simulation, anti-bias rubric)
**Dispatch:** the named agent `clean-reviewer` (template `agents/clean-reviewer.md`). This
layer is judgment work and needs the strongest model at the highest effort; the agent
definition's frontmatter pins the effort once (the Agent call accepts an effort only from
Claude Code 2.1.292 on, and only when someone remembers to pass it), which is why it is a
named agent. Give it the draft and `ADJUDICATED.md` paths plus the anti-bias instructions and
rubric below (its definition holds only the common discipline). Without subagents, run this
layer as a separate pass that reads only the files.

**Anti-bias instructions (mandatory: LLM reviewers empirically inflate scores):**
task = **find weaknesses**, no praise; assume you must write the reject and see if the
author can rebut; ignore length, author/institution prestige, confident tone; **every
criticism carries a quote + location**, no quote → not allowed.

Rubric (score each 🔴fatal / 🟡major / 🟢minor):
1. **Contribution type** (empirical / artifact / methodological / theoretical / dataset
   / survey / opinion): which is this, is the bar met, does the contribution sentence
   overclaim?
2. **RQ quality** (Feasible/Interesting/Novel/Ethical/Relevant) + **alignment chain**:
   RQ → method → results → conclusion, unbroken?
3. **Argument structure:** each claim's evidence present? is the limitations section
   honest about what it omits?
4. **Method rigor:** effect sizes + CIs? multiple-comparison correction? Likert handled
   as ordinal? seeds? (qualitative: reliability / codebook / audit trail).
   - **4a. Qualitative, four items a qualitative reviewer always asks:** (i) **saturation**:
     is the criterion stated? (there is no power analysis for interviews; arguing
     sample size with statistical logic reads as inexperience); (ii) **reflexivity /
     positionality**: if the researcher is also the participants' teacher, that is a
     power relation with systematic effects on what students say; what was done to
     reduce it? (iii) **member checking**: done, or a reason given; (iv) 🔴 **quote
     translation procedure**, when interview quotes are translated for the paper: who
     translated, was it checked, are original-language quotes provided? Keep this
     separate from the back-translation iron rule for the *author's own* prose. That
     rule is about sign-off, this one is about evidence fidelity. Most often omitted,
     most often caught.
   - **4b. Reporting guideline:** pick by design: COREQ / SRQR (qualitative), TREND
     (non-randomized intervention), CONSORT (RCT), STROBE (observational), PRISMA
     (systematic review). If the target journal names one, that one wins; a required
     checklist that isn't attached means "revise before review".
   - **4c. Search strategy:** for drafts with a review-like component, are databases,
     query strings, dates, and inclusion/exclusion criteria reported? Without them the
     review isn't reproducible and "why did you miss X" has no answer.
5. **Related work:** positioned clearly? strawman? recent work in the last ~3 years that
   should be cited but isn't?
6. **Venue fit + current submission spec:** check the venue's **official current** page
   for length/format/blind rules, don't hardcode from memory, specs change yearly.
7. **Submission declarations, six items.** Missing ones are desk-reject or
   post-publication-accountability problems, not formatting. Check each for *required /
   present / accurate*:
   - 🔴 **Generative-AI use disclosure**: venues differ, so read the venue's row in
     `method/AI_DISCLOSURE.md` and re-check the official page before relying on it. ACM
     (policy version of 2026-05-14) no longer requires disclosure of AI used for
     writing, but AI used in the research itself (design, data, code, analysis, figures
     that depend on it) must be described in the methods section; other publishers set
     their own rules. Check the statement **matches reality**: a draft co-written with
     an LLM that declares "language polishing only" is a false disclosure.
     Reviewer-confidentiality rules at most venues forbid uploading a manuscript to a
     public LLM for review, the external basis for this skill's "no third-party
     uploads" rule.
   - **Research ethics**: approval or exemption number and institution in the Method;
     consent and identifiable-data handling stated.
   - **Data and code availability**: present, and true? ("available" with no link, or a
     key raw file that in fact isn't shared).
   - **Author contributions (CRediT)**: with multiple authors, especially students.
   - **Competing interests and funding**: disclosed, or an explicit "none".
   - **Pre-registration**, for quantitative effect claims: link present? Any hint of
     one that doesn't exist, or a post-hoc registration written as if prior?
   > Rule: **"the venue didn't ask" ≠ "not needed"**: AI disclosure and ethics go in
   > regardless. Reviewing your own pipeline's draft: same table as `co-author` 6-2a.

### Before acting on a reviewer simulation: check the length budget
Almost every simulated-review suggestion is "add a paragraph": more literature, more
limitations, more method detail. Accepted one by one, they push the draft past the
venue's word or page limit, and the next compression pass cuts what was just added (this
back and forth showed up in several projects within a month). So:
- Give every 🔴 / 🟡 finding an **estimated change in words** (or pages), and open the
  report with **current length / limit** (the limit from `venue-notes.md`; if it is not
  there, read the official page, not memory). Count the way the project counts (Word's
  word count, the typeset page count), not a quick `wc`.
- If accepting everything would exceed the limit, split the findings into **must take**
  (would be rejected otherwise: missing method detail, factual errors, missing
  declarations) and **take if space allows**, and list passages that could pay for them
  (repetition, detail that can move to an appendix). The author decides the trade.
- Open the report with one fixed line: **"Simulated review, not a requirement from the
  journal or the funder."** When the author forwards it or shows it to a co-author, it
  must not be mistaken for a real review. Real reviews go to `rebuttal`. Once the
  check is done, sending the paper (readiness, Word version, template and
  anonymization checks, upload) is the `submit` skill.

## Layer 5: Citation check (optional)
1. List all "claim + citation" pairs for human checking (citation hallucination is real).
   With a local PDF library (full mode), verify "does source X support claim Y" against
   the PDFs via `verify-citations`. Never upload unpublished text.
2. 🔴 **Uncited-claim scan**, the item most often skipped and most worth running:

   ```bash
   python3 tools/claims/uncited_claims_scan.py --src <draft>
   ```

   Step 1 only covers sentences that carry a citation marker. Quantitative, causal and
   superlative claims *without* one ("41 students showed…", "improved by 23%", "the
   first to…") are a structural blind spot of citation verification, and they are
   where the author's own evidence lives. Regex only, no LLM, any language. Each hit:
   add a citation · point to the data source · soften the wording. When reviewing
   someone else's draft this layer is where "where does that number come from?" gets
   asked. Superlative hits over-report in humanities prose (idioms read as novelty
   claims); for argument-driven papers run `--only quant causal`.

## Rounds and when to stop

A reviewer simulation always finds something; without a record, review has no end.
After ten rounds a draft can still show a "new" fatal item every round, with no way to
tell a new problem from a settled one raised again in different words.

1. After each round, append every fatal and major finding to the project's
   `docs/review-rounds.tsv` (template `tools/review/review-rounds.template.tsv`; minor
   findings are not logged). `repeat_of` names the earlier finding it repeats (an id
   from an earlier round, or an `A` number from `ADJUDICATED.md`); blank means new. When
   unsure, run `--suggest`: it lists "new" findings whose summary resembles an earlier
   one.
2. Run the ledger and paste its table at the top of the report:
   ```bash
   python3 tools/review/review_rounds.py docs/review-rounds.tsv [--adjudicated ADJUDICATED.md] [--suggest]
   ```
   Re-raising an adjudicated item (an `A` number, or one whose earlier disposition was
   `declined`) without new evidence in `note` is 🔴 and exits 1: the same rule as Step 0,
   enforced by the tool.
3. **Stop condition: two consecutive rounds with no new fatal and no new major
   finding.** When it is met, the report opens with "recommend stopping review"; what
   remains goes to submission and external review. If the author still wants another
   round, run it, and say in the report that the stop condition was already met. A
   finding that turned out to be a reviewing error is `withdrawn` and does not count as
   new.

## Output
```
# Paper Review: <file>
Simulated review, not a requirement from the journal or the funder.   (when Layer 4 ran)
Venue: <target> | Language: <lang> | Layers: <layers> | Round N (table from review_rounds.py; say so if the stop condition is met)
Length: <current> / <limit> (<how counted>) | if all findings were accepted: <estimate>
## 🔴 Fatal   ## 🟡 Major   ## 🟢 Minor
## Mechanical fixes (Layer 1)
## Semantic diff (Layer 2, before→after)
## Wording suggestions (Layer 3)
## Citations to verify (Layer 5)
```
Each issue: location + quote + problem + concrete fix. End with a pre-submission
checklist for the target venue.
