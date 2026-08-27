# Troubleshooting

## Images show as grey "File" boxes instead of pictures

The note was created by setting AppleScript's `body` property rather than by
pasting. Notes turns `data:` URIs in `body` into untyped attachments. Use
`migrate.py`, which goes through the clipboard. See
`why-this-approach.md` for the full comparison.

## Images are missing entirely

Either `to_clipboard.js` failed (its output starts with `ERR:` — check
`migration.log`), or the source file could not be read. `migrate.py` logs
`! missing attachment: <path>` when an attachment is gone from the vault. For
iCloud vaults, a file that has been evicted from local storage downloads on
first read, so a slow first run is normal rather than a failure.

## Text like `benefitâ€™s` or `Ð¡Ð»Ð¾Ð²Ð¾`

UTF-8 read as Latin-1. Every generated document should contain
`<meta charset="utf-8">` and `to_clipboard.js` should pass
`CharacterEncoding: 4`. If you have modified either, restore both.

## "osascript is not allowed to send keystrokes"

Terminal lacks Accessibility permission. System Settings → Privacy & Security →
Accessibility → add and enable Terminal, then run again. If Terminal is already
listed, toggle it off and on — the permission goes stale after app updates.

## Notes land in the wrong folder

The Notes window had not finished switching folders when Cmd-N fired. Run with
`--settle 1.5` (or higher). `place_note.applescript` already relocates
misplaced notes automatically, but it only acts on notes whose title is unique
in the vault, since moving by title with duplicates could shuffle the wrong one.
`convert_vault.py` reports the duplicate-title count for exactly this reason.

## `verify.py` reports fewer notes than expected

A Cmd-N was swallowed and one note's content was pasted onto the end of the
previous one. Find the neighbour: in `manifest.tsv`, the note processed just
before the missing one. Delete that note in Notes, then re-run both:

```bash
python3 migrate.py --vault "..." --root Obsidian --only 0069.html,0070.html,0071.html
```

Also raise `--settle` before re-running, or it will happen again.

## Two `Obsidian` folders appear

Something created a second root instead of reusing the first — usually a
top-level name lookup rather than the pinned id (see `notes-applescript.md`).
Move the notes out of the stray folder in the Notes sidebar, delete it, and
re-run: `init_root.applescript` reuses the first match.

## `verify.py` shows TRUNCATED TITLES

Not an error. Notes shortens long titles in the note list; the body is complete.

## The run stopped partway

Just run the same command again. Completed notes are recorded in
`done_<root>.txt` in the work directory and are skipped.

## "You do not have appropriate access privileges" when double-clicking a .command

The executable bit is gone. `sed -i` and similar in-place editors recreate the
file and drop it. `chmod +x file.command`.

## Everything is slow / iCloud is churning

Check the work directory is not inside the vault. It defaults to
`~/.obsidian-to-apple-notes/work` for this reason: base64-inlined notes are
several times the size of the originals, and an iCloud-synced vault will try to
upload all of it.
