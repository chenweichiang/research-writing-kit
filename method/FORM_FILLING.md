# Filling in a Submission System While the Author Is Logged In

> Applies when the author has a browser that Claude can operate (for example the Claude in
> Chrome extension), logs in to the submission or grant system themselves, and asks Claude
> to fill in the fields or replace an uploaded file. Without such a browser, Claude
> prepares `submission-fields.md` and the author pastes (`skills/submit`, section 5).

## Who does what

| The author | Claude |
|---|---|
| Logs in, solves captchas and two-step verification | Reads the pages, lists the fields, fills them in, saves drafts |
| Presses submit, confirm, finish or anything else that sends | Replaces uploaded files, downloads them again and compares hashes |
| Ticks declarations, consents and undertakings made in their name | Shows what each declaration says and what it rests on |
| Signs and pays | |
| Decides amounts, categories and tracks | Checks the options against the text of the official call and recommends one |

"Do whatever is best" and "fill in as much as you can" do not extend to the left column.
If a permission prompt or a safety check stops an action, report which field it stopped at
and let the author approve it or do it; do not reach the same button another way.

## Before filling

1. **Prepare the values first.** `submission-fields.md`, one field per line: the field, the
   value, where the value comes from, the character limit. Values come from the current
   version of the manuscript, not from memory.
2. **Read the whole form before typing.** List which pages will be filled and which fields
   cannot be changed once the record is created; ask about those first.
3. **Sessions expire.** Find out how long the system stays logged in when idle, and save
   after every page. A change of network can also log the author out.

## While filling

- 🔴 **Never click a row of buttons by screen position.** Back, preview, save and submit
  often sit side by side, and a few pixels are enough to submit. Locate a button by its text or id,
  read that text back before pressing, and do not press anything whose text says submit,
  send, confirm submission or finish.
- 🔴 **Whether something was submitted is decided by the status list and the confirmation
  e-mail**, not by a dialog box or a guess about what it meant. If a wrong press is even
  possible, say so in the first sentence of the reply and name who can return the
  submission.
- Save each page, then **reload it and read the values back** against the list. "Saved" on
  the screen is not the check.
- When one number changes, check every place it occurs: manuscript, budget table, abstract
  and system. The system's own abstract and budget text do not follow the PDF.
- If the system computes a different total from the budget table (rounding, for example),
  stop and let the author choose which side to change.
- Leave missing information empty and list it. Never guess degrees, positions, awards or
  dates.

## Replacing a file

1. The file to upload is the current `VERSION` and has passed `version_check.py`.
2. After uploading, **download it from the system and compare the SHA-256** with the local
   file. Report "the system holds vX.Y.Z, identical to the local file".
3. Look at everything that has to change with it: title, abstracts, budget text,
   supporting documents, and any merged PDF the system builds (it usually has to be built
   again).
4. Write the replaced version, the time and the hash into the project's submission notes.
   While the system still holds the old version, the reply starts with "do not press submit
   yet".

## Report

For each page: saved, not filled, or needs the author. Then the version now in the system,
what the author has to press or decide, the deadline in their timezone, and, last, whether
anyone has pressed submit.

If a system is used again, keep a short note per system in the project (idle time, pages
without a save button, fields that reject pasted text). No account names, ID numbers or
manuscript numbers in it.
