#!/usr/bin/env python3
"""Report calls whose argument count matches no declaration of that method.

Upstream reshuffles method signatures between releases; the fork's code (or merged
code calling it) can end up passing the old number of arguments. This indexes the
declarations of a set of core classes and compares them with call sites that go through
the usual singletons/accessors.

Approximations: parameter types/overload resolution are ignored, only the argument count
is compared. Varargs are honoured. Calls inside comments are skipped.
"""
import argparse, glob, os, re, sys, collections

PKG = 'TMessagesProj/src/main/java/org/telegram/messenger/'
CLASSES = [
    'MessagesController', 'SendMessagesHelper', 'MediaController', 'MediaDataController',
    'FileLoader', 'MessagesStorage', 'ContactsController', 'NotificationsController',
    'MessageObject', 'ChatObject', 'LocaleController', 'SharedConfig', 'ImageLoader',
    'DownloadController', 'MessagesQuery', 'ChatActivity',
]
# accessor -> class
ACCESSORS = {
    'getMessagesController()': 'MessagesController',
    'getSendMessagesHelper()': 'SendMessagesHelper',
    'getMediaController()': 'MediaController',
    'getMediaDataController()': 'MediaDataController',
    'getFileLoader()': 'FileLoader',
    'getMessagesStorage()': 'MessagesStorage',
    'getContactsController()': 'ContactsController',
    'getNotificationsController()': 'NotificationsController',
    'getLocaleController()': 'LocaleController',
    'getImageLoader()': 'ImageLoader',
    'getDownloadController()': 'DownloadController',
}
# Class.method(  for statics
STATIC = re.compile(r'(?<![A-Za-z.])([A-Z]\w+)\.(\w+)\s*\(')
DECL = re.compile(r'^\s{4}(?:@\w+(?:\([^)]*\))?\s+)*(?:public|protected|private|static|final|synchronized|native|\s)+[\w<>\[\],.?]+\s+(\w+)\s*\(', re.M)
SKIP_NAMES = {'if', 'for', 'while', 'switch', 'catch', 'synchronized', 'return', 'new'}


def arity_of_params(params: str):
    """Return (min_args, max_args_or_None)."""
    depth, cur, parts = 0, [], []
    for ch in params:
        if ch in '<([':
            depth += 1
        elif ch in '>)]':
            depth -= 1
        if ch == ',' and depth == 0:
            parts.append(''.join(cur))
            cur = []
        else:
            cur.append(ch)
    tail = ''.join(cur).strip()
    if tail or parts:
        parts.append(tail)
    parts = [p.strip() for p in parts if p.strip()]
    if not parts:
        return 0, 0
    if '...' in parts[-1]:
        return len(parts) - 1, None
    return len(parts), len(parts)


def count_args(text: str, start: int):
    """Count top-level arguments of the call whose '(' is at text[start]."""
    depth = 0
    args = 1
    i = start
    in_str = None
    while i < len(text):
        ch = text[i]
        if in_str:
            if ch == '\\':
                i += 2
                continue
            if ch == in_str:
                in_str = None
        elif ch in '"\'"':
            in_str = ch
        elif ch in '([{':
            depth += 1
        elif ch in ')]}':
            depth -= 1
            if depth == 0:
                inner = text[start + 1:i].strip()
                return 0 if not inner else args
        elif ch == ',' and depth == 1:
            args += 1
        i += 1
    return None


def index_class(path):
    src = open(path, encoding='utf-8', errors='replace').read()
    src = re.sub(r'/\*.*?\*/', lambda m: re.sub(r'[^\n]', ' ', m.group(0)), src, flags=re.S)
    src = re.sub(r'//.*', lambda m: re.sub(r'[^\n]', ' ', m.group(0)), src)
    decls = collections.defaultdict(list)
    for m in re.finditer(r'\b(\w+)\s*\(', src):
        name = m.group(1)
        if name in SKIP_NAMES:
            continue
        if m.start() > 0 and src[m.start() - 1] == '.':
            continue
        open_paren = m.end() - 1
        depth, i = 0, open_paren
        while i < len(src):
            if src[i] == '(':
                depth += 1
            elif src[i] == ')':
                depth -= 1
                if depth == 0:
                    break
            i += 1
        tail = src[i + 1:i + 40].lstrip()
        if not (tail.startswith('{') or tail.startswith('throws')):
            continue  # a call, not a declaration
        decls[name].append(arity_of_params(src[open_paren + 1:i]))
    return decls


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='TMessagesProj/src/main/java')
    ap.add_argument('--limit', type=int, default=40)
    ap.add_argument('--allow', default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                    'signature_drift_allow.txt'))
    a = ap.parse_args()

    index = {}
    for c in CLASSES:
        p = os.path.join(PKG, c + '.java')
        if os.path.exists(p):
            index[c] = index_class(p)
    print(f'indexed {len(index)} classes')

    findings = collections.defaultdict(list)
    for p in glob.glob(os.path.join(a.root, '**/*.java'), recursive=True):
        raw = open(p, encoding='utf-8', errors='replace').read()
        text = re.sub(r'/\*.*?\*/', lambda m: re.sub(r'[^\n]', ' ', m.group(0)), raw, flags=re.S)
        text = re.sub(r'//.*', lambda m: re.sub(r'[^\n]', ' ', m.group(0)), text)
        for m in STATIC.finditer(text):
            cls, meth = m.group(1), m.group(2)
            if cls not in index or meth not in index[cls]:
                continue
            argc = count_args(text, m.end() - 1)
            if argc is None:
                continue
            oks = index[cls][meth]
            if any(lo <= argc and (hi is None or argc <= hi) for lo, hi in oks):
                continue
            line = text.count('\n', 0, m.start()) + 1
            findings[(cls, meth, argc)].append(f'{os.path.basename(p)}:{line}')
        for acc, cls in ACCESSORS.items():
            if cls not in index:
                continue
            for m in re.finditer(re.escape(acc) + r'\.(\w+)\s*\(', text):
                meth = m.group(1)
                if meth not in index[cls]:
                    continue
                argc = count_args(text, m.end() - 1)
                if argc is None:
                    continue
                oks = index[cls][meth]
                if any(lo <= argc and (hi is None or argc <= hi) for lo, hi in oks):
                    continue
                line = text.count('\n', 0, m.start()) + 1
                findings[(cls, meth, argc)].append(f'{os.path.basename(p)}:{line}')

    allowed = set()
    if a.allow and os.path.exists(a.allow):
        for line in open(a.allow, encoding='utf-8'):
            line = line.split('#', 1)[0].strip()
            if line:
                allowed.add(line)

    filtered = {k: v for k, v in findings.items() if f'{k[0]}.{k[1]}' not in allowed}
    skipped = len(findings) - len(filtered)
    if skipped:
        print(f'ignored {skipped} tuple(s) listed in {os.path.basename(a.allow)}')
    findings = filtered
    total = sum(len(v) for v in findings.values())
    print(f'suspect call sites: {total} across {len(findings)} (class, method, argc) tuples')
    for (cls, meth, argc), where in sorted(findings.items(), key=lambda kv: -len(kv[1]))[: a.limit]:
        oks = ', '.join(f'{lo}-{hi if hi is not None else "n"}' for lo, hi in index[cls][meth])
        print(f'  {cls}.{meth}({argc} args)   declared: {oks}   x{len(where)}  e.g. {where[:3]}')
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main())
