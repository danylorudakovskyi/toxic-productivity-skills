# Why the clipboard, and not something simpler

Every obvious route into Apple Notes was tried on macOS 27 (Notes 4.x) against a
real 82-note vault with 115 attachments. All of them get text into Notes. Only
one of them gets **images** into Notes. This file records what each one actually
produces so nobody has to rediscover it.

## Results

| Approach | Text | Images | Verdict |
|---|---|---|---|
| AppleScript `make new note with properties {body: html}`, images as `data:` URIs | correct | grey box labelled "File · 51 KB" | **no** |
| Same, with `;name=pic.png` in the data URI | correct | grey box labelled "File", no size | **no** |
| Same, `<img>` wrapped in `<figure>`, given `alt`/`title`/`width` | correct | grey box | **no** |
| Same, body wrapped in a full `<html><body>` document | correct | grey box | **no** |
| Same, `src="file:///…/pic.png"` | correct | image block, correct aspect ratio, never loads | **no** |
| Same, `src="http://127.0.0.1:8765/pic.png"` from a local server | correct | image block, correct size, never loads even with the server running | **no** |
| Notes ▸ File ▸ *Import to Notes*, HTML with `data:` URIs | correct | empty "File" attachment | **no** |
| Notes ▸ File ▸ *Import to Notes*, HTML with relative `src` | correct | broken-image placeholder | **no** |
| Notes ▸ File ▸ *Import Markdown*, relative `![](assets/pic.png)` | correct | image silently dropped | **no** |
| **HTML → `NSAttributedString` → RTFD → clipboard → Cmd-V** | correct | **renders inline** | **yes** |

Two details worth keeping in mind about the import menu items, in case they look
tempting: *Import to Notes* treats a selected folder as "navigate into", so you
cannot import a folder tree by selecting it, and *Import Markdown* accepts one
file per invocation. Both drop everything into a folder called `Imported Notes`
regardless.

## Why the clipboard route works

`NSAttributedString`'s HTML reader decodes `data:` URIs into real
`NSTextAttachment`s. Serialising that to RTFD keeps the attachment bytes inline,
and RTFD (`com.apple.flat-rtfd`) is the pasteboard flavour Notes reads with
attachments intact. It is the same path a normal copy-paste from a browser takes,
which is why it is the one Apple keeps working.

The cost is that pasting needs a real UI: a window, focus, and synthetic
keystrokes. That is where the fragility lives, and it is why the pipeline has a
verification stage instead of trusting the run.

## Things the pasting loop gets wrong, and the fixes

**Notes landing in the wrong folder.** `show folder` returns before the window
has finished switching. If Cmd-N fires during that gap the note is created in the
previously displayed folder. Two mitigations, both in the scripts:

- create every folder up front, before any pasting — folder creation is the
  slowest UI transition, and doing it inside the loop is what makes notes drift
- after pasting, `place_note.applescript` moves the note into the intended
  folder if it is somewhere else

**Two notes merging into one.** If Cmd-N is swallowed entirely, Cmd-V appends
into the note that is already open. The log still reports success. This is the
reason `verify.py` exists. On a slower machine, raise `--settle`.

**Mojibake** (`benefit's` → `benefitâ€™s`). The HTML reader guesses Latin-1
unless told otherwise. Both belts are used: a `<meta charset="utf-8">` in every
generated document, and `CharacterEncoding: 4` in the reader options.

## What is genuinely impossible

- **Original created/modified dates.** Read-only to Notes scripting, and pasting
  creates a new note. Nothing in this pipeline can change that.
- **PDFs as attached files.** The clipboard path carries images; PDFs go in as
  rendered page images instead.
- **Untruncated long titles.** Notes derives the title from the first line and
  shortens long ones for the list. The body keeps the full text.

If preserving dates matters more than images, the only alternative is generating
Evernote `.enex` files and using Notes' Evernote importer, which does carry
created/modified timestamps and real file attachments. It costs you exact folder
placement (everything arrives under `Imported Notes` and has to be moved
afterwards) and the importer is picky about the XML. That trade is worth
offering to the person rather than deciding for them.
