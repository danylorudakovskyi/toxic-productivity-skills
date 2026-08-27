# Running this from a restricted agent environment

Notes for an agent driving someone else's Mac remotely (Claude Cowork with a
linked computer, computer-use sandboxes, similar setups). If you are a person at
a keyboard, ignore this file.

## Terminal is usually click-only

Terminal and IDEs are commonly granted at a "click" tier: screenshots and left
clicks, no typing. You cannot type a command. Two consequences:

**Run commands through `.command` files.** A `.command` file is an executable
shell script that Finder runs on a double-click. Write it into a folder you can
write to, then double-click it in Finder (which is usually granted at full tier).

```bash
scripts/make_launcher.sh "/path/in/a/shared/folder/RUN.command" \
  "python3 '/path/to/migrate.py' --vault '/path/to/Vault' --root Obsidian"
```

**Have every script write a log file.** You may not be able to read the Terminal
window reliably — windows stack up, dialogs cover them. `migrate.py` already
appends to `migration.log` in the work directory. Read logs through your file
bridge instead of reading the screen.

## Watch out for these

- **`sed -i` drops the executable bit.** In-place editors recreate the file.
  Always `chmod +x` after editing a `.command`, or the double-click fails with
  "you do not have appropriate access privileges".
- **Finder rows move.** Creating files changes the sort order, and Finder tabs
  switch under you. Take a fresh screenshot immediately before every
  double-click and read the row you are about to hit. Clicking a stale
  coordinate is the single most common way to run the wrong script.
- **Type-select to find a file** rather than scrolling: click any row, then type
  the first characters of the filename.
- **Cmd-Q and other system shortcuts may be blocked.** To restart Notes, script
  it: `osascript -e 'tell application "Notes" to quit'`, then `open -a Notes`.
- **Permission grants expire mid-session.** If `computer_*` calls start failing
  with "no applications are granted", re-request access and continue.

## Where to put the work directory

If the person has connected a folder from their Mac, that folder is the only
place both sides can see. Put `.command` launchers there, but keep the actual
work directory outside any iCloud-synced folder — the default
`~/.obsidian-to-apple-notes/work` is right. Delete the launchers when you are
done; leaving scripts in someone's vault means Obsidian will show them.

## The one thing you must not automate away

Do not skip the pilot run and do not skip `verify.py`. You are driving a real UI
by keystroke; the failure mode is silent and the log lies. Verification is the
only honest signal you have.
