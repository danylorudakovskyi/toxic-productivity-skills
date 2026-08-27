---
name: obsidian-to-apple-notes
description: Migrate an Obsidian vault into Apple Notes on macOS, preserving folder structure, rich-text formatting, and inline images and attachments. Use this skill whenever someone wants to move, copy, import, export, or sync notes from Obsidian (or any folder of markdown files) into Apple Notes, or asks how to get markdown notes with images into Notes, or mentions leaving Obsidian for Notes - even if they do not name a specific tool or say the word "migrate". Also use it when a previous Notes import came out with broken images, blank file attachments, garbled accented characters, or notes in the wrong folders.
---

# Obsidian to Apple Notes

Move a whole Obsidian vault into Apple Notes: one top-level folder in Notes,
the vault's subfolders recreated inside it, each markdown file a note with real
rich text, and every embedded image showing inline.

## Before you start

**Ask where the vault is before doing anything else — do not guess or search
for it.** Obsidian's iCloud vaults live in
`~/Library/Mobile Documents/iCloud~md~obsidian/Documents/<Vault>`. Others sit
anywhere on disk, and a machine can have more than one vault. Get the actual
path from the person and confirm it exists before running `convert_vault.py`.

Then confirm two more things, because they change what you build:

1. **Folder structure or flat.** Mirroring the vault's subfolders is almost
   always what people want; ask if they'd rather have everything in one folder.
2. **What to do with Obsidian-only syntax.** `[[wikilinks]]`, `#tags` and YAML
   frontmatter have no equivalent in Notes. The default here keeps them as
   readable text, which loses nothing. Offer stripping as an alternative.

Also tell them plainly, up front, what cannot survive the trip:

- **Created and modified dates.** Notes exposes them as read-only to scripting,
  and pasting always makes a new note. Every migrated note will be dated today.
  Their vault files still carry the real dates.
- **PDFs** come across as page images, not attached PDF files.
- **Very long titles** get truncated in the note list (Notes derives the title
  from the first line and shortens it). The full text is intact inside the note.

## Requirements

- macOS with the Notes app, signed into iCloud (subfolders need an iCloud or
  On My Mac account that supports nesting).
- `python3` — if missing, `xcode-select --install`. The `markdown` package is
  used when present but there is a built-in fallback converter, so no pip
  install is required.
- **Terminal needs Accessibility permission**, because the migration types
  Cmd-N and Cmd-V into Notes through System Events. System Settings → Privacy &
  Security → Accessibility → enable Terminal. Without it every paste fails with
  "not allowed to send keystrokes". Check this before starting, not after.
- Nobody touching the keyboard or mouse while the paste loop runs. It drives the
  real Notes window; a stray click sends a note to the wrong place.

## How it works

Three stages, each independently re-runnable:

```
convert_vault.py   vault  ->  work dir:  notes/*.html + manifest.tsv + folders.tsv
migrate.py         work dir ->  Apple Notes  (clipboard -> Cmd-N -> Cmd-V, folder by folder)
verify.py          Apple Notes  vs  vault  ->  missing / duplicated / misplaced
```

The middle stage is the surprising one. Every direct route into Notes — setting
a note's `body` over AppleScript, Notes' own *Import to Notes*, and its Markdown
importer — drops or corrupts images on current macOS. Building the note as RTFD
on the clipboard and pasting it is the only path that carries images through.
`references/why-this-approach.md` records exactly what each alternative produces;
read it before trying to "simplify" the approach, and read it if the person asks
why the migration works this way.

## Running the migration

Everything below runs **on the Mac itself**. Work from a copy of `scripts/`.

**1. Convert.** Point it at the vault. The work directory deliberately lives
outside the vault — if it landed inside an iCloud-synced vault, hundreds of
megabytes of intermediate files would churn through sync.

```bash
python3 scripts/convert_vault.py --vault "/path/to/Vault" --clean
```

Read its summary. Non-zero `warnings` means some embeds did not resolve; check
`~/.obsidian-to-apple-notes/work/warnings.txt`. `duplicate titles` matters
because notes sharing a title cannot be auto-relocated if a paste lands wrong.

**2. Pilot.** Never go straight to the full run. Send a handful of notes into a
throwaway folder and look at them:

```bash
python3 scripts/migrate.py --vault "/path/to/Vault" --root "Obsidian TEST" --limit 5
```

Then open Notes and actually look. You are checking four things: images render
inline (not as grey "File" boxes), accented and non-Latin characters are intact
(mojibake like `benefitâ€™s` means the encoding path broke), tables and code
blocks survived, and the notes are in the right subfolders. Pick pilot notes
that exercise the hard cases — one image-heavy, one with a table, one with
non-English text — rather than whichever five come first.

Clean up the pilot when you're happy:

```bash
osascript scripts/delete_folder.applescript "Obsidian TEST"
```

**3. Full run.** Expect roughly 4-6 seconds per note.

```bash
python3 scripts/migrate.py --vault "/path/to/Vault" --root "Obsidian"
```

Tell the person to leave the machine alone until it finishes. If it is
interrupted, just run the same command again — completed notes are recorded and
skipped.

**4. Verify.** This step is not optional:

```bash
python3 scripts/verify.py --vault "/path/to/Vault" --root "Obsidian"
```

A mistimed Cmd-N appends one note's content onto the previous note instead of
creating a new one, and nothing about that looks like a failure in the log. The
run will happily report "82 created, 0 failed" while two notes are missing. Only
counting afterwards catches it. Re-run whatever is missing:

```bash
python3 scripts/migrate.py --vault "..." --root "Obsidian" --only 0070.html,0071.html
```

Delete the note that swallowed them first (its neighbour in the manifest — the
one processed just before), and re-run that one too, otherwise it keeps the
merged content.

If several notes land wrong, the machine is running slower than the delays
assume. Raise them and re-run: `--settle 1.5`.

**5. Clean up.** Remove the work directory once verification is clean:

```bash
rm -rf ~/.obsidian-to-apple-notes
```

## When you cannot type into Terminal

Some agent environments grant terminal apps click-only access — you can see the
window and click buttons, but not type. A `.command` file solves this: it is an
executable shell script that Finder runs on a double-click, with no typing
involved. Write it into a folder you can reach, then double-click it in Finder.

```bash
scripts/make_launcher.sh "/path/to/folder/RUN.command" \
  "python3 '/path/to/scripts/migrate.py' --vault '/path/to/Vault' --root Obsidian"
```

Have the script write its output to a log file you can read afterwards, since
you may not be able to read the Terminal window reliably. One trap: editing a
`.command` with `sed -i` recreates the file and drops the executable bit, which
surfaces as "you do not have appropriate access privileges" on double-click —
re-run `chmod +x` after any edit. `references/restricted-environments.md` has
the rest of the details.

## When something looks wrong

`references/troubleshooting.md` maps symptoms to causes — grey "File" boxes,
mojibake, notes in the wrong folder, duplicate top-level folders, keystroke
permission errors. Check there before redesigning anything.

`references/notes-applescript.md` covers the Notes scripting quirks that shape
these scripts, the most important being that `container of folder` reports the
account for every folder no matter how deeply nested, so folder hierarchy cannot
be read that way.

## Reusing this for other sources

The pipeline is not Obsidian-specific past the front end. Any folder tree of
markdown files works as-is. To migrate from something else, replace stage 1 with
a converter that emits the same three artifacts — `notes/NNNN.html` (a complete
UTF-8 HTML document per note), `manifest.tsv` (`file<TAB>title<TAB>folder...`),
and `folders.tsv` — and stages 2 and 3 work unchanged.
