-- Safety net: make sure the note that was just pasted is in the folder it
-- belongs to. If the UI lagged and Cmd-N fired against the previous folder,
-- this moves the note where it should be.
--
-- The search is deliberately confined to the migration root. Matching on title
-- across the whole account could pick up one of the user's own notes and move it.
-- Matching is by prefix because Notes truncates long titles when it derives them
-- from the first line.
on run argv
	set theTitle to item 1 of argv
	set rootId to item 2 of argv
	if (count of argv) > 2 then
		set fnames to items 3 thru -1 of argv
	else
		set fnames to {}
	end if

	tell application "Notes"
		set acct to my getAccount()
		set rootF to (first folder of acct whose id is rootId)
	end tell

	set cur to rootF
	repeat with fn in fnames
		set cur to my ensureChild(cur, fn as text)
	end repeat

	set n to 25
	if (length of theTitle) < n then set n to (length of theTitle)
	set pfx to text 1 thru n of theTitle

	set moved to 0
	tell application "Notes"
		set tid to id of cur
		repeat with aNote in my collectNotes(rootF)
			try
				if (name of aNote) starts with pfx then
					if (id of container of aNote) is not tid then
						move aNote to cur
						set moved to moved + 1
					end if
				end if
			end try
		end repeat
	end tell
	return "placed moved=" & moved
end run

on collectNotes(f)
	set acc to {}
	tell application "Notes"
		set acc to acc & (every note of f)
		repeat with c in (every folder of f)
			set acc to acc & my collectNotes(c)
		end repeat
	end tell
	return acc
end collectNotes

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
