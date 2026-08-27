-- Select a folder in the Notes window, creating any missing folders on the way.
-- Called as: show_folder.applescript <rootId> [<subfolder> ...]
-- `every folder of <folder>` does return real children, so walking down from the
-- pinned root is accurate even when several folders share a name.
on run argv
	set rootId to item 1 of argv
	if (count of argv) > 1 then
		set fnames to items 2 thru -1 of argv
	else
		set fnames to {}
	end if
	tell application "Notes"
		set acct to my getAccount()
		set cur to (first folder of acct whose id is rootId)
	end tell
	repeat with fn in fnames
		set cur to my ensureChild(cur, fn as text)
	end repeat
	tell application "Notes"
		activate
		show cur
	end tell
	return "shown"
end run

on ensureChild(parent, fname)
	tell application "Notes"
		set kids to (every folder of parent whose name is fname)
		if (count of kids) > 0 then return item 1 of kids
		return (make new folder at parent with properties {name:fname})
	end tell
end ensureChild

on getAccount()
	tell application "Notes"
		try
			return account "iCloud"
		on error
			return default account
		end try
	end tell
end getAccount
