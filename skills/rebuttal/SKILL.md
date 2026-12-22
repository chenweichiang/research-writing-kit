---
name: rebuttal
description: Point-by-point response to reviewers, plus the revision table that backs it. Use when the author says "the reviews came back", "write a rebuttal", "respond to the reviewers", "major/minor revision", "point-by-point response", "response to reviewers", "R&R", or "revision table". When a reviewer asks how the literature was searched, the answer comes from the co-author `search-log.md`; never rerun a search after the fact and present it as the original strategy. The core rule is to never change something that was right just to please a reviewer, and never leave a point unanswered.
---

# rebuttal: response to reviewers & revision table

> Generated from the Research Writing Kit; adapt to the author.

## What kills an R&R

Three failures, none of them about ability:

| Failure | What it looks like | Caught by |
|---|---|---|
| **Unanswered point** | The reviewer raised 14 things, the letter answers 11. Editors read them side by side. | Phase 1 numbering + Phase 5 check |
| **Promised, not done** | The letter says "we have revised this"; the manuscript is unchanged. | Phase 3 (every point maps to a location) |
| **Revised into a worse paper** | A correct claim or analysis is changed to satisfy a reviewer. | Phase 2 (DECLINE is a legitimate verdict) |

**🔴 The letter is an academic argument, not proof of obedience.** Reviewers can
misread, can ask for things outside the study's scope, and can contradict each other.
Accepting needs a reason; declining needs a better one. Unreasoned compliance is as
unprofessional as unreasoned refusal.

## Phase 1: Split (do not merge, do not skip)

Break the reviews into the smallest answerable units, numbered `R<reviewer>.<n>`
(the editor's own letter is `E.<n>`). **One sentence with two demands is two rows**:
merging is how you answer half of something the reviewer remembers asking in full.

Tag each: **type** (substantive / addition / clarity / format / misread), **severity**
(BLOCK / MAJOR / MINOR), and **conflict**: when two reviewers want opposite things,
flag it, then say so explicitly in the letter and explain which way you went.

Record in `rebuttal/points.tsv` (template in `tools/rebuttal/`).

## Phase 2: Decide every verdict *before* editing

| Verdict | When | Requires |
|---|---|---|
| `ACCEPT` | The point is right | Say what you will actually change, not "this will be corrected". When the point rests on a paper or a fact, check it against the source (the PDF, Crossref, your own library) before accepting: a reviewer can misremember a paper too |
| `PARTIAL` | Right direction, too big an ask (e.g. a whole new experiment) | How far you went, why not further, and what you offer instead |
| `DECLINE` | Misread, out of scope, or it would make the paper worse | **Evidence**: where the manuscript already answers it, or the methodological reason |

Deciding while you edit means drifting into accepting everything.

**Who drafts the verdict table:** the named agent `clean-reviewer` (template
`agents/clean-reviewer.md`). Adjudication is judgment work and needs the strongest model at
the highest effort, which the agent definition's frontmatter pins once, so no call has to
pass it. Give it only the
full reviews, the manuscript, `ADJUDICATED.md` and the venue rules as file paths, and ask for
a verdict, basis and exact location for every point. The main session then checks each
verdict's basis and that no point is missing before Phase 3. Without subagents, draft the
table in a separate pass that reads only those files.

🔴 **The right fix for a `misread` is not to comply. It is to rewrite so it cannot be
misread again.** If a reviewer read it wrong, the passage was probably unclear. Explain
the intent in the letter *and* fix the passage; that persuades more than defending it.

**"How did you search the literature?"** Answer from the co-author `search-log.md`
(databases, query strings, dates run, inclusion criteria, hits per step). If no log was
kept, report what can be reconstructed and label it as reconstructed. Do not rerun a
search now and present it as the original strategy.

## Phase 3: Revise, with locations

Record every change in `rebuttal/revisions.tsv`: `point_id | location | evidence | before | after`
(the columns of `tools/rebuttal/revisions.template.tsv`; `check_response.py` reads
`evidence` for every `DECLINE`).

- `location` must be findable: `S4.2, 2nd paragraph`, not "the Method section"
- `DECLINE` rows use `-` for location but **must** fill `evidence`
- If the manuscript is in git: one commit per point, message starting with the point id.
  The table can then be generated from the log.
- **Native-polish the revised passages before writing the letter**: run `co-author`
  Phase 5.5 on the passages this round changed (Chinese `zh-tw-native-editor`, English
  `en-native-editor`; both return change lists only, and the main session adjudicates each
  item). The order matters: the letter pastes the revised text, so polishing after the
  letter leaves the letter quoting text that no longer matches the manuscript. The `after`
  column of `revisions.tsv` holds the polished version.

## Phase 4: Write the letter

Four beats per point: **quote it → respond → say where you changed it → paste the new text.**

Tone: thank without grovelling ("we thank the reviewer for pointing this out" is
enough); hold your ground without fighting ("we understand this concern, but…" rather
than "the reviewer has misunderstood"); never promise future work to dodge something
you should handle now.

Think in the author's language, write in the venue's. **An English letter first goes to
`en-native-editor`** (a letter may grow, so its self-check runs with `--allow-grow`), **then
through `paper-review` Layer 3 and a de-cadencing pass** (`agents/de-cadencing-scholar.md`,
file path only) before it ships. Editors read many letters and an LLM-polished
cadence is as visible there as in the paper.

## Phase 5: Verify before sending 🔴

```bash
python3 tools/rebuttal/check_response.py \
    --points rebuttal/points.tsv \
    --revisions rebuttal/revisions.tsv \
    --letter rebuttal/response-letter.md
```

Checks four things a human rereading their own letter will miss: every point answered;
every ACCEPT/PARTIAL mapped to a real location; every DECLINE carrying evidence; no
orphan point numbers (the classic renumbering slip). Non-zero exit = not ready to send.

Scan the letter and the revised passages for text an AI session left behind
(`python3 tools/residue/ai_residue_scan.py rebuttal/response-letter.md`), and, in Taiwan
Mandarin, for non-local terms (`python3 tools/zh-tw/zh_localize.py <file>`). An editor who
finds "Here is the revised response" at the top of a letter stops reading it as yours.

## Deliverables

- the response letter (or the venue's required format)
- the revision table, if the venue asks for one
- **clean** manuscript, plus a **marked** one where required
  (`latexdiff old.tex new.tex > diff.tex`, then compile `diff.tex` with the engine the
  manuscript uses, `xelatex` or `tectonic` for CJK; or tracked changes in Word). Check that
  `latexdiff` is installed before promising a marked PDF (`which latexdiff`; it ships with
  TeX Live and is in Homebrew), and ask before installing it. Without it: Word manuscripts
  use tracked changes, and two `.docx` versions can be compared with
  `tools/collab/docx_diff.py`; Typst or Markdown sources have no dedicated tool, so run
  `git diff --word-diff` on the two versions of the source and turn the result into the
  revision table

## Venue differences, check the current cycle, don't assume

Response rules differ as much as submission rules. Look them up for the current cycle
and **record them in the project's `venue-notes.md`** (the same file `co-author`
Track B writes), so the next revision round doesn't rediscover them:

- **ACM/IEEE conference rebuttals**: often a hard character limit, and usually **no new
  experiments**, clarification only
- **Journal major revision**: normally unlimited, expects point-by-point + marked copy
- **Double-blind**: nothing in the letter may identify you, institution, project name,
  or a self-citation phrased as your own

## Not this skill

Quality of the revised prose → `paper-review`. Sending the revision and the letter
(Word version, template and anonymization checks, upload, filing the confirmation) →
`submit`. Literature a reviewer asked for: specific papers named → `fetch-refs` gets the
full texts; "you missed work on X" with nothing named → search for it the way co-author
Phase 1 Track A does (your own library first, then OpenAlex and Semantic Scholar searches
and citation snowballing with `tools/refs/snowball.py`), read each candidate in full before
citing it, and add this round's searches to `search-log.md`. Checking that your citations
say what you claim → `verify-citations`.
