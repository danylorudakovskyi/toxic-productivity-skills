-- Create a new note in the folder Notes is currently showing and paste the
-- clipboard into it. Cmd-N puts the caret in the body of a fresh note, which is
-- exactly where the rich text needs to land.
--
-- The delays are the fragile part. Notes has to finish switching folders before
-- Cmd-N, and finish creating the note before Cmd-V. Too fast and a note ends up
-- in the previous folder, or two notes merge into one. Pass a multiplier to
-- stretch them on a slower machine.
on run argv
	set k to 1.0
	try
		set k to (item 1 of argv) as real
	end try
	tell application "Notes" to activate
	delay 1.2 * k
	tell application "System Events"
		keystroke "n" using command down
		delay 1.0 * k
		keystroke "v" using command down
	end tell
	delay 1.2 * k
	return "pasted"
end run
