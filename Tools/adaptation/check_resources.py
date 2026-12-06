#!/usr/bin/env python3
"""Report R.<type>.<name> references that have no resource behind them.

Builds an index from res/ (values*/*.xml for the value types, drawable*/layout*/etc. for
file-backed types, plus ids declared inline in layouts) and compares it with the
references in java/kotlin sources. A miss here is a guaranteed compile error.

usage: python3 Tools/adaptation/check_resources.py [--res TMessagesProj/src/main/res] [--roots ...]
"""
import argparse, collections, glob, os, re, sys

VALUE_TYPES = {'string', 'plurals', 'color', 'dimen', 'style', 'array', 'integer', 'bool',
               'attr', 'fraction', 'id', 'styleable'}
FILE_TYPES = {'drawable', 'layout', 'anim', 'animator', 'raw', 'xml', 'menu', 'mipmap',
              'font', 'navigation', 'transition', 'interpolator', 'values'}

REF = re.compile(r'(?<![\w.])R\.(\w+)\.(\w+)')
DECL = re.compile(r'<\s*(string|plurals|color|dimen|style|array|integer|bool|attr|fraction|item|string-array|integer-array)\b[^>]*\bname\s*=\s*"([\w.]+)"')
INLINE_ID = re.compile(r'@\+id/(\w+)')


def sources(roots):
    out = []
    for root in roots.split(','):
        root = root.strip()
        if root and os.path.isdir(root):
            for ext in ('*.java', '*.kt'):
                out += glob.glob(os.path.join(root, '**', ext), recursive=True)
    return out


def index_res(res_dir):
    idx = collections.defaultdict(set)

    ITEM_TAG = re.compile(r'<item\b([^>]*)>')
    ATTR = re.compile(r'(\w[\w-]*)\s*=\s*"([^"]*)"')
    for path in glob.glob(os.path.join(res_dir, 'values*', '*.xml')):
        text = open(path, encoding='utf-8', errors='replace').read()
        # <item name="x" type="id"/> -> R.id.x   (attribute order varies)
        for m in ITEM_TAG.finditer(text):
            attrs = dict(ATTR.findall(m.group(1)))
            name, typ = attrs.get('name'), attrs.get('type')
            if name and typ:
                idx[typ].add(name)
        for m in DECL.finditer(text):
            kind, name = m.group(1), m.group(2)
            if kind in ('item', 'string-array', 'integer-array'):
                continue
            # Java field names use '_' where the resource name uses '.'
            idx[kind].add(name.replace('.', '_'))
        for m in INLINE_ID.finditer(text):
            idx['id'].add(m.group(1))

    for path in glob.glob(os.path.join(res_dir, '**', '*'), recursive=True):
        if not os.path.isfile(path):
            continue
        rel = os.path.relpath(path, res_dir).replace(os.sep, '/')
        folder = rel.split('/')[0]
        base = folder.split('-')[0]
        if base not in FILE_TYPES:
            continue
        name = rel.split('/', 1)[1]
        name = name.split('.', 1)[0]
        idx[base].add(name)
        if base in ('layout', 'drawable', 'anim', 'menu', 'navigation', 'raw'):
            text = ''
            if path.endswith('.xml'):
                try:
                    text = open(path, encoding='utf-8', errors='replace').read()
                except OSError:
                    text = ''
            for m in INLINE_ID.finditer(text):
                idx['id'].add(m.group(1))

    return idx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--res', default='TMessagesProj/src/main/res')
    ap.add_argument('--roots', default='TMessagesProj/src/main/java,TMessagesProj/src/main/kotlin')
    ap.add_argument('--limit', type=int, default=40)
    ap.add_argument('--allow', default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                    'resources_allow.txt'))
    a = ap.parse_args()

    idx = index_res(a.res)
    print('indexed: ' + ', '.join(f'{k}={len(v)}' for k, v in sorted(idx.items())))

    missing = collections.defaultdict(list)
    checked = 0
    for p in sources(a.roots):
        text = open(p, encoding='utf-8', errors='replace').read()
        for m in REF.finditer(text):
            kind, name = m.group(1), m.group(2)
            if kind not in idx:
                continue
            checked += 1
            if name not in idx[kind]:
                missing[(kind, name)].append(os.path.basename(p))

    allowed = set()
    if a.allow and os.path.exists(a.allow):
        for line in open(a.allow, encoding='utf-8'):
            line = line.split('#', 1)[0].strip()
            if line:
                allowed.add(line)
    skipped = [k for k in missing if f'R.{k[0]}.{k[1]}' in allowed]
    for k in skipped:
        del missing[k]
    if skipped:
        print(f'ignored {len(skipped)} entries listed in {os.path.basename(a.allow)}')

    total = sum(len(v) for v in missing.values())
    print(f'references checked: {checked}, unresolved: {total} ({len(missing)} distinct)')
    for (kind, name), where in sorted(missing.items(), key=lambda kv: -len(kv[1]))[: a.limit]:
        print(f'  R.{kind}.{name}   x{len(where)}  {sorted(set(where))[:3]}')
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main())
