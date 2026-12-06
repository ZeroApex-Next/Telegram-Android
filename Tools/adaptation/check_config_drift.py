#!/usr/bin/env python3
"""Report old-style reads of MessagesController config flags.

13.4.4 moved them into messagesController.config.<name>.get(); the fork's code (and
anything merged from it) may still write getMessagesController().<name>.
"""
import argparse, glob, os, re, sys

CFG = 'TMessagesProj/src/main/java/org/telegram/messenger/AppGlobalConfig.java'
REF = re.compile(r'(?:getMessagesController\(\)|MessagesController\.getInstance\([^)]*\)|messagesController)\.(\w+)\b')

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
    a = ap.parse_args()
    fields = set(re.findall(r'public final Config\w+ (\w+) =', open(CFG, encoding='utf-8').read()))
    hits = []
    for p in sources(a.roots):
        text = re.sub(r'/\*.*?\*/', '', open(p, encoding='utf-8', errors='replace').read(), flags=re.S)
        for i, line in enumerate(text.split('\n'), 1):
            if line.strip().startswith('//'):
                continue
            for m in REF.finditer(line):
                if m.group(1) in fields and '.config.' not in line:
                    hits.append((p, i, m.group(1)))
    print(f'config fields: {len(fields)}, stale reads: {len(hits)}')
    for p, i, n in hits:
        print(f'  {os.path.basename(p)}:{i} .{n} -> .config.{n}.get()')
    return 1 if hits else 0

if __name__ == '__main__':
    sys.exit(main())
