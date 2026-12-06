#!/usr/bin/env python3
"""Report references to members a core singleton no longer declares.

Catches the "upstream dropped a public field during its refactor, fork code still reads
it" case (e.g. MessagesController.roundVideoSize).
"""
import argparse, collections, glob, os, re, sys

PKG = 'TMessagesProj/src/main/java/org/telegram/messenger/'
CLASSES = ['MessagesController', 'MediaDataController', 'LocaleController', 'FileLoader',
           'SharedConfig', 'ContactsController', 'MessagesStorage', 'NotificationCenter',
           'ImageLoader', 'SendMessagesHelper', 'ChatObject', 'MessageObject', 'AndroidUtilities']
DEF = re.compile(r'\b(?:public|protected|private)\s+(?:static\s+)?(?:final\s+)?[\w<>\[\],.?\s]+?\s(\w+)\s*(?:\(|=|;|,)')
# package-private / multi-declarator fields: "Type a, b;" or "ArrayList<X> y = ..."
FIELD = re.compile(r'^\s*(?:(?:public|protected|private|static|final)\s+)*[\w<>\[\],.?]+\s+([\w\s,]+?)\s*(?:=|;)', re.M)


def declared_names(src):
    names = set(DEF.findall(src))
    for group in FIELD.findall(src):
        for part in group.split(','):
            part = part.strip()
            if part.isidentifier():
                names.add(part)
    return names
SKIP = re.compile(r'^(this|class|super)$')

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
    known = {}
    for c in CLASSES:
        path = os.path.join(PKG, c + '.java')
        if os.path.exists(path):
            known[c] = declared_names(open(path, encoding='utf-8', errors='replace').read())
    # Kotlin extensions count as members for call-site purposes: fun Receiver.name(...)
    extensions = collections.defaultdict(set)
    for path in sources(a.roots):
        if not path.endswith('.kt'):
            continue
        src = open(path, encoding='utf-8', errors='replace').read()
        for recv, ext in re.findall(r'fun\s+([A-Z]\w+)\.(\w+)', src):
            extensions[recv].add(ext)

    pat = re.compile(r'(?<![A-Za-z])([A-Z]\w+)\.(?:getInstance\([^()]*\)\.)?([a-z]\w+)\b')
    hits = []
    for p in sources(a.roots):
        text = re.sub(r'/\*.*?\*/', '', open(p, encoding='utf-8', errors='replace').read(), flags=re.S)
        for i, line in enumerate(text.split('\n'), 1):
            if line.strip().startswith('//'):
                continue
            for m in pat.finditer(line):
                cls, mem = m.group(1), m.group(2)
                if (cls in known and mem not in known[cls] and mem not in extensions[cls]
                        and not SKIP.match(mem)):
                    hits.append((cls, mem, p, i))
    print(f'missing member references: {len(hits)}')
    for cls, mem, p, i in hits:
        print(f'  {cls}.{mem}  {os.path.basename(p)}:{i}')
    return 1 if hits else 0

if __name__ == '__main__':
    sys.exit(main())
