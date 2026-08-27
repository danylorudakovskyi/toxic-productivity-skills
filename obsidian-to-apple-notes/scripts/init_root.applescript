-- Find (or create) the top-level folder in Notes and return its id.
-- The id matters: `container of folder` reports the account for every folder,
-- nested or not, so name lookups at the top level are not reliable on their own.
-- Pinning the root by id keeps every later step anchored to the same folder.
on run argv
	set rootName to item 1 of argv
	tell application "Notes"
		set acct to my getAccount()
		set cands to (every folder of acct whose name is rootName)
		if (count of cands) > 0 then
			return id of (item 1 of cands)
		else
			return id of (make new folder at acct with properties {name:rootName})
		end if
	end tell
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
