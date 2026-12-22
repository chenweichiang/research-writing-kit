# Reviewing Someone Else's Manuscript, Marking Up a Student's Draft

> Applies when the manuscript is not the author's own. `skills/paper-review` runs the five
> layers either way; this file holds what those two situations add. First decide which one
> it is: **A, an invited review** (anonymous, confidential, a review form to fill in) or
> **B, supervising a student** (the student is the author and has to do the revising).

## A. Invited review

### Before opening the manuscript

1. **May a reviewer use AI for this venue?** Read the author guidelines, the reviewer
   guidelines and the invitation with its attachments. If none of them says, report which
   documents were read and that no rule was found; do not report "allowed".
   - Handing the manuscript to an AI is forbidden: stop. The manuscript does not enter the
     conversation. Give the author the commands of the tools that run locally (Layer 1 and
     the uncited-claim scan) to run in their own terminal, and nothing else.
   - Disclosure is required: say where it has to be disclosed; the author fills it in.
   - No rule found: say so. Read the manuscript only when the author says so for this
     review. Whether to tell the editor is the author's decision; record it in the project
     notes, and neither hide it for them nor decide it for them.
2. **Keep the manuscript private.** Its own folder, a private repository if any, and a
   `.gitignore` that excludes the manuscript files from the first commit. No sentence of it
   goes into a web search or a third-party tool; verify with bibliographic data and public
   records only.
3. **Copy the delivery terms from the invitation**: deadline, the fields of the form,
   minimum length, the possible verdicts, how to return it.

### Writing the review

1. Read the whole text and write an internal issue list, most serious first, each item with
   a page number and the sentence it rests on.
2. **Check the citations** (`verify-citations`): every reference exists; where the full text
   is available, content and direction match. A source you could not obtain is "not
   checked", never a fault. **Before writing that the authors have a fact wrong, look it up
   at the official source yourself**: institutions get renamed, and a correct current name
   is easily "corrected" back to the old one.
3. The author decides the verdict and which points to raise. Split the list into "must be
   fixed" and "could be better"; the form carries the first group, the second stays in the
   issue list.
4. Write it plainly and briefly: the conclusion first, then the reasons, and for every
   point what the authors would have to do. About a page is usually enough unless the form
   sets a minimum.
5. If the venue supplies a Word form, fill it from a text source with a script and rebuild
   it after each change, as `skills/submit` does for manuscripts.

### Before it goes out

- Nothing in the review or the file identifies the reviewer:
  `tools/submit/anon_check.py` on the Word file (author fields, tracked changes).
- `tools/residue/ai_residue_scan.py` on the review; `tools/zh-tw/zh_localize.py` if it is
  in Taiwan Mandarin.
- Leave the signature blank for the author. If a form is signed and scanned, open the scan
  and check the signature and the page count before it is sent.
- Attach the files before drafting the e-mail text, and confirm on the sent copy that the
  attachment is there.

### Second round

Take last round's review and issue list and mark each point changed / partly / not changed
/ explained by the authors, with page numbers. Raise nothing new unless the revision itself
introduced it.

## B. Supervising a student

1. **Ask before questioning the topic.** It was often settled between the student and the
   supervisor. Record settled decisions in the project's `ADJUDICATED.md`.
2. **Privacy:** the student's files stay out of version control, and the student's name
   stays out of every file that gets committed.
3. Run the five layers and lead with the three or four most important problems.
4. **Mark up in two colours**, so the student can tell a correction from a question:
   - **Red text: change it as shown.** Typos, broken sentences, inconsistent terms, format,
     references. Strike the deleted words through and put the red replacement after them.
   - **Red text on yellow: think about it.** Research design, motivation, division of
     work, statistics, ethics. Place it after the paragraph, start it with "Please
     consider:", ask something specific, and **do not write the answer for the student**.
   - A box at the top of page one explains the colours and says to delete the box before
     submitting.
   - Ask for the Word or LaTeX original. A PDF converted to Word loses its layout, and
     every page then has to be checked.
5. Keep the student's own experience and wording in the motivation; do not turn the draft
   into the supervisor's voice. Statements about AI use describe what really happened and
   are not deleted.
6. **Final check before a student submits:** go through the reviewers' points one by one,
   check the citations, and hand over three files: the corrected version, a marked-up
   version, and a sentence-by-sentence change note. If the system takes only source files,
   say that the student has to carry the changes over.
7. The reply to the student starts with what works, then explains the colours, then the
   three things to do first. Whether to set a deadline is the supervisor's decision.

## Not here

The author's own paper got reviews: `skills/rebuttal`. Editing a co-author's manuscript:
`method/COLLABORATION.md`.
