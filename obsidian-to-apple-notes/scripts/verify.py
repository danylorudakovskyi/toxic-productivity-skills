#!/usr/bin/env python3
"""
verify.py - Stage 3. Check what actually landed in Notes against the vault.

This step is not optional in practice. The paste loop is driven by keystrokes,
and a single mistimed Cmd-N silently appends one note's content onto the end of
the previous note instead of creating a new one. The migration log still says
"created", because from the script's point of view nothing failed. The only way
to catch it is to count and diff afterwards.

Reports four things:
  MISSING       in the vault, not in Notes           -> re-run those notes
  DUPLICATED    present more than once               -> delete the extras
  WRONG FOLDER  landed somewhere other than expected -> place_note can fix it
  TRUNCATED     Notes shortened a long title         -> cosmetic, not an error

Usage:
    python3 verify.py --vault /path/to/Vault --root Obsidian
"""

import argparse
import os
import shutil
import subprocess
import sys

SKIP_DIRS = {'.obsidian', '.trash', '.smart-env', '.git', '.stfolder', '.stversions',
             '_AppleNotesMigration', 'node_modules'}

# Notes derives a note's title from its first line and truncates long ones, so an
# exact title match produces false alarms. Comparing a generous prefix is enough
# to pair them up without matching unrelated notes.
PREFIX = 30


def expected_notes(vault):
    exp = {}
    for root, dirs, files in os.walk(vault):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith('.')]
        for f in files:
            if not f.lower().endswith('.md'):
                continue
            rel = os.path.relpath(os.path.join(root, f), vault)
            title = os.path.splitext(os.path.basename(rel))[0]
            if title.lower().endswith('.excalidraw'):
                title = title[:-11] + ' (Excalidraw)'
            exp[title] = os.path.dirname(rel)
    return exp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--vault', required=True)
    ap.add_argument('--root', default='Obsidian')
    args = ap.parse_args()

    if not shutil.which('osascript'):
        sys.exit('osascript not found - run this on the Mac itself.')

    vault = os.path.abspath(os.path.expanduser(args.vault))
    here = os.path.dirname(os.path.abspath(__file__))

    p = subprocess.run(['osascript', os.path.join(here, 'dump_notes.applescript'), args.root],
                       capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit('could not read Notes: %s' % p.stderr.strip())

    got = {}
    for line in p.stdout.splitlines():
        if ' :: ' not in line:
            continue
        path, name = line.split(' :: ', 1)
        folder = path.replace('/' + args.root, '', 1).lstrip('/')
        got.setdefault(name, []).append(folder)

    exp = expected_notes(vault)
    got_by_prefix = {}
    for name, folders in got.items():
        got_by_prefix.setdefault(name[:PREFIX], []).extend(folders)

    total_in_notes = sum(len(v) for v in got.values())
    print('expected notes: %d' % len(exp))
    print('found in Notes: %d' % total_in_notes)
    print()

    missing = sorted(t for t in exp if t[:PREFIX] not in got_by_prefix)
    dupes = sorted(n for n, v in got.items() if len(v) > 1)
    wrong = sorted((t, exp[t], got_by_prefix[t[:PREFIX]][0])
                   for t in exp
                   if t[:PREFIX] in got_by_prefix and got_by_prefix[t[:PREFIX]][0] != exp[t])
    truncated = sorted(n for n in got if n.endswith('…') or n.endswith('...'))
    unexpected = sorted(n for n in got if n[:PREFIX] not in {t[:PREFIX] for t in exp})

    def section(label, items, fmt=str):
        print('%s: %d' % (label, len(items)))
        for it in items:
            print('   %s' % fmt(it))
        print()

    section('MISSING', missing, lambda t: '%s   <- %s' % (t, exp[t] or '(vault root)'))
    section('DUPLICATED', dupes, lambda n: '%s  in %s' % (n, ', '.join(got[n])))
    section('WRONG FOLDER', wrong, lambda w: '%s  expected %s, found %s' % w)
    section('UNEXPECTED (not from the vault)', unexpected)
    section('TRUNCATED TITLES (cosmetic)', truncated)

    if not missing and not dupes and not wrong and total_in_notes == len(exp):
        print('All notes present, in the right folders, no duplicates.')
        return 0
    print('Not clean yet. Re-run the missing notes with:')
    print('   python3 migrate.py --root %s --only <NNNN.html,...>' % args.root)
    print('and delete any duplicates in Notes before re-running them.')
    return 1


if __name__ == '__main__':
    sys.exit(main())
