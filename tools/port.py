#!/usr/bin/env python3
"""Generates gen/ (Z80 source) from the disassembly in ref/ (SM83) plus src/ (the port).

1. copies every .asm/.inc of the disassembly;
2. applies src/edits.py (line edits) and src/patch/*.asm (whole routine replacements);
3. rewrites the few SM83 instructions that have no identical Z80 encoding.
RGBDS stays the assembler: every other SM83 opcode has the same byte on the Z80.

Yellow (GAME=yellow) uses the same files, then those of src/yellow: a routine in src/yellow/patch replaces the one of
src/patch for the same label, src/yellow/gg replaces or adds files of src/gg, and each src/yellow/edits_*.py has
EDITS, SKIP (the common edits that Yellow does not want: file, old) and perhaps transform(files).

port.py                    writes gen/
port.py check [TEXT]       writes nothing, lists everything that does not apply (only lines with TEXT)
port.py show FILE LABEL    a routine of the original: hash and numbered lines (LABEL `*` = the whole file)
"""
import hashlib, re, sys, importlib.util
from game import *
SRC = ROOT/'src'
PROBLEMS = []

REGMEM = {'hl', 'bc', 'de', 'hli', 'hld', 'hl+', 'hl-', 'c'}

def split_comment(line):
    q = None
    for i, ch in enumerate(line):
        if q:
            if ch == '\\': continue
            if ch == q and line[i-1] != '\\': q = None
        elif ch in '"\'': q = ch
        elif ch == ';': return line[:i], line[i:]
    return line, ''

LABEL = re.compile(r'^(\s*(?:[A-Za-z_][\w{}:]*|\.[\w{}]+)?(?:\\@)?::?|\.[\w]+)(?=\s|$)')

def z80(op):
    """one SM83 instruction -> equivalent (list of) RGBASM statements, or None to keep it"""
    m = re.match(r'(\w+)\s*(.*)$', op)
    if not m: return None
    mn, args = m.group(1).lower(), m.group(2).strip()
    if mn in ('ld', 'ldh'):
        m = re.match(r'(?i)a\s*,\s*\[\s*(.+?)\s*\]$', args)
        if m:
            x = m.group(1); k = x.lower().replace(' ', '')
            if x == 'rLY': return 'db $db, VDP_VLINE :: sub GG_TOP - 1'
            if x == 'rDIV': return 'db $ed, $5f' # ld a, r
            if k in ('hli', 'hl+'): return 'ld a, [hl] :: inc hl'
            if k in ('hld', 'hl-'): return 'ld a, [hl] :: dec hl'
            if k in REGMEM and not (k == 'c'): return None
            if k == 'c' or k.startswith('$ff00'): raise ValueError('unsupported: '+op)
            return f'db $3a :: dw {x}'
        m = re.match(r'(?i)\[\s*(.+?)\s*\]\s*,\s*a$', args)
        if m:
            x = m.group(1); k = x.lower().replace(' ', '')
            if k in ('hli', 'hl+'): return 'ld [hl], a :: inc hl'
            if k in ('hld', 'hl-'): return 'ld [hl], a :: dec hl'
            if k in REGMEM and not (k == 'c'): return None
            if k == 'c' or k.startswith('$ff00'): raise ValueError('unsupported: '+op)
            return f'db $32 :: dw {x}'
        if mn == 'ldh' or re.match(r'(?i)hl\s*,\s*sp\b', args) or re.search(r'(?i),\s*sp$', args):
            raise ValueError('unsupported: '+op)
        return None
    if mn == 'swap':
        # last rotate is the CB form so Z reflects the result, as on the SM83 (carry differs)
        return 'rlca :: rlca :: rlca :: rlca' if args.lower() == 'a' else ' :: '.join([f'rlc {args}']*4)
    if mn == 'reti': return 'ei :: ret'
    if mn == 'stop': raise ValueError('unsupported: '+op)
    return None

def convert(text, name, longjr=()):
    out = []
    for n, line in enumerate(text.split('\n'), 1):
        code, com = split_comment(line)
        m = LABEL.match(code)
        head, body = (code[:m.end()], code[m.end():]) if m else ('', code)
        parts = [p.strip() for p in re.split(r'\s::\s', body)] if ' :: ' in body else [body.strip()]
        try: new = [z80(p) if p else None for p in parts]
        except ValueError as e: sys.exit(f'{name}:{n}: {e}')
        if any(new): body = '\t' + ' :: '.join(b or p for b, p in zip(new, parts)) + (' ' if com else '')
        if (name, n) in longjr: body = re.sub(r'\bjr\b', 'jp', body)
        out.append(head + body + com)
    return '\n'.join(out)

def sha(text): return hashlib.sha1(text.encode()).hexdigest()[:8]

def routine(text, name, label):
    """(start, end) from global label `label` to the next global label (or end of file); `*` is the whole file"""
    if label == '*': return 0, len(text)
    m = re.search(rf'^{re.escape(label)}::?.*$', text, re.M)
    if not m: sys.exit(f'patch: {label} not found in {name}')
    n = re.compile(r'^(?:[A-Za-z_]\w*::?|SECTION\b|INCLUDE\b|ENDSECTION\b)', re.M).search(text, m.end())
    return m.start(), n.start() if n else len(text)

def replace_routine(text, name, label, new):
    a, b = routine(text, name, label)
    return text[:a] + new.rstrip('\n') + '\n\n' + text[b:]

def expand(new, old='', orig={}):
    """`;= 3-9` stands for lines 3 to 9 of the code that is replaced, `;= file Label sha 3-9` for lines of another
    routine; ` | sha 4-10` may follow, for the version of that routine in another game"""
    def lines(m):
        t = old; where = m[4]
        if m[1]:
            a, b = routine(orig[m[1]], m[1], m[2]); t = orig[m[1]][a:b]
            versions = dict(v.split() for v in f'{m[3]} {m[4]}'.split(' | '))
            if sha(t) not in versions: sys.exit(f'{m[1]}: {m[2]} is not a version that this port was made for (it is {sha(t)})')
            where = versions[sha(t)]
        a, _, b = where.partition('-')
        return '\n'.join(t.split('\n')[int(a)-1:int(b or a)])
    return re.sub(r'^;= (?:(\S+) (\S+) (\w+) )?(\d+(?:-\d+)?(?: \| \w+ \d+(?:-\d+)?)*)$', lines, new, flags=re.M)

def span(text, first, n, h):
    """the n lines of `text` that start with the line `first` and have the hash `h`"""
    L = text.splitlines(True)
    for i, l in enumerate(L):
        if l == first and sha(''.join(L[i:i+n])) == h: return ''.join(L[i:i+n])
    sys.exit(f'edit: {n} lines from {first!r} not found')

def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod

def attempt(what, f, *args):
    """a problem does not hide the next ones"""
    try: return f(*args)
    except (SystemExit, Exception) as e: PROBLEMS.append(f'{what}: {type(e).__name__} {e}'.replace('SystemExit ', '')[:300])

def patches(d):
    """(file, label) -> (place, hashes, new code), from blocks ";@@ file Label [hashes of the original]" """
    out = {}
    for p in sorted(d.glob('*.asm')):
        for blk in re.split(r'^;@@ ', p.read_text(), flags=re.M)[1:]:
            head, _, body = blk.partition('\n'); f, label, *h = head.split()
            if (f, label) in out: sys.exit(f'{p}: {f} {label} is patched twice')
            out[f, label] = f'{p.relative_to(SRC)}: {f} {label}', h, body
    return out

def generate():
    files = {str(p.relative_to(REF)): p.read_text() for p in REF.rglob('*') if p.suffix in ('.asm', '.inc')}
    orig = dict(files); ed = load(SRC/'edits.py'); extra = [m for p in sorted((SRC/'yellow').glob('edits_*.py')) if (m := attempt(p.name, load, p))] if YELLOW else []

    def patch(f, label, h, body):
        a, b = routine(files[f], f, label); old = files[f][a:b]
        if h and sha(old) not in h: sys.exit(f'not a version that this port was made for (it is {sha(old)})')
        body = expand(body, old)
        files[f] = body if label == '*' else replace_routine(files[f], f, label, body)
    todo = patches(SRC/'patch')
    if YELLOW: todo.update(patches(SRC/'yellow/patch'))
    for (f, label), (place, h, body) in todo.items():
        if body.strip() != ';= all': attempt(place, patch, f, label, h, body) # `;= all`: Yellow keeps the original

    def edit(f, old, new, want=1):
        if not isinstance(old, str): old = span(files[f], *old); new = expand(new, old)
        got = files[f].count(old)
        if got != want: sys.exit(f'found {got}x, expected {want}')
        files[f] = files[f].replace(old, new)
    skip = [s for m in extra for s in getattr(m, 'SKIP', [])]
    for s in skip:
        if s not in [e[:2] for e in ed.EDITS]: PROBLEMS.append(f'SKIP: {s} is not a common edit')
    for where, edits in [('edits.py', [e for e in ed.EDITS if e[:2] not in skip])] + [(m.__name__, m.EDITS) for m in extra]:
        for e in edits: attempt(f'{where}: {e[0]}: {e[1]!r}', edit, *e)
    for m in [ed] + extra:
        if hasattr(m, 'transform'): attempt(f'{m.__name__}.transform', m.transform, files)
    for d in [SRC/'gg'] + [SRC/'yellow/gg']*YELLOW:
        for p in d.rglob('*.asm'):
            f = attempt(p.relative_to(SRC), lambda: expand(p.read_text(), orig=orig))
            if f is not None: files['gg/'+str(p.relative_to(d))] = f
    lj = OUT/'longjr.txt'
    longjr = {(a, int(b)) for a, b in (l.rsplit(':', 1) for l in lj.read_text().split())} if lj.exists() else set()
    return {f: attempt('translation', convert, t, f, longjr) for f, t in files.items()}

def main(write=True, only=''):
    files = generate()
    if PROBLEMS: print(*(p for p in PROBLEMS if only in p), sep='\n'); print(len(PROBLEMS), 'problems'); sys.exit(1)
    for f, t in files.items() if write else ():
        q = GEN/f
        if q.exists() and q.read_text() == t: continue
        q.parent.mkdir(parents=True, exist_ok=True); q.write_text(t)

def show(f, label):
    t = (REF/f).read_text(); a, b = routine(t, f, label); t = t[a:b]; print(f';@@ {f} {label} {sha(t)}')
    for n, l in enumerate(t.split('\n'), 1): print(f'{n:4} {l}')

def selftest():
    T = {'\tldh a, [hFoo + 1] ; x': '\tdb $3a :: dw hFoo + 1 ; x', '\tld [hli], a': '\tld [hl], a :: inc hl',
         '.lp:\tld a, [wBar]': '.lp:\tdb $3a :: dw wBar', '\tld a, [de]': '\tld a, [de]', '\tswap b': '\trlc b :: rlc b :: rlc b :: rlc b',
         '\treti': '\tei :: ret', '\tld a, "@"': '\tld a, "@"', "\tcp ';'": "\tcp ';'", '\tld [hl], a': '\tld [hl], a',
         '\tldh [rBGP], a': '\tdb $32 :: dw rBGP', '\tld a, [wX + ((\\1) / 8)]': '\tdb $3a :: dw wX + ((\\1) / 8)'}
    for a, b in T.items(): assert convert(a, 't') == b, (a, convert(a, 't'), b)
    assert convert('\tjr nz, .x', 'f', {('f', 1)}) == '\tjp nz, .x'
    assert expand(';= 2-3\n\tnop\n;= 1', 'a\nb\nc') == 'b\nc\n\tnop\na'
    assert expand(';= f A 11111111 1 | 07590aea 2-3', orig={'f': 'A::\n\tnop\n\tret\nB:\n'}) == '\tnop\n\tret', sha('A::\n\tnop\n\tret\n')
    assert span('x\ny\nx\nz\n', 'x\n', 2, sha('x\nz\n')) == 'x\nz\n'
    assert replace_routine('A::\n\tnop\nB:\n\tret\n', 'f', 'A', 'A::\n\tret\n') == 'A::\n\tret\n\nB:\n\tret\n'

if __name__ == '__main__':
    selftest()
    cmd, *args = sys.argv[1:] or ['build']
    if cmd == 'show': show(*args)
    elif cmd == 'check': main(False, *args)
    elif cmd != 'test': main()
