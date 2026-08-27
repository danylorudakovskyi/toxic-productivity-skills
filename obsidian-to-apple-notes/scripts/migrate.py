#!/usr/bin/env python3
"""
migrate.py - Stage 2. Pastes the converted notes into Apple Notes.

Why pasting? Because on current macOS it is the only path that puts real,
inline images into a note. See references/why-this-approach.md for the
alternatives that were tried and what each one actually produces.

Per note the loop is:
  1. read notes/NNNN.html, swap @@EMB|...@@ placeholders for base64 data URIs
  2. to_clipboard.js turns that HTML into RTFD on the clipboard
  3. show_folder.applescript selects the destination folder in Notes
  4. paste_note.applescript sends Cmd-N then Cmd-V
  5. place_note.applescript moves the note into the destination if it drifted

Progress is recorded in done.txt, so re-running resumes rather than duplicating.

Usage:
    python3 migrate.py --root Obsidian                 # everything
    python3 migrate.py --root "Obsidian TEST" --only 0001.html,0044.html
    python3 migrate.py --root Obsidian --limit 3       # first 3 notes only
"""

import argparse
import base64
import os
import re
import shutil
import subprocess
import sys
import time

EMB = re.compile(r'@@EMB\|([VD])\|([^|]*)\|([^|@]*)@@')


def require_macos():
    if not shutil.which('osascript'):
        sys.exit('osascript not found - this stage has to run on the Mac itself, '
                 'not in a Linux container or over SSH without a session.')


def osa(script, *args, lang=None):
    cmd = ['osascript']
    if lang:
        cmd += ['-l', lang]
    cmd += [script] + [str(a) for a in args]
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.returncode, (p.stdout or '').strip(), (p.stderr or '').strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--vault', help='vault path (default: read from work/vault_path)')
    ap.add_argument('--work', default=os.path.expanduser('~/.obsidian-to-apple-notes/work'))
    ap.add_argument('--root', default='Obsidian', help='top-level folder name in Notes')
    ap.add_argument('--only', default='', help='comma-separated html filenames')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--settle', type=float, default=1.0,
                    help='multiplier on the UI delays; raise it on a slow or busy Mac')
    args = ap.parse_args()
    require_macos()

    work = os.path.abspath(os.path.expanduser(args.work))
    here = os.path.dirname(os.path.abspath(__file__))
    manifest_path = os.path.join(work, 'manifest.tsv')
    if not os.path.exists(manifest_path):
        sys.exit('no manifest at %s - run convert_vault.py first' % manifest_path)

    vault_file = os.path.join(work, 'vault_path')
    vault = args.vault or (open(vault_file).read().strip() if os.path.exists(vault_file) else None)
    if not vault:
        sys.exit('pass --vault (it is needed to read the original attachments)')
    with open(vault_file, 'w') as fh:
        fh.write(vault)

    tmp = '/tmp/obs2notes'
    os.makedirs(tmp, exist_ok=True)
    clip_html = os.path.join(tmp, 'clip.html')

    rows = [l.rstrip('\n') for l in open(manifest_path, encoding='utf-8') if l.strip()]
    only = {x.strip() for x in args.only.split(',') if x.strip()}

    done_path = os.path.join(work, 'done_%s.txt' % re.sub(r'\W+', '_', args.root))
    done = set()
    if os.path.exists(done_path):
        done = {l.strip() for l in open(done_path) if l.strip()}
    done_fh = open(done_path, 'a')

    log_path = os.path.join(work, 'migration.log')
    log_fh = open(log_path, 'a', encoding='utf-8')

    def say(msg):
        print(msg, flush=True)
        log_fh.write(msg + '\n')
        log_fh.flush()

    # A note is only auto-relocated when its title is unique across the vault.
    # place_note moves by title; with duplicates it could shuffle the wrong one.
    titles = [r.split('\t')[1] for r in rows]
    unique_title = {t for t in titles if titles.count(t) == 1}

    def inline_attachments(html_bytes):
        def repl(m):
            kind, rel, mime = m.group(1), m.group(2), m.group(3)
            path = os.path.join(vault, rel) if kind == 'V' else os.path.join(work, 'derived', rel)
            try:
                with open(path, 'rb') as fh:
                    return 'data:%s;base64,%s' % (mime, base64.b64encode(fh.read()).decode())
            except OSError:
                say('  ! missing attachment: %s' % rel)
                return ''
        return EMB.sub(repl, html_bytes)

    rc, root_id, err = osa(os.path.join(here, 'init_root.applescript'), args.root)
    if not root_id.startswith('x-coredata://'):
        sys.exit('could not create or find the "%s" folder in Notes: %s %s' % (args.root, root_id, err))
    say('=== migrating %d notes into "%s" ===' % (len(rows), args.root))
    say('=== do not use the keyboard or mouse until this finishes ===')

    # Folders are created up front. If a folder has to be created in the middle
    # of the paste loop, the Notes window is still catching up when Cmd-N fires
    # and the new note lands in whatever folder was showing before.
    chains = set()
    for r in rows:
        parts = r.split('\t')
        if len(parts) > 2:
            chains.add(tuple(parts[2:]))
    folders_tsv = os.path.join(work, 'folders.tsv')
    if os.path.exists(folders_tsv):
        for l in open(folders_tsv, encoding='utf-8'):
            if l.strip():
                chains.add(tuple(l.rstrip('\n').split('\t')))
    say('creating %d folders...' % len(chains))
    for chain in sorted(chains):
        osa(os.path.join(here, 'show_folder.applescript'), root_id, *chain)
    say('folders ready')

    ok = bad = 0
    for idx, line in enumerate(rows, 1):
        parts = line.split('\t')
        name, title, folders = parts[0], parts[1], parts[2:]
        if only and name not in only:
            continue
        if not only and args.limit and idx > args.limit:
            break
        if name in done:
            say('[%d] skip (already done) %s' % (idx, title))
            continue

        with open(os.path.join(work, 'notes', name), encoding='utf-8') as fh:
            html = fh.read()
        html = inline_attachments(html)
        with open(clip_html, 'w', encoding='utf-8') as fh:
            fh.write(html)

        rc, out, err = osa(os.path.join(here, 'to_clipboard.js'), clip_html, lang='JavaScript')
        if not out.startswith('OK'):
            say('[%d] FAILED clipboard: %s (%s %s)' % (idx, title, out, err)); bad += 1; continue

        rc, _, err = osa(os.path.join(here, 'show_folder.applescript'), root_id, *folders)
        if rc != 0:
            say('[%d] FAILED folder: %s (%s)' % (idx, title, err)); bad += 1; continue

        rc, _, err = osa(os.path.join(here, 'paste_note.applescript'), args.settle)
        if rc != 0:
            say('[%d] FAILED paste: %s (%s)' % (idx, title, err)); bad += 1; continue

        placed = ''
        if title in unique_title:
            _, placed, _ = osa(os.path.join(here, 'place_note.applescript'),
                               title, root_id, *folders)

        say('[%d/%d] %s  (%s) %s' % (idx, len(rows), title,
                                     ' / '.join(folders) or 'root', placed))
        ok += 1
        done_fh.write(name + '\n')
        done_fh.flush()
        time.sleep(0.2 * args.settle)

    say('=== done: %d created, %d failed ===' % (ok, bad))
    say('now run:  python3 %s --vault %s --root %s'
        % (os.path.join(here, 'verify.py'), vault, args.root))


if __name__ == '__main__':
    main()
