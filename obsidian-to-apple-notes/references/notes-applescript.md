# Apple Notes scripting: the parts that surprise you

Observed on macOS 27 / Notes 4.x. These are the behaviours the scripts are
shaped around.

## `container` does not tell you the hierarchy

For a folder, `container` returns the **account**, whatever the nesting depth. A
folder five levels down reports the same container as a top-level one. So this
does not work:

```applescript
-- looks reasonable, is useless: every folder passes the test
if (id of container of f) is (id of acct) then -- "top level"
```

`every folder of <account>` is likewise flat: it returns every folder in the
account, nested ones included. Two folders named `Software Engineering` under
different parents are indistinguishable in that list.

What *does* work: `every folder of <folder>` returns that folder's real children.
So hierarchy is walkable downward, just not upward. The pattern used here is to
resolve the migration root once, keep its `id`, and always walk down from it:

```applescript
set root to (first folder of acct whose id is rootId)
set child to (first folder of root whose name is "04 Literature Notes")
```

`init_root.applescript` exists purely to pin that id. Without it, name lookups at
the top level occasionally create a second `Obsidian` folder instead of reusing
the first, and notes end up split across both.

## Deleted folders keep showing up

`delete` moves a folder to Recently Deleted, but `every folder of acct` keeps
returning it afterwards, sometimes for a long while. A folder listing that still
shows `Obsidian TEST` after you deleted it is not necessarily a failed delete —
check the Notes sidebar, which is authoritative.

## Titles come from the first line

Notes has no title field. The first line of the body becomes the title, styled
as Title. That is why every generated document starts with `<h1>`. Long titles
get truncated with an ellipsis in the note list, which means matching notes by
exact name fails for them — `place_note.applescript` and `verify.py` both
compare a prefix instead.

## What you cannot set

- `creation date` and `modification date` are read-only
- there is no `make new attachment`; attachments only arrive via the pasteboard
- there is no "paste" command — the paste has to be a real keystroke

## Accounts

`account "iCloud"` is the usual target, but it does not exist on a Mac that is
not signed in. Every script here falls back to `default account`. Subfolders
require an account that supports them (iCloud does; some legacy accounts do not).

## Sending keystrokes

`System Events` keystrokes require the *calling* application — Terminal, or
whatever runs `osascript` — to hold Accessibility permission. There is no way to
grant this from a script; it is a manual toggle in System Settings → Privacy &
Security → Accessibility. First attempt without it raises
"osascript is not allowed to send keystrokes".
