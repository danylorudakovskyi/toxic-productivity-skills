-- Delete a top-level folder from Notes, e.g. the throwaway pilot folder.
-- Deleted folders move to Recently Deleted; AppleScript still enumerates them
-- for a while afterwards, so trust the Notes sidebar over a folder listing when
-- checking whether this worked.
on run argv
	set rootName to item 1 of argv
	set removed to 0
	tell application "Notes"
		set acct to my getAccount()
		repeat 6 times
			set fs to (every folder of acct whose name is rootName)
			if (count of fs) is 0 then exit repeat
			repeat with f in fs
				try
					delete f
					set removed to removed + 1
				end try
			end repeat
			delay 1
		end repeat
	end tell
	return "deleted " & removed
end run

on getAccount()
	tell application "Notes"
		try
			return account "iCloud"
		on error
			return default account
		end try
	end tell
end getAccount
