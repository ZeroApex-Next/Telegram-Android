#!/usr/bin/env python3
"""Report NagramX helpers that are still called but have no definition.

The fork's code was reverted file by file in a few places; a call can survive while
its definition disappears with the reverted file. Reads the exported fork deltas
(Tools/adaptation/portlist/*.nx.diff) for the names the fork added, then checks the
tree for a definition and for real call sites.

Fast path: one substring pass over the tree builds a name -> files map, and only those
files get the (slower) regex treatment.
"""
import argparse, collections, glob, os, re, sys

DECL = re.compile(r'^\+\s{0,8}(?:public|private|protected|static|final|\s)*[\w<>\[\],. ]+\s+(\w+)\s*\(')
SKIP_NAMES = {'if', 'for', 'while', 'switch', 'catch', 'return', 'new', 'synchronized', 'else', 'try'}


def sources(roots):
    out = []
    for root in roots.split(','):
        root = root.strip()
        if not root or not os.path.isdir(root):
            continue
        for ext in ('*.java', '*.kt'):
            out += glob.glob(os.path.join(root, '**', ext), recursive=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--roots', default='TMessagesProj/src/main/java,TMessagesProj/src/main/kotlin')
    ap.add_argument('--portlist', default=None)
    ap.add_argument('--allow', default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                    'dangling_allow.txt'))
    a = ap.parse_args()
    portlist = a.portlist or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'portlist')

    names = set()
    for f in glob.glob(os.path.join(portlist, '*.nx.diff')):
        for line in open(f, encoding='utf-8', errors='replace'):
            m = DECL.match(line)
            if m:
                names.add(m.group(1))
    names -= SKIP_NAMES
    if not names:
        print('no fork deltas found')
        return 0

    files = sources(a.roots)
    texts = {}
    for path in files:
        try:
            texts[path] = open(path, encoding='utf-8', errors='replace').read()
        except OSError:
            continue

    # name -> files that mention it at all (cheap C-level substring test)
    mentioned = collections.defaultdict(list)
    for path, text in texts.items():
        for name in names:
            if name in text:
                mentioned[name].append(path)
    print(f'fork-added names: {len(names)}, mentioned somewhere: {len(mentioned)}')

    def_pat_cache = {}
    report = []
    for name, paths in mentioned.items():
        if name not in def_pat_cache:
            def_pat_cache[name] = (
                re.compile(r'\b' + re.escape(name) + r'\s*\([^;{}]{0,8000}\)\s*(?:throws [\w, .]+)?\s*\{'),
                re.compile(r'(?<![\w.])' + re.escape(name) + r'\s*\('),
            )
        def_re, call_re = def_pat_cache[name]
        defined = any(def_re.search(texts[p]) for p in paths)
        if defined:
            continue
        callers = sorted({os.path.basename(p) for p in paths if call_re.search(texts[p])})
        if callers:
            report.append((name, callers))

    allowed = set()
    if a.allow and os.path.exists(a.allow):
        for line in open(a.allow, encoding='utf-8'):
            line = line.split('#', 1)[0].strip()
            if line:
                allowed.add(line)
    if allowed:
        report = [r for r in report if r[0] not in allowed]

    print(f'dangling (called, never defined): {len(report)}')
    for name, callers in report:
        print(f'  {name}: {callers[:4]}')
    return 1 if report else 0


if __name__ == '__main__':
    sys.exit(main())
