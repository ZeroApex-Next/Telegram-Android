#!/usr/bin/env python3
"""Report NagramX helpers that are still called but have no definition.

The fork's code was reverted file by file in a few places; a call can survive while
its definition disappears with the reverted file. Reads the exported fork deltas
(Tools/adaptation/portlist/*.nx.diff) for the names the fork added, then checks the
tree for a definition and for real call sites.

usage: python3 Tools/adaptation/check_dangling_calls.py [--root TMessagesProj/src/main/java]
"""
import argparse, glob, os, re, sys

DECL = re.compile(r'^\+\s{0,8}(?:public|private|protected|static|final|\s)*[\w<>\[\],. ]+\s+(\w+)\s*\(')
DEF = re.compile(r'^\s{0,12}(?:public|private|protected|static|final|abstract|synchronized|\s)*[\w<>\[\],.? ]+\s+(\w+)\s*\([^;]*\)\s*\{', re.M)
NOISE = {'if', 'for', 'while', 'switch', 'catch', 'return', 'new', 'synchronized', 'else', 'try'}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='TMessagesProj/src/main/java')
    ap.add_argument('--portlist', default=None)
    a = ap.parse_args()
    portlist = a.portlist or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'portlist')

    names = set()
    for f in glob.glob(os.path.join(portlist, '*.nx.diff')):
        for line in open(f, encoding='utf-8', errors='replace'):
            m = DECL.match(line)
            if m:
                names.add(m.group(1))
    names -= NOISE

    files = glob.glob(os.path.join(a.root, '**/*.java'), recursive=True)
    texts = {p: open(p, encoding='utf-8', errors='replace').read() for p in files}

    defined = set()
    for s in texts.values():
        defined.update(DEF.findall(s))

    missing = sorted(n for n in names if n not in defined)
    report = []
    for name in missing:
        pat = re.compile(r'(?<![\w.])' + re.escape(name) + r'\s*\(')
        callers = sorted({os.path.basename(p) for p, s in texts.items() if pat.search(s)})
        if callers:
            report.append((name, callers))

    print(f'fork helpers without a definition: {len(missing)}')
    print(f'of those, actually called: {len(report)}')
    for name, callers in report:
        print(f'  {name}: {callers[:4]}')
    return 1 if report else 0

if __name__ == '__main__':
    sys.exit(main())
