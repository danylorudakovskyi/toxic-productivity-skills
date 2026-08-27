# obsidian-to-apple-notes

Move an Obsidian vault into Apple Notes on macOS — folder structure, rich-text
formatting, and **inline images** intact.

It works as a [Claude skill](https://docs.claude.com/en/docs/agents-and-tools/agent-skills/overview)
(drop the folder into your skills directory and ask Claude to migrate your
vault), and the scripts also run perfectly well on their own from a terminal.

## What you get

```
Obsidian                         <- one folder in Apple Notes
├─ 00 Daily Notes
├─ 02 Areas
│   ├─ English
│   └─ Software Engineering
└─ 04 Literature Notes
    ├─ Communication
    └─ Hobbies
        └─ Курс по Фотографии
```

Each markdown file becomes a note with real rich text: headings, bold and
italic, bullet and numbered lists (nested), tables, monospaced code blocks,
working links, `☐`/`☑` checkboxes. Embedded images render inline. HEIC and WebP
are converted to PNG; PDFs come in as page images. `[[wikilinks]]`, `#tags` and
YAML frontmatter are preserved as readable text rather than silently dropped.

## What does not survive

Worth knowing before you start:

- **Created and modified dates.** Notes exposes them as read-only to scripting
  and pasting always creates a new note, so everything is dated today. Your
  vault files still have the real dates.
- **PDFs as attached files** — they arrive as rendered page images.
- **Very long titles** are truncated in the note list. The body is complete.

## Requirements

- macOS with Notes, signed into iCloud
- `python3` (`xcode-select --install` if missing). The `markdown` package is
  used when available; there is a built-in fallback so no pip install is needed.
- **Terminal needs Accessibility permission**: System Settings → Privacy &
  Security → Accessibility → enable Terminal. The migration types Cmd-N/Cmd-V
  into Notes and cannot work without it.

## Usage

```bash
# 1. convert the vault
python3 scripts/convert_vault.py --vault "$HOME/Library/Mobile Documents/iCloud~md~obsidian/Documents/MyVault" --clean

# 2. pilot a few notes into a throwaway folder, then look at them in Notes
python3 scripts/migrate.py --vault "…/MyVault" --root "Obsidian TEST" --limit 5
osascript scripts/delete_folder.applescript "Obsidian TEST"

# 3. the real run — then leave the machine alone (~4-6s per note)
python3 scripts/migrate.py --vault "…/MyVault" --root "Obsidian"

# 4. check what actually landed
python3 scripts/verify.py --vault "…/MyVault" --root "Obsidian"

# 5. clean up
rm -rf ~/.obsidian-to-apple-notes
```

Interrupted runs resume: re-running skips notes already done.

## Why it pastes instead of just scripting Notes

Because nothing else carries images. On current macOS, setting a note's `body`
over AppleScript turns embedded images into blank "File" attachments; Notes' own
*Import to Notes* and *Import Markdown* drop them too. Building each note as
RTFD on the clipboard and pasting it is the only route that works.
[`references/why-this-approach.md`](references/why-this-approach.md) has the full
comparison table — eleven approaches, what each one actually produces.

The trade-off is that the migration drives the real Notes window with synthetic
keystrokes, so **don't touch the keyboard or mouse while it runs**, and don't
skip step 4 — a mistimed keystroke can merge two notes silently, and the log
will still say everything succeeded.

## Using it with other note apps

Only stage 1 is Obsidian-specific. Any folder of markdown files works as-is. To
migrate from something else, write a converter that emits `notes/NNNN.html`,
`manifest.tsv` (`file<TAB>title<TAB>folder…`) and `folders.tsv`; stages 2 and 3
are unchanged.

## Layout

```
SKILL.md                        instructions (this is what Claude reads)
scripts/convert_vault.py        markdown -> HTML + manifest
scripts/migrate.py              the paste loop
scripts/verify.py               vault vs Notes diff
scripts/*.applescript           folder handling, pasting, placement, reporting
scripts/to_clipboard.js         HTML -> RTFD -> clipboard  (the load-bearing bit)
scripts/pdf_to_png.js           PDF pages -> PNG via PDFKit
references/                     why this approach, Notes scripting quirks,
                                troubleshooting, restricted agent environments
```

## Credits and license

Built from a real migration of an 82-note, 115-attachment vault, including all
the approaches that turned out not to work. MIT licensed — see [LICENSE](LICENSE).
