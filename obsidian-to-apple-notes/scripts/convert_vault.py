#!/usr/bin/env python3
"""
convert_vault.py - Stage 1 of the Obsidian -> Apple Notes migration.

Reads an Obsidian vault and produces, in a work directory:

    notes/0001.html ...   one self-contained HTML document per note
    manifest.tsv          <file>\t<title>\t<folder>\t<subfolder>...
    folders.tsv           every folder chain that should exist in Notes
    derived/              images generated from HEIC/WebP/PDF sources
    warnings.txt          anything that could not be resolved

Attachments are NOT inlined here. Each embed becomes a placeholder:

    <img src="@@EMB|V|99 Extra/Assets/pic.png|image/png@@">
                    ^ V = relative to the vault, D = relative to work/derived

migrate.py swaps those for base64 data URIs at paste time. Keeping the work
directory small matters: if it ever lands inside an iCloud-synced vault, you do
not want 130 MB of base64 churning through sync.

Usage:
    python3 convert_vault.py --vault /path/to/Vault [--work ~/.obsidian-to-apple-notes/work]
"""

import argparse
import html as H
import os
import re
import shutil
import subprocess
import sys

SKIP_DIRS = {'.obsidian', '.trash', '.smart-env', '.git', '.stfolder', '.stversions',
             '.DS_Store', '_AppleNotesMigration', 'node_modules'}
IMG_MIME = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif'}
CONVERTIBLE = {'.webp', '.heic', '.heif', '.tiff', '.tif', '.bmp', '.avif'}
MAX_PDF_PAGES = 40

warnings = []


# --------------------------------------------------------------------------
# Markdown -> HTML
#
# python-markdown is used when importable because it is far better tested than
# anything shipped here. When it is missing (a plain Mac with no pip installs)
# the built-in converter below covers the subset Obsidian notes actually use.
# --------------------------------------------------------------------------

try:
    import markdown as _markdown_pkg
except ImportError:
    _markdown_pkg = None


def _inline(text):
    """Inline markdown -> HTML. Input must already be HTML-escaped."""
    text = re.sub(r'!\[([^\]]*)\]\(([^)\s]+)[^)]*\)', r'<img src="\2" alt="\1">', text)
    text = re.sub(r'\[([^\]]+)\]\(([^)\s]+)[^)]*\)', r'<a href="\2">\1</a>', text)
    text = re.sub(r'(?<![\w"=/])(https?://[^\s<>"\']+)', r'<a href="\1">\1</a>', text)
    text = re.sub(r'\*\*\*(.+?)\*\*\*', r'<b><i>\1</i></b>', text)
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
    text = re.sub(r'__(.+?)__', r'<b>\1</b>', text)
    text = re.sub(r'(?<!\w)\*([^*\n]+?)\*(?!\w)', r'<i>\1</i>', text)
    text = re.sub(r'(?<!\w)_([^_\n]+?)_(?!\w)', r'<i>\1</i>', text)
    text = re.sub(r'~~(.+?)~~', r'<s>\1</s>', text)
    return text


def _builtin_md_to_html(md):
    """A small block-level markdown converter: headings, lists, tables,
    blockquotes, rules, paragraphs. Single newlines become <br>, matching
    Obsidian's default reading view."""
    lines = md.split('\n')
    out, i, n = [], 0, len(lines)

    def flush_para(buf):
        if buf:
            out.append('<p>' + '<br>\n'.join(_inline(H.escape(x)) for x in buf) + '</p>')
            buf.clear()

    para = []
    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            flush_para(para); i += 1; continue

        m = re.match(r'^(#{1,6})\s+(.*)$', stripped)
        if m:
            flush_para(para)
            lvl = len(m.group(1))
            out.append('<h%d>%s</h%d>' % (lvl, _inline(H.escape(m.group(2).strip())), lvl))
            i += 1; continue

        if re.match(r'^(\*{3,}|-{3,}|_{3,})$', stripped):
            flush_para(para); out.append('<hr>'); i += 1; continue

        if stripped.startswith('>'):
            flush_para(para)
            quote = []
            while i < n and lines[i].strip().startswith('>'):
                quote.append(re.sub(r'^\s*>\s?', '', lines[i]))
                i += 1
            out.append('<blockquote>' + _builtin_md_to_html('\n'.join(quote)) + '</blockquote>')
            continue

        if stripped.startswith('|') and i + 1 < n and re.match(r'^\s*\|[\s:|-]+\|\s*$', lines[i + 1]):
            flush_para(para)
            rows = []
            while i < n and lines[i].strip().startswith('|'):
                rows.append(lines[i].strip()); i += 1

            def cells(r):
                return [c.strip() for c in r.strip('|').split('|')]

            head = cells(rows[0])
            body = [cells(r) for r in rows[2:]]
            t = ['<table border="1" cellpadding="4" cellspacing="0"><thead><tr>']
            t += ['<th>%s</th>' % _inline(H.escape(c)) for c in head]
            t.append('</tr></thead><tbody>')
            for r in body:
                t.append('<tr>' + ''.join('<td>%s</td>' % _inline(H.escape(c)) for c in r) + '</tr>')
            t.append('</tbody></table>')
            out.append(''.join(t))
            continue

        if re.match(r'^\s*([-*+]|\d+[.)])\s+', line):
            flush_para(para)
            block, base_indent = [], len(line) - len(line.lstrip())
            while i < n and (re.match(r'^\s*([-*+]|\d+[.)])\s+', lines[i])
                             or (lines[i].strip() and len(lines[i]) - len(lines[i].lstrip()) > base_indent)):
                block.append(lines[i]); i += 1
            out.append(_render_list(block, base_indent))
            continue

        para.append(line); i += 1

    flush_para(para)
    return '\n'.join(out)


def _render_list(block, indent):
    """Render one (possibly nested) list block."""
    ordered = bool(re.match(r'^\s*\d+[.)]\s+', block[0]))
    tag = 'ol' if ordered else 'ul'
    items, cur, cur_children = [], None, []
    for line in block:
        m = re.match(r'^(\s*)([-*+]|\d+[.)])\s+(.*)$', line)
        this_indent = len(line) - len(line.lstrip())
        if m and this_indent <= indent:
            if cur is not None:
                items.append((cur, cur_children)); cur_children = []
            cur = m.group(3)
        else:
            cur_children.append(line)
    if cur is not None:
        items.append((cur, cur_children))

    parts = ['<%s>' % tag]
    for text, children in items:
        inner = _inline(H.escape(text))
        if children:
            child_indent = min((len(c) - len(c.lstrip())) for c in children if c.strip())
            if re.match(r'^\s*([-*+]|\d+[.)])\s+', children[0]):
                inner += _render_list(children, child_indent)
            else:
                extra = '<br>'.join(_inline(H.escape(c.strip())) for c in children if c.strip())
                if extra:
                    inner += '<br>' + extra
        parts.append('<li>%s</li>' % inner)
    parts.append('</%s>' % tag)
    return ''.join(parts)


def md_to_html(md):
    if _markdown_pkg is not None:
        return _markdown_pkg.markdown(md, extensions=['extra', 'sane_lists', 'nl2br'])
    return _builtin_md_to_html(md)


# --------------------------------------------------------------------------
# Attachment conversion
# --------------------------------------------------------------------------

def _run(cmd, timeout=180):
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=timeout)
        return True
    except Exception:
        return False


def convert_image(src, dest):
    """HEIC/WebP/TIFF -> PNG. sips ships with macOS; the others are fallbacks."""
    if _run(['sips', '-s', 'format', 'png', src, '--out', dest]):
        return os.path.exists(dest)
    if _run(['magick', src + '[0]', dest]) or _run(['convert', src + '[0]', dest]):
        return os.path.exists(dest)
    try:
        from PIL import Image
        Image.open(src).convert('RGB').save(dest)
        return True
    except Exception:
        return False


def convert_pdf(src, dest_prefix, script_dir):
    """PDF -> one PNG per page. Notes cannot take a PDF through the clipboard
    path, so pages are embedded as images instead."""
    if _run(['pdftoppm', '-r', '120', '-png', '-f', '1', '-l', str(MAX_PDF_PAGES), src, dest_prefix]):
        pages = sorted(p for p in os.listdir(os.path.dirname(dest_prefix))
                       if p.startswith(os.path.basename(dest_prefix) + '-') and p.endswith('.png'))
        if pages:
            return pages
    js = os.path.join(script_dir, 'pdf_to_png.js')
    if os.path.exists(js) and _run(['osascript', '-l', 'JavaScript', js, src,
                                    dest_prefix, str(MAX_PDF_PAGES)]):
        pages = sorted(p for p in os.listdir(os.path.dirname(dest_prefix))
                       if p.startswith(os.path.basename(dest_prefix) + '-') and p.endswith('.png'))
        if pages:
            return pages
    one = dest_prefix + '-01.png'
    if _run(['sips', '-s', 'format', 'png', src, '--out', one]) and os.path.exists(one):
        return [os.path.basename(one)]
    return []


# --------------------------------------------------------------------------
# Main conversion
# --------------------------------------------------------------------------

TOKEN = 'zZq%05dqZz'


def build(vault, work, script_dir):
    notes_dir = os.path.join(work, 'notes')
    derived = os.path.join(work, 'derived')
    for d in (notes_dir, derived):
        os.makedirs(d, exist_ok=True)

    md_files, assets = [], {}
    for root, dirs, files in os.walk(vault):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith('.'))
        for f in sorted(files):
            if f == '.DS_Store' or f.startswith('._'):
                continue
            rel = os.path.relpath(os.path.join(root, f), vault)
            if f.lower().endswith('.md'):
                md_files.append(rel)
            else:
                assets.setdefault(f.lower(), rel)
                assets.setdefault(os.path.splitext(f)[0].lower(), rel)
                assets.setdefault(rel.lower(), rel)

    note_names = {os.path.splitext(os.path.basename(r))[0].lower() for r in md_files}
    derive_cache = {}

    def embed_parts(rel):
        """-> list of (kind, path, mime) ready to embed, or [] if not embeddable."""
        if rel in derive_cache:
            return derive_cache[rel]
        ext = os.path.splitext(rel)[1].lower()
        src = os.path.join(vault, rel)
        safe = re.sub(r'[^A-Za-z0-9._-]', '_', rel)
        res = []
        if ext in IMG_MIME:
            res = [('V', rel, IMG_MIME[ext])]
        elif ext in CONVERTIBLE:
            out = os.path.join(derived, safe + '.png')
            if convert_image(src, out):
                res = [('D', os.path.basename(out), 'image/png')]
            else:
                warnings.append('could not convert %s' % rel)
        elif ext == '.pdf':
            pages = convert_pdf(src, os.path.join(derived, safe), script_dir)
            if pages:
                res = [('D', p, 'image/png') for p in pages]
            else:
                warnings.append('could not render PDF %s' % rel)
        derive_cache[rel] = res
        return res

    def embed_html(rel):
        parts = embed_parts(rel)
        name = os.path.basename(rel)
        if not parts:
            return '<div><i>&#128206; %s (attachment left in the vault)</i></div>' % H.escape(name)
        chunks = []
        if os.path.splitext(rel)[1].lower() == '.pdf':
            chunks.append('<div><i>&#128206; %s</i></div>' % H.escape(name))
        for kind, path, mime in parts:
            chunks.append('<div><img src="@@EMB|%s|%s|%s@@" style="max-width:100%%;"></div>'
                          % (kind, path, mime))
        return ''.join(chunks)

    def convert_one(md_text, title):
        store, counter = {}, [0]

        def put(fragment, block=False):
            counter[0] += 1
            key = TOKEN % counter[0]
            store[key] = (fragment, block)
            return key

        # Frontmatter becomes a small italic block rather than being dropped:
        # people put source URLs and tags there and expect to still see them.
        fm_html = ''
        if md_text.startswith('---'):
            m = re.match(r'^---\r?\n(.*?)\r?\n---\r?\n?', md_text, re.S)
            if m:
                rows = [l for l in m.group(1).splitlines() if l.strip()]
                if rows:
                    fm_html = ('<div><i>' + '<br>'.join(H.escape(r) for r in rows)
                               + '</i></div><div><br></div>')
                md_text = md_text[m.end():]

        # Many notes open with a level-1 heading repeating the filename. The
        # filename already becomes the note's title, so keeping both would show
        # the same line twice.
        md_text = re.sub(r'^\s*#\s+' + re.escape(title) + r'\s*\r?\n',
                         '', md_text, count=1)

        md_text = re.sub(
            r'```([\w+-]*)\r?\n(.*?)```',
            lambda m: '\n\n' + put('<div><pre style="font-family:Menlo,Courier,monospace;'
                                   'font-size:12px;">%s</pre></div>' % H.escape(m.group(2)),
                                   True) + '\n\n',
            md_text, flags=re.S)

        md_text = re.sub(
            r'`([^`\n]+)`',
            lambda m: put('<code style="font-family:Menlo,Courier,monospace;">%s</code>'
                          % H.escape(m.group(1))),
            md_text)

        def resolve_wikiembed(target):
            key = target.lower()
            rel = assets.get(key) or assets.get(key.replace('%20', ' '))
            if rel:
                return rel, None
            if key in note_names or key.replace('.md', '') in note_names:
                return None, ('<div><i>&#8618; embedded note: [[%s]]</i></div>'
                              % H.escape(target))
            warnings.append('missing embed target: %s' % target)
            return None, ('<div><i>&#128206; missing attachment: %s</i></div>'
                          % H.escape(target))

        def resolve_mdimage(src):
            from urllib.parse import unquote
            key = unquote(src).lstrip('./').lower()
            return assets.get(key) or assets.get(os.path.basename(key))

        # An embed alone on its line becomes a block. One sitting inside a
        # sentence stays inline, otherwise the sentence gets split in half.
        def embed_block(m):
            target = m.group(1).split('|')[0].split('#')[0].strip()
            rel, fallback = resolve_wikiembed(target)
            frag = embed_html(rel) if rel else fallback
            return '\n\n' + put(frag, True) + '\n\n'

        def embed_inline(m):
            target = m.group(1).split('|')[0].split('#')[0].strip()
            rel, fallback = resolve_wikiembed(target)
            if rel:
                parts = embed_parts(rel)
                if parts:
                    kind, path, mime = parts[0]
                    return put('<img src="@@EMB|%s|%s|%s@@" style="max-width:100%%;">'
                               % (kind, path, mime))
            return put(fallback or '')

        md_text = re.sub(r'(?m)^[ \t]*!\[\[([^\]]+)\]\][ \t]*$', embed_block, md_text)
        md_text = re.sub(r'!\[\[([^\]]+)\]\]', embed_inline, md_text)

        def mdimg_block(m):
            src = m.group(2).strip().split(' ')[0]
            if src.startswith(('http://', 'https://', 'data:')):
                return m.group(0)
            rel = resolve_mdimage(src)
            if rel:
                return '\n\n' + put(embed_html(rel), True) + '\n\n'
            return m.group(0)

        def mdimg_inline(m):
            src = m.group(2).strip().split(' ')[0]
            if src.startswith(('http://', 'https://', 'data:')):
                return m.group(0)
            rel = resolve_mdimage(src)
            if rel:
                parts = embed_parts(rel)
                if parts:
                    kind, path, mime = parts[0]
                    return put('<img src="@@EMB|%s|%s|%s@@" style="max-width:100%%;">'
                               % (kind, path, mime))
            return m.group(0)

        md_text = re.sub(r'(?m)^[ \t]*!\[([^\]]*)\]\(([^)]+)\)[ \t]*$', mdimg_block, md_text)
        md_text = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', mdimg_inline, md_text)

        # [[wikilinks]] and #tags survive as plain text. Notes has no concept of
        # either, and silently deleting them loses information the author put there.
        md_text = re.sub(r'\[\[([^\]]+)\]\]',
                         lambda m: put('[[%s]]' % H.escape(m.group(1))), md_text)
        md_text = re.sub(r'(?m)^(#[^\s#][^\s]*)',
                         lambda m: put(H.escape(m.group(1))), md_text)

        md_text = re.sub(r'(?m)^>\s*\[!([A-Za-z]+)\][+-]?\s*(.*)$',
                         lambda m: '> **%s**' % (m.group(1).strip().upper()
                                                 + (' — ' + m.group(2).strip()
                                                    if m.group(2).strip() else '')),
                         md_text)

        md_text = re.sub(r'(?m)^(\s*)[-*]\s+\[([ xX])\]\s+',
                         lambda m: '%s- %s ' % (m.group(1),
                                                '☑' if m.group(2).lower() == 'x' else '☐'),
                         md_text)

        md_text = re.sub(r'==([^=\n]+)==', lambda m: '**%s**' % m.group(1), md_text)
        md_text = re.sub(r'~~([^~\n]+)~~',
                         lambda m: put('<s>%s</s>' % H.escape(m.group(1))), md_text)

        body = md_to_html(md_text)

        for key, (fragment, block) in store.items():
            if block:
                body = re.sub(r'<p>\s*%s\s*</p>' % key, lambda _m, f=fragment: f, body)
            body = body.replace(key, fragment)

        # The charset declaration is load-bearing. Without it the HTML importer
        # on the macOS side guesses Latin-1 and every apostrophe and Cyrillic
        # character turns to mojibake.
        return ('<html><head><meta charset="utf-8"></head><body>'
                + '<h1>%s</h1>' % H.escape(title) + fm_html + body + '</body></html>')

    manifest = []
    for i, rel in enumerate(sorted(md_files), 1):
        with open(os.path.join(vault, rel), encoding='utf-8', errors='replace') as fh:
            raw = fh.read()
        title = os.path.splitext(os.path.basename(rel))[0]
        if title.lower().endswith('.excalidraw'):
            title = title[:-11] + ' (Excalidraw)'
        folders = os.path.dirname(rel).split(os.sep) if os.path.dirname(rel) else []
        name = '%04d.html' % i
        with open(os.path.join(notes_dir, name), 'w', encoding='utf-8') as fh:
            fh.write(convert_one(raw, title))
        manifest.append([name, title] + folders)

    with open(os.path.join(work, 'manifest.tsv'), 'w', encoding='utf-8') as fh:
        for row in manifest:
            fh.write('\t'.join(row) + '\n')

    # Every folder that should exist in Notes, including ones that hold no notes
    # directly, so the structure matches the vault rather than only its populated parts.
    chains = set()
    for root, dirs, files in os.walk(vault):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith('.')]
        rel = os.path.relpath(root, vault)
        if rel == '.':
            continue
        has_md = any(f.lower().endswith('.md')
                     for _r, _d, fs in os.walk(root) for f in fs)
        if has_md or not os.listdir(root):
            parts = rel.split(os.sep)
            for k in range(1, len(parts) + 1):
                chains.add(tuple(parts[:k]))
    with open(os.path.join(work, 'folders.tsv'), 'w', encoding='utf-8') as fh:
        for c in sorted(chains):
            fh.write('\t'.join(c) + '\n')

    with open(os.path.join(work, 'warnings.txt'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(sorted(set(warnings))))

    titles = [r[1] for r in manifest]
    dupes = sorted({t for t in titles if titles.count(t) > 1})

    print('notes:            %d' % len(manifest))
    print('folders:          %d' % len(chains))
    print('derived files:    %d' % len(os.listdir(derived)))
    print('warnings:         %d  (see %s)' % (len(set(warnings)), os.path.join(work, 'warnings.txt')))
    print('duplicate titles: %d%s' % (len(dupes), (' -> ' + ', '.join(dupes[:5])) if dupes else ''))
    print('markdown engine:  %s' % ('python-markdown' if _markdown_pkg else 'built-in'))
    return len(manifest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--vault', required=True)
    ap.add_argument('--work', default=os.path.expanduser('~/.obsidian-to-apple-notes/work'))
    ap.add_argument('--clean', action='store_true', help='wipe the work directory first')
    args = ap.parse_args()

    vault = os.path.abspath(os.path.expanduser(args.vault))
    work = os.path.abspath(os.path.expanduser(args.work))
    if not os.path.isdir(vault):
        sys.exit('vault not found: %s' % vault)
    if args.clean and os.path.isdir(work):
        shutil.rmtree(work)
    os.makedirs(work, exist_ok=True)

    print('vault: %s' % vault)
    print('work:  %s\n' % work)
    build(vault, work, os.path.dirname(os.path.abspath(__file__)))


if __name__ == '__main__':
    main()
