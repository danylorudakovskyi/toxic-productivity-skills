-- Print every note under the migration root as "<folder path> :: <note name>".
-- verify.py diffs this against the vault.
on run argv
	set rootName to item 1 of argv
	set out to ""
	tell application "Notes"
		set acct to my getAccount()
		repeat with f in (every folder of acct)
			if (name of f) is rootName then set out to out & my dumpF(f, "")
		end repeat
	end tell
	return out
end run

on dumpF(f, path)
	set out to ""
	tell application "Notes"
		set p to path & "/" & (name of f)
		repeat with n in (every note of f)
			set out to out & p & " :: " & (name of n) & linefeed
		end repeat
		repeat with c in (every folder of f)
			set out to out & my dumpF(c, p)
		end repeat
	end tell
	return out
end dumpF

on getAccount()
	tell application "Notes"
		try
			return account "iCloud"
		on error
			return default account
		end try
	end tell
end getAccount
