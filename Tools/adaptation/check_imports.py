#!/usr/bin/env python3
"""Report imports whose target class does not exist in this tree.

Cheap, compiler-adjacent check: an import of a class that is not in any source root is a
guaranteed compile error. Third-party / platform packages are skipped by prefix.

usage: python3 Tools/adaptation/check_imports.py [--roots a,b] [--extra-roots a,b]
"""
import argparse, glob, os, re, sys, collections

# packages provided by the SDK / dependencies / generated code
EXTERNAL_PREFIXES = (
    'android.', 'androidx.', 'com.google.', 'com.android.', 'com.huawei.', 'com.firebase.',
    'com.stripe.', 'com.squareup.', 'com.jaredrummler.', 'com.neovisionaries.', 'com.zxing.',
    'com.madgag.', 'com.loopj.', 'com.carrotsearch.', 'com.facebook.', 'com.microsoft.',
    'com.nostra13.', 'com.sec.', 'com.tencent.', 'com.twitter.', 'com.bumptech.', 'com.unity3d.',
    'com.vk.', 'com.instabug.', 'com.appsflyer.', 'com.adjust.', 'com.mapbox.', 'com.hbb20.',
    'com.dexterous.', 'com.bytedance.', 'com.samsung.', 'com.oppo.', 'com.vivo.', 'com.miui.',
    'com.radolyn.ayugram.database.entities',  # room entities may be generated
    'kotlin', 'kotlinx.', 'org.jetbrains.', 'org.json.', 'org.xmlpull.', 'org.webrtc.',
    'org.osmdroid.', 'org.nanohttpd.', 'org.unifiedpush.', 'org.apache.', 'org.telegram.tgnet.tlrpc',
    'org.telegram.tgnet.TLRPC', 'org.telegram.SQLite', 'org.telegram.messenger.BuildConfig',
    'org.telegram.messenger.BuildVars', 'org.telegram.messenger.ApplicationLoader',
    'org.telegram.messenger.R', 'org.telegram.ui.ActionBar.R', 'org.telegram.messenger.BuildConfig',
    'javax.', 'java.', 'dalvik.', 'me.vkryl.', 'tw.nekomimi.nekogram.R', 'xyz.nextalone.nagram.R',
    'app.nekogram.', 'io.noties.', 'dnsjava.', 'okhttp3.', 'com.googlecode.', 'com.squareup',
    'org.scilab.', 'ru.noties.', 'it.innove.', 'net.hockeyapp.', 'com.crashlytics.',
    'com.amazon.', 'org.webrtc.', 'com.google.zxing', 'com.android.billingclient',
    'com.coremedia.', 'com.h6ah4i.', 'com.otaliastudios.', 'org.telegram.android.',
    'traffic.', 'com.googlecode.mp4parser', 'com.journeyapps.', 'com.otaliastudios',
    'org.xml.sax', 'org.checkerframework.', 'org.jspecify.', 'org.intellij.',
    'fi.iki.', 'com.mp4parser.', 'org.aspectj.', 'org.commonmark.', 'com.plattysoft.', 'org.xbill.',
    'org.webrtc.', 'org.telegram.ui.Components.blur3.capture.IBlur3',
    'org.jetbrains.annotations', 'org.telegram.localization.',
)

IMPORT = re.compile(r'^\s*import\s+(static\s+)?([\w.]+)(?:\.\*)?\s*;?\s*$', re.M)
KT_IMPORT = re.compile(r'^\s*import\s+([\w.]+)(?:\.\*)?\s*$', re.M)



def resolves(fqn, available, kt_decls=None):
    """True if the import names something we have: a class, a nested class, a *Kt facade
    or (for static imports) a member of one of those."""
    parts = fqn.split('.')
    for cut in range(len(parts) - 1, 0, -1):
        pkg = '.'.join(parts[:cut])
        simple = parts[cut]
        names = available.get(pkg)
        if not names:
            continue
        if simple in names or (simple.endswith('Kt') and simple[:-2] in names):
            return True
        if kt_decls and simple in kt_decls.get(pkg, ()):
            return True
    return False


def sources(roots):
    out = []
    for root in roots.split(','):
        root = root.strip()
        if root and os.path.isdir(root):
            for ext in ('*.java', '*.kt'):
                out += glob.glob(os.path.join(root, '**', ext), recursive=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--roots', default='TMessagesProj/src/main/java,TMessagesProj/src/main/kotlin')
    ap.add_argument('--extra-roots', default='TMessagesProj_App/src/main/java,'
                                             'TMessagesProj_AppStandalone/src/main/java,'
                                             'TMessagesProj_AppHuawei/src/main/java,'
                                             'TMessagesProj_AppHockeyApp/src/main/java,'
                                             'TMessagesProj_AppTests/src/main/java')
    ap.add_argument('--limit', type=int, default=60)
    a = ap.parse_args()

    roots = [r.strip() for r in a.roots.split(',') if r.strip()]
    files = sources(a.roots + ',' + a.extra_roots)

    # index of available classes: package path -> set of simple names
    # index by the *declared* package: some fork files live in a folder that does not
    # match their package statement (javac is fine with that, folder-based indexes are not)
    available = collections.defaultdict(set)
    for p in files:
        src = open(p, encoding='utf-8', errors='replace').read()
        m = re.search(r'^\s*package\s+([\w.]+)', src, re.M)
        if not m:
            continue
        available[m.group(1)].add(os.path.splitext(os.path.basename(p))[0])

    kt_decls = collections.defaultdict(set)
    for p in files:
        if not p.endswith('.kt'):
            continue
        src = open(p, encoding='utf-8', errors='replace').read()
        pm = re.search(r'^\s*package\s+([\w.]+)', src, re.M)
        if not pm:
            continue
        pkg = pm.group(1)
        for m in re.finditer(r'^\s*(?:private |internal |public |expect |actual )*'
                             r'(?:object|class|interface|enum class|fun|val|var|typealias)\s+'
                             r'(?:<[^>]*>\s*)?(?:[\w.<>?]+\.)?(\w+)', src, re.M):
            kt_decls[pkg].add(m.group(1))

    missing = collections.defaultdict(list)
    for p in sources(a.roots):
        text = open(p, encoding='utf-8', errors='replace').read()
        pat = KT_IMPORT if p.endswith('.kt') else IMPORT
        for m in pat.finditer(text):
            if p.endswith('.kt'):
                fqn = m.group(1)
            else:
                fqn = m.group(2)
            if not fqn or fqn.startswith(EXTERNAL_PREFIXES):
                continue
            if m.group(0).rstrip().rstrip(';').endswith('*'):
                continue  # on-demand package import
            if resolves(fqn, available, kt_decls):
                continue
            missing[fqn].append(os.path.basename(p))

    total = sum(len(v) for v in missing.values())
    print(f'checked {len(sources(a.roots))} sources, unresolved imports: {total} ({len(missing)} distinct)')
    for fqn, where in sorted(missing.items(), key=lambda kv: -len(kv[1]))[: a.limit]:
        print(f'  {fqn}   x{len(where)}  {sorted(set(where))[:3]}')
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main())
