#!/usr/bin/env python3
"""The game's logic from start to end: every text of every map, scripts, trainers, wild mons, items, tables of the engine.
Both games do the same steps, one process each; the texts they show and what they leave in RAM, variable by variable,
must be the same. Pictures are compared too, but only listed: some are taken in the middle of a change.
Usage: tools/check_story.py [names of parts; none: the first five; `long`: all, half an hour]
   -> story_<part>.png in the folder of the build: pictures that differ (GB, GG). MAP=<pattern>: only those maps or journeys"""
import difflib, random, traceback, zlib
from check_screens import *

def consts(name):
    """constants/<name>.asm"""
    v = 0; r = {}
    for l in (REF/f'constants/{name}.asm').read_text().split('\n'):
        m = re.match(r'\s*(const_def|const_skip|const_next|const(?:_export)?|add_hm|add_tm)\b\s*([^;]*)', l)
        if not m or '\\' in m[2]: continue
        num = lambda t, d: eval(t.replace('$', '0x').split(',')[0], {}, r) if t else d
        if m[1] == 'const_def': v = num(m[2].strip(), 0)
        elif m[1] == 'const_skip': v += num(m[2].strip(), 1)
        elif m[1] == 'const_next': v = num(m[2].strip(), 0)
        else: r[{'add_tm': 'TM_', 'add_hm': 'HM_'}.get(m[1], '') + m[2].strip()] = v; v += 1
    return r
MON, ITEM, EVENT, TOGGLE, MOVE = map(consts, ('pokemon_constants', 'item_constants', 'event_constants', 'toggle_constants', 'move_constants'))

SPARE = dict(gg=0xde27, gb=0xdf11) # a free byte: how much the random numbers grow; 0 = always the same number
BE = lambda v: (v >> 8, v & 255); LE = lambda v: (v & 255, v >> 8)

def steprom(kind):
    """the test ROM of check_maps, with the step of the random numbers in RAM"""
    f, *_ = testrom(kind); rom = bytearray(f.read_bytes()); b, a = SYMS[kind]['Random_']; o = b*0x4000+a-0x4000
    w = lambda n: bytes(LE(SYMS[kind][n][1] if isinstance(n, str) else n)); gg = kind == 'gg'
    code = b'\x21'+w(SEED[kind])+(b'\x3a' if gg else b'\xfa')+w(SPARE[kind])+b'\x86\x77'
    code += b'\x32'+w('hRandomAdd')+b'\x32'+w('hRandomSub') if gg else bytes((0xe0, w('hRandomAdd')[0], 0xe0, w('hRandomSub')[0]))
    rom[o:o+len(code)+1] = code+b'\xc9'; f = f.with_name('story'+f.suffix)
    if not f.exists() or f.read_bytes() != rom: f.write_bytes(rom)
    return f

SYMS = {k: {l.split(' ')[1]: (int(l[:2], 16), int(l[3:7], 16)) for l in p.read_text().split('\n') if re.match(r'\w\w:\w{4} \S+$', l)}
    for k, p in dict(gb=REF/f'poke{GAME}.sym', gg=OUT/f'poke{GAME}.sym').items()}

class Story(Tester):
    """the main loop can be parked at its hook; any routine or text can be started from there"""
    def __init__(self, kind):
        t = Tester(kind); s = t.state(); self.late = []; self.out = []; self.scenes = []; self.where = ''; self.tries = {}; self.fights = 0
        Player.__init__(self, kind, steprom(kind)); self.stub, self.old = t.stub, t.old; self.run(5); self.load(s)
        self.dice(0); self.poke('wPlayerID', 0x12, 0x34); self.start = self.state()
        # RAM by label: (name, address, size) of what both games have
        def sizes(s):
            a = sorted({v for k, (_, v) in s.items() if 0xc000 <= v < 0xe000 and k[0] == 'w'}); n = dict(zip(a, a[1:]))
            return {k: (v, n.get(v, v+1)-v) for k, (_, v) in s.items() if v in n and re.match(r'w\w+$', k)}
        gb, gg = (sizes(SYMS[k]) for k in ('gb', 'gg')); me = gb if kind == 'gb' else gg
        one = {gb[k][0]: k for k in reversed(gb) if k in gg} # one name per place
        self.labels = [(k, me[k][0], min(gb[k][1], gg[k][1])) for k in one.values()]
    def dice(self, step, seed=179): self.poke(SPARE[self.kind], step); self.poke(SEED[self.kind], seed)
    def log(self, label, pages=()):
        r = self.ram(); self.out.append((label, pages, zlib.compress(b''.join(r[a-0xc000:a-0xc000+n] for _, a, n in self.labels), 1)))
    def note(self, label, *data): self.out.append((label, repr(data), b''))
    def field(self, name, n): v = self.peek(name, n+1); return v[:n].hex()
    def name(self): return self.peek('wNameBuffer', 13).split(b'\x50')[0].hex()
    def flag(self, array, n, on=True):
        a = self.addr(array)+n//8; v = self.peek(a); self.poke(a, v | 1 << n%8 if on else v & ~(1 << n%8))
    def events(self, *names, on=True):
        for n in names: self.flag('wEventFlags', EVENT[n], on)

    # the hook: the first call of the main loop goes to `stub`, which leads to the original routine or to a loop that counts its turns
    def park(self): s = self.stub; f = s+7; self.poke(f, 0); self.poke(s, 0x21, *LE(f), 0x34, 0x18, 0xfa)
    def parked(self): return self.peek(self.stub+7) != 0
    def free(self): self.poke(self.stub, 0xc3, *self.old)
    def hold(self):
        self.park()
        for _ in range(400):
            self.run(1)
            if self.parked(): return
        raise AssertionError('the main loop does not come back')
    def leave(self, name, then, park, hram, r, tail=()):
        """from hold() to a routine, through code in RAM; that code first gives the stub back. The HRAM of the original can only be written by its own code"""
        pad = self.addr('wBoxMonNicks'); bank, addr = self.sym[name]; st = 0x32 if self.kind == 'gg' else 0xea; c = [0xe1] if then == 0xc3 else []
        for i, v in enumerate((0x21, *LE(self.stub+7)) if park else (0xc3, *self.old)): c += [0x3e, v, st, *LE(self.stub+i)]
        c += [0x3e, 0, st, *LE(self.stub+7)]
        if bank: c += [0x3e, bank, st, *LE(self.addr('hLoadedROMBank')), st, *((0xfe, 0xff) if self.kind == 'gg' else (0, 0x20))]
        for k, v in {'hRandomAdd': 179, 'hRandomSub': 179, **hram}.items(): c += [0x3e, v, st, *LE(self.addr(k))]
        for op, k in ((1, 'bc'), (0x11, 'de'), (0x21, 'hl')): c += [op, *LE(r.get(k, 0))]
        c += [0x3e, r.get('a', 0), then, *LE(addr), *tail]; assert len(c) < 150; self.poke(pad, *c); self.poke(self.stub, 0xc3, *LE(pad)); self.run(1)
    def go(self, name, park=False, call=False, hram={}, **r):
        """starts a routine that ends in the main loop, or one that returns (call)"""
        self.leave(name, 0xcd if call else 0xc3, park or call, hram, r, (0xc3, *LE(self.stub)))
    def calls(self, name, hram={}, grab=None, n=1, limit=600, **r):
        """runs a routine: registers and flags, or n bytes of HRAM"""
        out = self.addr('wBoxMonNicks')+160; ld, st = (0x3a, 0x32) if self.kind == 'gg' else (0xfa, 0xea)
        c = [0xe5, 0xd5, 0xc5, 0xf5, 0x21, *LE(out)] + [0xd1, 0x73, 0x23, 0x72, 0x23]*4 # push all, pop de, store
        for i in range(n if grab else 0): c += [ld, *LE(self.addr(grab)+i), st, *LE(out+8+i)]
        self.leave(name, 0xcd, True, hram, r, (*c, 0xc3, *LE(self.stub)))
        for _ in range(limit):
            if self.parked(): break
            self.run(1)
        else: raise AssertionError(name+' does not return')
        v = self.peek(out, 8+n); cy, z = (1, 0x40) if self.kind == 'gg' else (0x10, 0x80)
        return v[8:] if grab else dict(a=v[1], carry=bool(v[0] & cy), zero=bool(v[0] & z), bc=v[3]*256+v[2], de=v[5]*256+v[4], hl=v[7]*256+v[6])

    def enter(self, n, w, x, y):
        """Tester.warp, from hold(), without waiting for the map to be quiet"""
        ptr = self.addr('wOverworldMap')+7+w+(w+6)*(y >> 1)+(x >> 1); self.poke('wLastMap', 0); self.poke('wCurMap', n); self.poke('wCurrentTileBlockMapViewPointer', *LE(ptr))
        for k, v in dict(wYCoord=y, wXCoord=x, wYBlockCoord=y & 1, wXBlockCoord=x & 1, wDestinationWarpID=0xff).items(): self.poke(k, v)
        self.go('EnterMap')
    def examine(self, label, n, w, x, y, facing, keys='?'):
        """looks at what is before the player"""
        self.where = label; self.tries = {}; self.enter(n, w, x, y); r, ok = self.follow('b')
        if ok: self.poke('wSpritePlayerStateData1FacingDirection', facing); self.free(); self.run(3); self.run(4, ['a']); self.run(4); q, ok = self.follow(keys, 1500); r += q
        self.log(label+('' if ok else ' (no end)'), r)
    # texts
    def fighting(self): return self.peek(self.addr('wTileMap')+14*20+10, 5) == bytes((0x85, 0x88, 0x86, 0x87, 0x93)) # FIGHT
    def screen(self): return self.peek('wTileMap', 360).translate(BLINK)
    def pages(self, keys='a', limit=3000, done=None, still=8, r=None):
        """presses the next key whenever text and picture stand still (the last one again and again); (tile maps and pictures seen, did it end).
        `?`: a key that depends only on what is on the screen and on how often it was there"""
        r = [] if r is None else r; n = same = old = 0; last = pic = None; tries = self.tries; keys = keys.split(); done = done or self.parked
        while n < limit:
            self.run(1); n += 1
            if done(): return r, True
            t = self.screen(); old = old+1 if t == last else 0; same = same+1 if t == last and self.pic[0] == pic else 0; last = t; pic = self.pic[0]
            if same >= still or old >= 5*still:
                if not r or r[-1][0] != t: r.append((t, zlib.compress(self.gray(), 1)))
                k = keys[min(len(r)+n//200, len(keys)-1)]; m = line(t)
                if k == '?': tries[m] = c = tries.get(m, -1)+1; k = ('a', 'b', 'a', 'down', 'up', 'a', 'b')[(zlib.crc32(m.encode())+c)%7 if m else 1]
                self.run(4, [k]); self.run(4); n += 8; same = old = 0; last = None
        return r, False
    def calm(self):
        """nothing is going on in the map"""
        return not (self.peek('wJoyIgnore') or self.peek('wStatusFlags5') & 0xa1 or self.peek('wWalkCounter') or self.peek('wIsInBattle') or self.peek('wCurOpponent')
            or self.peek('wFontLoaded') & 1 or self.peek('wMiscFlags') & 1 or self.peek('wSimulatedJoypadStatesIndex') or self.peek('wStatusFlags6') & 0x18)
    def follow(self, keys='a', limit=6000, quiet=60, win=True):
        """lets the scripts of the map run until nothing happens any more; battles are won"""
        r = []; still = dead = self.fights = 0; pic = None; self.free(); f = self.frame
        while self.frame-f < limit and dead < 400:
            self.run(1); still = still+1 if self.calm() else 0; dead = dead+1 if self.pic[0] == pic and not still else 0; pic = self.pic[0]
            if still >= quiet:
                try: self.hold(); return r, True
                except AssertionError: return r, False
            if self.peek('wIsInBattle') and win: self.win(r, limit-self.frame+f); still = 0
            elif self.peek('wFontLoaded') & 1: self.pages(keys, 60, r=r, done=lambda: not self.peek('wFontLoaded') & 1 or self.peek('wIsInBattle'))
        return r, False
    def win(self, r, limit=6000):
        """from the start of a battle to its end; the mons after the first one are already beaten"""
        f = self.frame; self.pages('a', 2500, self.fighting, r=r); self.run(4); self.fights += 1; self.log(f'{self.where} battle {self.fights}') if self.fighting() else None
        self.dice(0xb5, 1); self.poke('wBattleMonHP', 3, 0xe7, *self.peek('wBattleMonHP', 2)[2:]); self.poke('wBattleMonMaxHP', 3, 0xe7); self.poke('wBattleMonSpeed', 3, 0xe7)
        while self.peek('wIsInBattle') and self.frame-f < limit:
            if self.fighting():
                for i in range(6):
                    if i != self.peek('wEnemyMonPartyPos') and self.peek('wIsInBattle') == 2: self.poke(self.addr('wEnemyMon1HP')+44*i, 0, 0)
                self.poke('wEnemyMonHP', 0, 1)
            self.pages('a', 60, lambda: not self.peek('wIsInBattle'), r=r)
        self.dice(0)

BLINK = bytes({0xee: 0x7f, 0xec: 0x7f}.get(i, i) for i in range(256)) # arrows
TALK = 'OverworldLoopLessDelay.displayDialogue'
def quick(t): t.poke('wOptions', 0x81); t.poke('wStatusFlags5', t.peek('wStatusFlags5') | 0x40) # no animations, no waiting for letters
def fresh(t): t.party((0x54, 50, (57, 85, 45))); t.poke('wRivalStarter', 1); t.poke('wPlayerStarter', 0x54); t.poke(t.addr('wPartyMon1')+14, 1, 0xe8, 0x48); quick(t) # Pikachu with Surf
def full(t):
    rich(t); quick(t); t.poke('wRivalStarter', 2); t.poke('wPlayerStarter', 0x54); t.poke('wEventFlags', *[0xff]*320); t.events('EVENT_IN_SAFARI_ZONE', on=False)
    t.poke('wNumBagItems', 20, *(v for i in range(20) for v in (i+0x20, 5)), 0xff)

def texts(t, setup, keys, only=''):
    """every text pointer of every map; trainers up to the menu of the battle"""
    n = {}
    for p in (REF/'scripts').glob('*.asm'):
        for m in re.finditer(r'^(\w+)_TextPointers:+\n((?:\t.*\n|\n(?=\t(?:dw|def_t))|;.*\n)*)', p.read_text(), re.M): n[m[1]] = len(re.findall(r'^\tdw(?:_const)?\s', m[2], re.M))
    setup(t); t.hold(); s = t.state()
    for name, i, w, ps in maps(only):
        t.load(s)
        try: t.warp(i, w, *ps[-1]); t.hold()
        except AssertionError as e: t.note(f'{name}: {e}'); continue
        m = t.state()
        for k in range(1, n.get(name, 0)+1):
            t.load(m); t.tries = {}; t.go(TALK, True, hram=dict(hTextID=k)); r, ok = t.pages(keys, done=lambda: t.parked() or t.fighting()); t.log(f'{name} text {k}' + ('' if ok else ' (no end)'), r)

AFTER_BALLS = 'EVENT_PALLET_AFTER_GETTING_POKEBALLS_2' # Oak's lab has other texts then, with other numbers: not with random events
def talk(t, seed):
    """the texts again, by a player who has some of everything, with keys that depend on the pages"""
    def setup(t): (full if seed % 2 else fresh)(t); t.poke('wEventFlags', *(random.Random(seed*1000+i).getrandbits(8) for i in range(320))); t.events('EVENT_IN_SAFARI_ZONE', AFTER_BALLS, on=False); t.poke('wPlayerCoins', 0x12, 0x34); t.poke('wPlayerMoney', 0x45, 0x67, 0x89)
    texts(t, setup, '?', os.environ.get('MAP', ''))

def scripts(t, setup, seed):
    """the script of every map with the player on every square, and every step of it; where something happens, the scene is played.
    seed: which events have happened (0 none, 1 all, others at random)"""
    ev = [0]*320 if not seed else [0xff]*320 if seed == 1 else [random.Random(seed*1000+i).getrandbits(8) for i in range(320)]
    names = {}; sizes = {m[0]: (int(m[1]), int(m[2])) for m in re.findall(r'^\tmap_const (\w+),\s*(\d+),\s*(\d+)', (REF/'constants/map_constants.asm').read_text(), re.M)}
    for f in (REF/'data/maps/headers').glob('*.asm'): m = re.search(r'map_header (\w+), (\w+)', f.read_text()); names[m[1]] = sizes[m[2]]
    logic = [(a-0xc000, a-0xc000+n) for k, a, n in t.labels if not SKIP.match(k) and k not in ('wYCoord', 'wXCoord')]
    look = lambda: (lambda r: b''.join([r[a:b] for a, b in logic]))(t.ram())
    setup(t); t.hold(); s = t.state()
    for name, i, w, ps in maps(os.environ.get('MAP', '')):
        t.load(s)
        try: t.warp(i, w, *ps[-1]); t.hold()
        except AssertionError as e: t.note(f'{name}: {e}'); continue
        f = REF/f'scripts/{name}.asm'; f = f.read_text() if f.exists() else ''; var = re.search(r'ld a, \[(w\w+CurScript)\]', f); steps = len(re.findall(r'^\tdw_const', f.split('_ScriptPointers:')[1].split('TextPointers:')[0], re.M)) if '_ScriptPointers:' in f and var else 1
        t.poke('wEventFlags', *ev); t.events('EVENT_IN_SAFARI_ZONE', *[AFTER_BALLS][:seed > 1], on=False); seen = {}
        try: t.calls('RunMapScript', limit=1200); m = t.state(); base = look()
        except AssertionError: t.note(f'{name} goes on'); t.scenes.append((name, i, w, None, 0, *ps[-1])); continue # a text
        cells = [(k, *ps[-1]) for k in range(1, steps)] + [(0, x, y) for y in range(2*names[name][1]) for x in range(2*names[name][0])]
        for k, x, y in cells:
            t.poke('wYCoord', y); t.poke('wXCoord', x)
            if k: t.poke(var[1], k)
            try: t.calls('RunMapScript', limit=4); r = look()
            except AssertionError: r = None
            if r == base: continue
            t.load(m); r = r and tuple((j, r[j]) for j in range(len(r)) if r[j] != base[j]); seen.setdefault((k, r), []).append((x, y))
        for (k, r), v in seen.items():
            at = {}; o = 0
            for l, _, n in t.labels:
                if SKIP.match(l) or l in ('wYCoord', 'wXCoord'): continue
                at.update({j: l for j in range(o, o+n)}); o += n
            t.note(f'{name} step {k} at {v[0]}', v, [(at[j], b) for j, b in r] if r else 'goes on')
        t.scenes += [(name, i, w, var and var[1], k, *v[0]) for k, r in seen for v in [seen[k, r]]]
    t.note('scenes', len(t.scenes))
    for name, i, w, var, k, x, y in t.scenes:
        t.load(s); t.tries = {}; t.where = f'{name} scene {k} at {x},{y}'; t.poke('wEventFlags', *ev); t.events('EVENT_IN_SAFARI_ZONE', *[AFTER_BALLS][:seed > 1], on=False)
        if var: t.poke(var, k)
        t.enter(i, w, x, y); r, ok = t.follow('b b b b b a'); t.log(t.where + ('' if ok else ' (no end)'), r)

DIRS = dict(DOWN=(0, 0, 1), UP=(4, 0, -1), LEFT=(8, -1, 0), RIGHT=(12, 1, 0)) # facing, dx, dy
def objects(name): return (REF/f'data/maps/objects/{name}.asm').read_text()
def script(name): f = REF/f'scripts/{name}.asm'; return f.read_text() if f.exists() else ''

def trainers(t):
    """every trainer sees the player from as far as he can, comes, fights and loses"""
    fresh(t); t.hold(); s = t.state()
    for name, i, w, ps in maps(os.environ.get('MAP', '')):
        sight = [int(x) for x in re.findall(r'^\ttrainer \w+, (\d+),', script(name), re.M)]
        men = [(k, int(o[0]), int(o[1]), o[2], o[3]) for k, o in enumerate(re.findall(r'^\tobject_event\s+(\d+),\s*(\d+),\s*\w+,\s*\w+,\s*(\w+),\s*(.*)', objects(name), re.M), 1) if 'OPP_' in o[3]]
        for (k, x, y, d, who), n in zip(men, [0]*(len(men)-len(sight))+sight):
            t.load(s); t.where = f'{name} {k} {who.split(",", 1)[1].strip()}'; f, dx, dy = DIRS.get(d, (0, 0, 0)); r = []; x += dx*n; y += dy*n
            if n and dx+dy and x >= 0 and y >= 0: t.enter(i, w, x, y); r, ok = t.follow('b')
            seen = any(l.startswith(t.where) for l, *_ in t.out)
            if not seen:
                t.load(s); t.enter(i, w, *ps[-1]); r, ok = t.follow('b', win=False)
                if ok: t.go(TALK, hram=dict(hTextID=k)); q, ok = t.follow('b'); r += q
            t.log(t.where + (' seen' if seen else ' spoken to') + ('' if ok else ' (no end)'), r)

def hidden(t):
    """what is on the walls and on the ground, the items one cannot see, the doors of Silph Co"""
    src = (REF/'data/events/hidden_events.asm').read_text(); names = {}
    for f in (REF/'data/maps/headers').glob('*.asm'): m = re.search(r'map_header (\w+), (\w+)', f.read_text()); names[m[2]] = m[1]
    where = {m[0]: m for m in maps(os.environ.get('MAP', ''))}
    for full_ in (0, 1):
        t.load(t.start); (full if full_ else fresh)(t); t.hold()
        if not full_: t.poke('wNumBagItems', 3, ITEM['COIN_CASE'], 1, ITEM['ITEMFINDER'], 1, ITEM['CARD_KEY'], 1, 0xff); t.poke('wPlayerCoins', 1, 0x20)
        s = t.state()
        for c, body in re.findall(r'^\thidden_events_for (\w+)\n(.*?)\tdb -1', src, re.M | re.S):
            if names.get(c) not in where: continue
            name, i, w, _ = where[names[c]]
            for x, y, what, arg in re.findall(r'^\thidden_(?:event|text_predef)\s+(\d+),\s*(\d+),\s*(\w+),\s*(.*?)\s*(?:;.*)?$', body, re.M):
                f, dx, dy = DIRS.get(arg.split('_')[-1], DIRS['UP']); t.load(s); at = int(x)-dx, int(y)-dy
                if min(at) < 0: at = int(x)+dx, int(y)+dy; f ^= 4
                t.examine(f'{name} {x},{y} {what} {arg}'+' again'*full_, i, w, *at, f, ('a a b' if 'PC' in what else 'a '*15+'b') if full_ else '?')
        if full_: continue
        for name, i, w, _ in where.values():
            for bx, by in re.findall(r'dbmapcoord\s+(\d+),\s*(\d+)', ''.join(re.findall(r'^\.?\w*GateCoords:\n(?:\tdb.*\n)+', script(name), re.M))) if name.startswith('SilphCo') else ():
                for d, dx, dy in (('UP', 0, 2), ('DOWN', 0, -1), ('LEFT', 2, 0), ('RIGHT', -1, 0)):
                    t.load(s); t.examine(f'{name} door {bx},{by} {d}', i, w, 2*int(bx)+dx, 2*int(by)+dy, DIRS[d][0])

def mons(t):
    """evolutions, moves learned with the levels, the Pokedex, the nests, trades"""
    p = t.poke; fresh(t); t.warp(*BEDROOM); t.hold(); s = t.state(); one = t.addr('wPartyMon1')
    src = (REF/'data/pokemon/evos_moves.asm').read_text(); order = re.findall(r'^\tdw (\w+)EvosMoves', src, re.M); body = dict(re.findall(r'^(\w+)EvosMoves:\n((?:[^\n]*\n)*?)(?=^\w|\Z)', src, re.M))
    def shown(label, name, keys='a', **r): t.go(name, call=True, **r); q, ok = t.pages(keys, 6000); t.log(label+('' if ok else ' (no end)'), q[:-1] if 'evolves' in label else q) # (the tiles of the map are gone then)
    for m, n in enumerate(order, 1):
        evo, learn = re.split(r'^\tdb 0', body[n], flags=re.M)[:2]
        for kind, *a in re.findall(r'^\tdb EVOLVE_(\w+), (\w+), (\w+)(?:, (\w+))?', evo, re.M):
            for keys in ('a', 'b') if kind == 'LEVEL' and m < 40 else ('a',): # b: no evolution
                t.load(s); lv = int(a[0]) if kind == 'LEVEL' else 40; t.party((m, lv, (33, 45))); p(one+14, *(lv**3).to_bytes(3, 'big')); what = f'{n} evolves {kind} {" ".join(a)} {keys}'
                if kind == 'ITEM': p('wCurItem', ITEM[a[0]]); p('wNumBagItems', 1, ITEM[a[0]], 2, 0xff); p('wWhichPokemon', 0); shown(what, 'UseItem', keys)
                else: p('wLinkState', 0x32 if kind == 'TRADE' else 0); p('wCanEvolveFlags', 1); shown(what, 'EvolutionAfterBattle', keys)
        for lv, v in re.findall(r'^\tdb (\d+), (\w+)', learn, re.M):
            t.load(s); t.party((m, int(lv), (150, 0) if int(lv) % 2 else (150, 1, 2, 3))); p('wPokedexNum', m); p('wCurEnemyLevel', int(lv)); p('wMonDataLocation', 0); p('wWhichPokemon', 0); shown(f'{n} learns {v} at {lv}', 'LearnMoveFromLevelUp', '?')
    for m in range(1, 191):
        t.load(s); p('wPokedexNum', m); t.calls('IndexToPokedex')
        if not t.peek('wPokedexNum'): continue
        for own in (1, 0)[:1+(m % 10 == 0)]: t.load(s); p('wPokedexSeen', *[0xff]*19); p('wPokedexOwned', *[0xff*own]*19); p('wPokedexNum', m); shown(f'Pokedex {m}'+' only seen'*(1-own), 'ShowPokedexData')
        p('wPokedexNum', m); p('wCurPartySpecies', m); shown(f'nest of {m}', 'LoadTownMap_Nest')
    for i, (give, _) in enumerate(re.findall(r'^\tnpctrade (\w+),\s*(\w+)', (REF/'data/events/trades.asm').read_text(), re.M)):
        t.load(s); t.party((MON[give], 20+i, (33, 45)), (0x54, 5, (84,))); p('wWhichTrade', i); shown(f'trade {i}', 'DoInGameTradeDialogue')

def items(t):
    """every item used in the field, by a party that needs it, in four places"""
    p = t.poke; fresh(t); t.party((MON['MEW'], 50, (33, 45, 15, 57)), (MON['PIKACHU'], 20, (84, 45)), (MON['DRATINI'], 60, (35,))); one = t.addr('wPartyMon1')
    p(one+1, 0, 9, 50, 0x08); p(one+14, 1, 0xe8, 0x48); p(one+29, 1, 0, 0x45); p(one+44+1, 0, 0); p(one+88+4, 3); p('wObtainedBadges', 0xff); p('wPlayerCoins', 1, 0x23); p('wTownVisitedFlag', 0xff, 7); t.hold(); s = t.state()
    for name, x, y, f in (('PalletTown', 4, 13, 0), ('MtMoonB1F', 5, 5, 0), ('BikeShop', 3, 5, 4), ('Route12', 10, 63, 0)):
        _, i, w, _ = next(m for m in maps(name) if m[0] == name)
        for n, k in ITEM.items():
            if k in (0,) or n.startswith('FLOOR') or name != 'PalletTown' and k > 98 or k > 250: continue
            for keys in ('a', '?'):
                t.load(s); t.enter(i, w, x, y); t.follow('b'); p('wSpritePlayerStateData1FacingDirection', f); p('wNumBagItems', 1, k, 3, 0xff); p('wCurItem', k); p('wWhichPokemon', 0); t.tries = {}; t.where = f'{n} in {name} {keys}'
                t.go('UseItem', call=True); q, ok = t.pages(keys, 1500); t.log(t.where+('' if ok else ' (no end)'), q)
                if ok and k < 98 and keys == 'a': q, ok = t.follow('b', 1500); t.log(t.where+', then'+('' if ok else ' (no end)'), q)

def tiles(name):
    """(x, y) -> the tile under the feet, or None"""
    c, ts = re.search(r'map_header \w+, (\w+), (\w+)', (REF/f'data/maps/headers/{name}.asm').read_text()).groups()
    w = int(re.search(rf'^\tmap_const {c},\s*(\d+)', (REF/'constants/map_constants.asm').read_text(), re.M)[1]); ts = {'MART': 'pokecenter', 'DOJO': 'gym', 'FOREST_GATE': 'gate', 'MUSEUM': 'gate', 'REDS_HOUSE_1': 'reds_house', 'REDS_HOUSE_2': 'reds_house'}.get(ts, ts.lower())
    m = (REF/f'maps/{name}.blk').read_bytes(); b = (REF/f'gfx/blocksets/{ts}.bst').read_bytes()
    return ts, w*2, len(m)//w*2, lambda x, y: b[m[(y >> 1)*w+(x >> 1)]*16+(y & 1)*8+4+(x & 1)*2] if 0 <= x < 2*w and 0 <= y < len(m)//w*2 else None

def field(t):
    """trees, water, boulders, holes and switches, the moves used outside of battles, the Safari Zone, the bicycle"""
    p = t.poke; fresh(t); p('wObtainedBadges', 0xff); p('wTownVisitedFlag', 0xff, 7); t.hold(); s = t.state(); where = {m[0]: m for m in maps(os.environ.get('MAP', ''))}
    def face(name, x, y, f): t.load(s); _, n, w, _ = where[name]; t.enter(n, w, x, y); t.follow('b'); p('wSpritePlayerStateData1FacingDirection', f)
    def tap(*keys, wait=50):
        for k in keys: t.run(4, [k]); t.run(wait)
    def move(label, name, x, y, f, m, keys=(), mon='PIKACHU', then=()):
        if name not in where: return
        face(name, x, y, f); t.party((MON[mon], 50, (MOVE[m],)), (MON['PIKACHU'], 20, (84,))); p(t.addr('wPartyMon1')+44+1, 0, 5); t.free(); t.run(3); tap('start', 'a', 'a', 'a', *keys); q, ok = t.follow('b', 4000)
        for k in then: t.free(); t.run(12, [k]); r, ok = t.follow('b', 4000); q += r
        t.log(label+('' if ok else ' (no end)'), q)
    for name in where:
        try: ts, w, h, at = tiles(name)
        except FileNotFoundError: continue
        tree = {'overworld': 0x3d, 'gym': 0x50}.get(ts)
        for x, y in [(x, y) for y in range(h) for x in range(w) if tree and at(x, y) == tree]:
            for d, (f, dx, dy) in DIRS.items():
                if at(x-dx, y-dy) not in (None, tree): move(f'{name} CUT {x},{y} {d}', name, x-dx, y-dy, f, 'CUT', then=(d.lower(),)); break
        men = re.findall(r'^\tobject_event\s+(\d+),\s*(\d+),\s*(\w+)', objects(name), re.M); rocks = [(i, int(x), int(y)) for i, (x, y, k) in enumerate(men, 1) if k == 'SPRITE_BOULDER']
        goals = [(int(x), int(y)) for b in re.findall(r'^\.?\w*(?:Hole|Switch|Boulder)\w*Coords:\n((?:\tdbmapcoord.*\n)+)', script(name), re.M) for x, y in re.findall(r'(\d+),\s*(\d+)', b)] if rocks else []
        for i, x, y in rocks:
            for d, (f, dx, dy) in DIRS.items():
                for gx, gy in (None, None), *goals:
                    X, Y = (x-dx, y-dy) if gx is None else (gx-2*dx, gy-2*dy)
                    if at(X, Y) is None: continue
                    face(name, X, Y, f)
                    if gx is not None: p(t.addr('wSpriteStateData2')+16*i+4, gy-dy+4, gx-dx+4); p(t.addr('wSpriteStateData1')+16*i+1, 0)
                    p('wStatusFlags1', t.peek('wStatusFlags1') | 1); t.free(); t.run(12); t.run(70, [d.lower()]); q, ok = t.follow('b', 1500); t.log(f'{name} boulder {i} {d}'+(f' to {gx},{gy}' if gx is not None else '')+('' if ok else ' (no end)'), q)
    for name, x, y, d in (('PalletTown', 5, 13, 'DOWN'), ('VermilionCity', 18, 20, 'DOWN'), ('CeruleanCave1F', 24, 17, 'LEFT'), ('Route20', 40, 9, 'DOWN'), ('FuchsiaGym', 4, 4, 'UP'), ('Route16', 10, 10, 'DOWN')):
        move(f'{name} SURF', name, x, y, DIRS[d][0], 'SURF', mon='PIKACHU', then=(d.lower(), 'up', 'up', 'up')); move(f'{name} SURF on LAPRAS', name, x, y, DIRS[d][0], 'SURF', mon='LAPRAS', then=(d.lower(), 'up', 'up', 'up'))
        for rod in ('OLD_ROD', 'GOOD_ROD', 'SUPER_ROD') if name in where else ():
            for v in (0, 1, 2, 3):
                face(name, x, y, DIRS[d][0]); p('wCurItem', ITEM[rod]); p('wNumBagItems', 1, ITEM[rod], 1, 0xff); t.dice(0, 176+v); t.where = f'{name} {rod} {v}'; t.go('UseItem', call=True); q, ok = t.pages('b', 1500); r, ok = t.follow('b'); t.log(t.where+('' if ok else ' (no end)'), q+r)
    for i in range(11): move(f'FLY {i}', 'PalletTown', 5, 8, 0, 'FLY', ('up',)*i+('a',), 'PIDGEOT')
    move('FLY from inside', 'CeruleanPokecenter', 3, 5, 0, 'FLY'); move('FLASH', 'RockTunnel1F', 15, 5, 0, 'FLASH'); move('FLASH in the light', 'PalletTown', 5, 8, 0, 'FLASH')
    for m, x, y in (('MtMoonB1F', 5, 5), ('PalletTown', 5, 8), ('PokemonTower5F', 5, 9)):
        for v in ('DIG', 'TELEPORT', 'STRENGTH', 'CUT', 'SURF'): move(f'{v} in {m}', m, x, y, 0, v)
    move('SOFTBOILED', 'PalletTown', 5, 8, 0, 'SOFTBOILED', ('down', 'a'), 'CHANSEY'); move('SOFTBOILED on itself', 'PalletTown', 5, 8, 0, 'SOFTBOILED', ('a', 'b', 'b'), 'CHANSEY')
    for name, places in (('SeafoamIslandsB3F', ((15, 5), (15, 9), (18, 7), (10, 10), (20, 17))), ('SeafoamIslandsB4F', ((20, 17), (21, 17), (20, 16), (4, 14), (5, 14), (6, 14), (10, 12)))): # the currents
        for (x, y), on in ((p, on) for p in places for on in (0, 1) if name in where):
            t.load(s); _, n, w, _ = where[name]; p('wWalkBikeSurfState', 2); t.events(*(f'EVENT_SEAFOAM{k}_BOULDER{b}_DOWN_HOLE' for k in (3, 4) for b in (1, 2)), on=on); t.enter(n, w, x, y); q, ok = t.follow('b'); t.log(f'{name} surfing at {x},{y}'+' with the boulders'*on+('' if ok else ' (no end)'), q)
            if ok: t.free(); t.run(30, ['down']); q, ok = t.follow('b'); t.log(f'{name} surfing at {x},{y}'+' with the boulders'*on+', down'+('' if ok else ' (no end)'), q)
    if 'SafariZoneCenter' in where: # the last steps, the last ball
        for steps in (1, 3):
            face('SafariZoneCenter', 15, 20, 0); t.events('EVENT_IN_SAFARI_ZONE'); p('wSafariSteps', 0, steps); p('wNumSafariBalls', 7); t.free(); t.run(80, ['up']); q, ok = t.follow('b'); t.log(f'Safari Zone, {steps} steps left'+('' if ok else ' (no end)'), q)

TILESETS = [n.lower() for n in re.findall(r'^\tconst (\w+)', (REF/'constants/tileset_constants.asm').read_text(), re.M)]
FLOOR = {}
def floor(k):
    """the blocks of a tileset, the tiles one can walk on"""
    if k not in FLOOR:
        n = TILESETS[k]; f = {'mart': 'pokecenter', 'dojo': 'gym', 'forest_gate': 'gate', 'museum': 'gate', 'reds_house_1': 'reds_house', 'reds_house_2': 'reds_house'}.get(n, n)
        src = (REF/'data/tilesets/collision_tile_ids.asm').read_text(); m = re.search(rf'^{n.replace("_", "")}_Coll::\n(?:\w+::\n)*\tcoll_tiles (.*)', src, re.M | re.I)
        FLOOR[k] = (REF/f'gfx/blocksets/{f}.bst').read_bytes(), {int(v[1:], 16) for v in m[1].split(', ')}
    return FLOOR[k]
def step(t, d, tries=60):
    p = t.pos()
    for _ in range(tries):
        t.run(1, [d])
        if t.pos() != p: break
    while t.peek('wWalkCounter'): t.run(1)
    return t.pos() != p
def walk(t, x, y):
    """to a place of the map, around what is in the way"""
    shut = set(); m = t.pos()[2]
    for _ in range(300):
        px, py, n = t.pos()
        if (px, py) == (x, y) or n != m or t.peek('wIsInBattle'): return
        w, h = t.peek('wCurMapWidth'), t.peek('wCurMapHeight'); o = t.peek('wOverworldMap', (w+6)*(h+6)); bst, ok = floor(t.peek('wCurMapTileset')); a, b = t.peek('wSpriteStateData1', 240), t.peek('wSpriteStateData2', 240)
        men = {(b[i+5]-4, b[i+4]-4) for i in range(16, 240, 16) if a[i] and not (a[i+2] == 255 and abs(b[i+5]-4-px) < 5 and abs(b[i+4]-4-py) < 5)}
        free = lambda x, y: 0 <= x < 2*w and 0 <= y < 2*h and (x, y) not in men and (x, y) not in shut and bst[o[(w+6)*(y//2+3)+3+x//2]*16+(y & 1)*8+4+(x & 1)*2] in ok
        way = {(px, py): None}; todo = [(px, py)]
        for c in todo:
            for f, dx, dy in DIRS.values():
                q = c[0]+dx, c[1]+dy
                if q not in way and (free(*q) or q == (x, y)): way[q] = c; todo.append(q)
        if (x, y) not in way: t.note(f'no way to {x},{y} from {px},{py}'); return
        q = (x, y)
        while way[q] != (px, py): q = way[q]
        if not step(t, next(k.lower() for k, (_, dx, dy) in DIRS.items() if (px+dx, py+dy) == q)): shut.add(q)

def journeys(t):
    """longer stories, played with the keys: the League and the credits, the Safari Zone, the first steps of the game..."""
    p = t.poke; where = {m[0]: m for m in maps()}; only = os.environ.get('MAP', '')
    def press(k, limit=600):
        """waits until the page stands still, then presses the key; >TEXT: only if the text is not there"""
        n = same = old = 0; last = pic = None
        while n < limit and same < 12 and old < 60: t.run(1); n += 1; x = t.screen(); old = old+1 if x == last else 0; same = same+1 if x == last and t.pic[0] == pic else 0; last = x; pic = t.pic[0]
        if k[0] == '>' and k[1:].replace('_', ' ') in t.text(): return
        r = (last, zlib.compress(t.gray(), 1)); t.run(4, [k if k[0] != '>' else 'a']); t.run(4); return r
    def at(name, x, y, last='PalletTown'): t.hold(); p('wLastMap', where[last][1]); ptr = 0; t.enter(where[name][1], where[name][2], x, y); p('wLastMap', where[last][1])
    def journey(name, *a):
        try: travel(name, *a)
        except AssertionError as e: t.log(f'{name}: {e} at {t.pos()}')
    def travel(name, setup, *todo):
        """setup, then steps: `x,y` walks there; U3: 3 steps up; `.` and `y`: until nothing happens, with B or A; >TEXT: A until it is there; keys; functions"""
        if only and not re.search(only, name): return
        t.load(s); setup(t); r, ok = t.follow('b'); t.where = name; i = 0; t.log(f'{name} 0'+('' if ok else ' (no end)'), r); t.free(); r = []
        for k in [k for x in todo for k in (x.split() if isinstance(x, str) else [x])]:
            k, n = (k[0], 1) if isinstance(k, tuple) else (k, 1) if callable(k) else (k.split('*')+[1])[:2]
            for _ in range(int(n)):
                if callable(k): k(t)
                elif k in '.y': i += 1; t.where = f'{name} {i}'; q, ok = t.follow('b' if k == '.' else 'a', 14000); t.log(f'{name} {i} at {t.pos()}'+('' if ok else ' (no end)'), r+q); r = []; t.free()
                elif k[0] == '>':
                    for _ in range(25):
                        q = press(k)
                        if not q: break
                        r.append(q)
                    else: t.log(f'{name}: no {k} at {t.pos()}')
                elif ',' in k: walk(t, *map(int, k.split(',')))
                elif re.match(r'[UDLR]\d+$', k):
                    for _ in range(int(k[1:])): step(t, dict(U='up', D='down', L='left', R='right')[k[0]])
                else: r.append(press(k))
        try: t.hold()
        except AssertionError: pass
        t.log(f'{name} at {t.pos()}, end', r)
    bag = lambda *a: p('wNumBagItems', len(a), *(v for i in a for v in ((ITEM[i], 1) if isinstance(i, str) else (ITEM[i[0]], i[1]))), 0xff)
    strong = lambda: t.party((MON['MEWTWO'], 90, (MOVE['PSYCHIC_M'], MOVE['RECOVER'])), (MON['PIKACHU'], 60, (85, 45)))
    t.load(t.start); t.hold(); quick(t); s = t.state()
    def league(t): fresh(t); strong(); p('wObtainedBadges', 0xff); at('IndigoPlateauLobby', 8, 2)
    def again(t):
        """the game starts again after THE END; the hook must be put back. (The port does not save the mons of the enemy)"""
        for i in range(9000):
            t.free(); t.run(1, ['a'] if i % 40 < 3 else ['start'] if i % 40 in (20, 21) else [])
            if 'CONTINUE' in t.text(): break
        else: t.note('no CONTINUE')
        p('wEnemyPartyCount', *[0]*338); t.free(); t.dice(0); r = [press('a')]; t.run(60); r.append(press('a')); t.log('after CONTINUE', r); t.run(200); quick(t)
    journey('league', league, '8,0 . 5,3 up a . 4,0 . 5,3 up a . 4,0 . 5,3 up a . 4,0 . 5,2 . 5,0', '.', again, '.')
    for k, xy in ((1, '29,4'), (1, '29,5'), (2, '29,4'), (2, '29,5')):
        def rival(t): fresh(t); strong(); t.events('EVENT_ROUTE22_RIVAL_WANTS_BATTLE', ('EVENT_1ST_ROUTE22_RIVAL_BATTLE', 'EVENT_2ND_ROUTE22_RIVAL_BATTLE')[k-1]); t.flag('wToggleableObjectFlags', TOGGLE[f'TOGGLE_ROUTE_22_RIVAL_{k}'], False); p('wObtainedBadges', 255*(k-1)); at('Route22', 31, int(xy[3:]))
        journey(f'rival {k} at {xy}', rival, f'{xy} . 27,4 .')

    # shops, prizes, machines
    def ids(name): return re.findall(r'^\tdw_const \w+,\s*TEXT_(\w+)', script(name).split('_TextPointers:')[1], re.M)
    def talk(name, end): k = next(i for i, n in enumerate(ids(name), 1) if n.endswith(end)); return lambda t: (t.hold(), t.go(TALK, hram=dict(hTextID=k)))
    def rich_at(name, x, y, *items, party=None):
        def f(t):
            fresh(t); (t.party(*party) if party else None); p('wPlayerMoney', 0x99, 0x99, 0x99); p('wPlayerCoins', 0x99, 0x90); p('wObtainedBadges', 0xff); t.events('EVENT_OAK_GOT_PARCEL', 'EVENT_GOT_POKEDEX'); bag(*items); p('wViridianMartCurScript', 2); at(name, x, y)
        return f
    for name in sorted(where):
        for n in ids(name) if re.search(r'Mart\w*$|IndigoPlateauLobby', name) and '_TextPointers:' in script(name) else ():
            if 'CLERK' in n and 'QUEST' not in n and 'CAME' not in n: journey(f'shop {name} {n}', rich_at(name, 3, 6, ('POTION', 9), 'BICYCLE', ('RARE_CANDY', 3)), talk(name, n), 'a down*10 up*2 a up up a a b b down a a down a a b b b .')
    for v in (1, 2, 3):
        for i in range(3): journey(f'prize {v} {i}', rich_at('GameCornerPrizeRoom', 4, 6, 'COIN_CASE'), talk('GameCornerPrizeRoom', f'VENDOR_{v}'), '>NO_THANKS'+' down'*i+' a >YES a b b .')
    for i in range(4): journey(f'drink {i}', rich_at('CeladonMartRoof', 12, 4), talk('CeladonMartRoof', 'MACHINE1'), '>CANCEL '+'down '*i+'a a b .', talk('CeladonMartRoof', 'LITTLE_GIRL'), 'y')
    journey('coins', rich_at('GameCorner', 5, 8, 'COIN_CASE'), lambda t: p('wPlayerCoins', 1, 0x23), talk('GameCorner', 'GAMECORNER_CLERK'), 'y')
    # who takes a mon or an item and gives it back
    two = (MON['PIDGEY'], 12, (16,)), (MON['ABRA'], 15, (100,))
    def grown(t): p('wDayCareMonExp', 0, 0x20, 0)
    journey('daycare', rich_at('Daycare', 3, 4, party=two), '2,4 up a >Choose a a y D2 U2 up a y', grown, 'up a . up a y')
    journey('daycare, the only mon', rich_at('Daycare', 3, 4, party=two[:1]), '2,4 up a y')
    def own(t): p(t.addr('wPartyMon1')+12, 0x12, 0x34); p('wPartyMon1OT', *t.peek('wPlayerName', 11))
    for f in (own, lambda t: 0): journey('name rater'+(', a mon of someone else' if f != own else ''), rich_at('NameRatersHouse', 3, 4, party=two), f, talk('NameRatersHouse', 'NAME_RATER'), '>YES a >Choose a', '>YES a >NICKNAME a right a down a start y' if f == own else 'y')
    fossils = 'DOME_FOSSIL', 'HELIX_FOSSIL', 'OLD_AMBER'
    out = lambda name, x, y: lambda t: at(name, x, y, 'CinnabarIsland')
    for i in range(3): journey(f'fossil {i}', rich_at('CinnabarLabFossilRoom', 3, 4, *fossils), talk('CinnabarLabFossilRoom', 'SCIENTIST1'), '>DOME'+' down'*i+' y', talk('CinnabarLabFossilRoom', 'SCIENTIST1'), 'y', out('CinnabarIsland', 6, 10), '.', out('CinnabarLabFossilRoom', 3, 4), '.', talk('CinnabarLabFossilRoom', 'SCIENTIST1'), 'y')
    pc = 'up a >LOG_OFF '
    journey('the PC', rich_at('ViridianPokecenter', 12, 5, party=(*two, two[0], two[1])), '13,4', pc+'a >CHANGE_BOX', # two go to the box, one comes back, one is set free, another box, there too
        'down a a a >CHANGE_BOX a down a a >CHANGE_BOX up a a a >CHANGE_BOX down*2 a a >YES a >CHANGE_BOX down a >YES a', lambda t: t.run(90), 'down*4 a >CHANGE_BOX up*2 a a a >CHANGE_BOX .')
    journey('items in the PC', rich_at('RedsHouse2F', 1, 3, ('POTION', 9), 'BICYCLE', ('RARE_CANDY', 3)), '0,2', pc+'a a a .', pc+'down a a up a .', pc+'down a down a .', pc+'down*2 a a a >YES a .', pc+'down*2 a down a .')
    # gifts, those who stand alone, Oak and his aides
    def ready(name, happy=200, own=0xff, party=two):
        def f(t): rich_at(name, *where[name][3][-1], party=party)(t); p('wPikachuHappiness', happy); p('wBeatGymFlags', 0xff*(happy > 90)); p('wPokedexOwned', *[own]*18, own & 0x7f); p('wPokedexSeen', *[own]*18, own & 0x7f)
        return f
    for name, end in (('CeruleanMelaniesHouse', 'MELANIE'), ('Route24', 'COOLTRAINER_M4'), ('VermilionCity', 'JENNY')):
        for happy, party in ((90, two), (200, two), (200, two*3)): journey(f'gift in {name}, {happy} happy, {len(party)} mons', ready(name, happy, party=party), talk(name, end), 'y', talk(name, end), 'y')
    for name, end in (('CeruleanCaveB1F', 'MEWTWO'), ('SeafoamIslandsB4F', 'ARTICUNO'), ('PowerPlant', 'ZAPDOS'), ('PowerPlant', 'VOLTORB1'), ('PowerPlant', 'ELECTRODE2'), ('VictoryRoad2F', 'MOLTRES')): journey(end, ready(name), talk(name, end), 'y')
    for name in ('Route2Gate', 'Route11Gate2F', 'Route15Gate2F'):
        for own in (0, 0xff): journey(f'aide in {name}, {own}', ready(name, own=own), talk(name, 'OAKS_AIDE'), 'y', talk(name, 'OAKS_AIDE'), 'y')
    for own in (0, 1, 3, 7, 15, 31, 63, 127, 255): journey(f'the opinion of Oak, {own}', ready('ViridianPokecenter', own=own), '13,4 up a >LOG_OFF down*2 a >YES a .')
    journey('the diploma', ready('CeladonMansion3F'), talk('CeladonMansion3F', 'GAME_DESIGNER'), 'y')
    # defeat
    def weak(name, x, y, status=0):
        def f(t): fresh(t); t.party((MON['PIDGEY'], 5, (16,))); p(t.addr('wPartyMon1')+1, 0, 1, 5, status); p('wPlayerMoney', 1, 0x23, 0x45); p('wLastBlackoutMap', where['PewterCity'][1]); at(name, x, y)
        return f
    def lose(t):
        for _ in range(600): t.run(1); t.peek('wIsInBattle') or t.run(1)
        t.dice(0xb5, 1); r, ok = t.pages('a', 5000, lambda: t.peek('wIsInBattle') in (0, 255)); t.dice(0); t.log(t.where+' lost', r)
    def fight(who, lv=5):
        def f(t): t.hold(); p('wCurOpponent', who); p('wCurEnemyLevel', lv); p('wTrainerNo', 1); t.go('OverworldLoopLessDelay'); t.run(120)
        return f
    journey('beaten by a trainer', weak('Route3', 5, 10), fight(247), lose, '.'); journey('beaten in the grass', weak('Route3', 5, 10), fight(MON['PIDGEOT'], 40), lose, '.')
    journey('poisoned', weak('PalletTown', 5, 8, 8), 'R4 L2 .')
    # levels and evolutions after a battle, balls
    def grow(mon, exp, lv, *moves): return lambda t: (fresh(t), t.party((MON[mon], lv, moves), *two), p(t.addr('wPartyMon1')+14, *exp.to_bytes(3, 'big')), p('wObtainedBadges', 0xff), at('Route3', 5, 10))
    for mon, exp, lv, *moves in (('CATERPIE', 342, 6, 33, 81), ('EKANS', 22**3-1, 21, 35, 43, 40, 44), ('CHARMANDER', 2534, 15, 10, 45, 52, 1), ('PIDGEY', 5004, 18, 16, 28, 98, 18)): journey(f'{mon} grows', grow(mon, exp, lv, *moves), fight(MON['METAPOD'], 40), 'y')
    for n, box in ((1, 0), (6, 3), (6, 20)):
        def f(t): fresh(t); t.party(*(two*3)[:n]); bag(('MASTER_BALL', 3)); p('wBoxCount', box, *[MON['ABRA']]*box, 0xff); at('Route3', 5, 10)
        journey(f'ball with {n} mons, {box} in the box', f, fight(MON['SEEL'], 20), lambda t: t.pages('a', 2500, t.fighting), 'down a a b b b b b up .')
    # locks and floors
    def can(n): x, y = 2*(n//3)+1, 7+2*(n % 3); return lambda t: (walk(t, x-1, y), press('right'), press('a'))
    for wrong in (0, 1): journey(f'the locks, {wrong} errors', lambda t: (fresh(t), t.events('EVENT_BEAT_VERMILION_GYM_TRAINER_0', 'EVENT_BEAT_VERMILION_GYM_TRAINER_1', 'EVENT_BEAT_VERMILION_GYM_TRAINER_2'), p('wGymLeaderNo', 0), at('VermilionGym', 4, 16)), '.', lambda t: can(t.peek('wFirstLockTrashCanIndex'))(t), '.', lambda t: can((t.peek('wSecondLockTrashCanIndex')+wrong) % 15)(t), '. 5,3 .')
    for name, x, y, floors in (('SilphCo1F', 20, 1, (0, 4, 10)), ('CeladonMart1F', 1, 2, (0, 2, 4)), ('RocketHideoutB1F', 24, 20, (0, 1, 2))):
        ex, ey = map(int, re.search(r'warp_event\s+(\d+),\s*(\d+), \w+_ELEVATOR', objects(name)).groups()); e = {'S': 'SilphCoElevator', 'C': 'CeladonMartElevator', 'R': 'RocketHideoutElevator'}[name[0]]
        bx, by = map(int, re.search(r'bg_event\s+(\d+),\s*(\d+)', objects(e)).groups()); wx, wy = map(int, re.search(r'warp_event\s+(\d+),\s*(\d+)', objects(e)).groups())
        for i in floors: journey(f'{e} floor {i}', rich_at(name, ex, ey+1 if name[0] != 'R' else ey-1, 'LIFT_KEY'), f'{ex},{ey} .', f'{bx},{by+1} up a'+' down'*i+f' a . {wx},{wy}', 'D1' if name[0] != 'R' else 'L1' , '.')
    # the ship leaves, the Safari Zone
    journey('the ship leaves', lambda t: (fresh(t), t.events('EVENT_GOT_HM01'), at('SSAnne1F', 26, 1, 'VermilionCity')), '26,0 U1 .')
    zone = lambda t: (rich_at('SafariZoneGate', 3, 4)(t), at('SafariZoneGate', 3, 4, 'FuchsiaCity'))
    journey('Safari Zone, no', zone, '3,2 .'); journey('Safari Zone, out early', zone, '3,2 y 15,20', lambda t: t.log('steps'), '15,25 D1 .'); journey('Safari Zone, out', zone, '3,2 y 15,22 15,25 D1 y')
    def last(t): p('wNumSafariBalls', 1)
    journey('Safari Zone, the last ball', zone, '3,2 y', last, fight(MON['NIDORAN_M'], 22), lambda t: t.run(500), 'a b b b b .')
    for k in ('down', 'right', 'down right'): journey(f'Safari Zone, {k}', zone, '3,2 y', fight(MON['NIDORAN_M'], 22), lambda t: t.run(500), f'{k} a b b b {k} a b b b a b b b .')
    # the first steps
    journey('a new game', lambda t: at('RedsHouse2F', 3, 6), '7,1 . 2,7 D1 . 10,1 U1 . 7,4 up a . 4,6 . 4,11 D1 . 10,0 U1 . 10,0 U1 . 29,19 U1 . 3,7 D1 . 20,35 D1 . 10,35 D1 . 12,11 U1 . 5,3 up a . 4,11 D1 . 10,0 U1 .')

def words(t):
    c = lambda c: chr(65+c-0x80) if 0x80 <= c < 0x9a else chr(97+c-0xa0) if 0xa0 <= c < 0xba else chr(48+c-0xf6) if c >= 0xf6 else {0xe8: '.', 0xe7: '!', 0xe6: '?', 0xba: 'e', 0xf4: ',', 0x7f: ' '}.get(c, '~')
    return [''.join(map(c, t[y:y+20])) for y in range(0, 360, 20)]
def line(t):
    x = ' | '.join(re.sub('~{3,}', '~~', y).strip() for y in words(t) if re.search('[A-Za-z0-9 ]{2}', y) and y.strip(' ~')); return x if re.search('[A-Za-z0-9]', x) else ''
def lines(p):
    """the texts of some pages, without repetitions"""
    r = []
    for t, _ in p:
        x = line(t)
        if x and x not in r[-1:]: r.append(x)
    return r

# not logic: sound, clocks, counters that depend on the frame, addresses in ROM, colours, what the port does in its own way
SKIP = re.compile(r'^w(Channel|Sfx|Sound|Music|Audio|Tempo|Stereo|PlayTime|ShadowOAM|IgnoreInputCounter|CurMap(Text|Script|Data)Ptr|TilesetCollisionPtr|TilesetBlocksPtr|TilesetGfxPtr|TrainerHeaderPtr'
    r'|ObjectDataPointerTemp|MonH(Front|Back)Sprite|SpriteInputPtr|EndBattle(Win|Lose)TextPointer|TrainerPicPointer|BattleObjPalID|SubAnimAddrPtr|DefaultPaletteCommand|CopyingSGBTileData|PartyMenuBlkPacket|PartyHPBarAttributes'
    r'|MovesString|UnusedNamePointer|ListPointer|ItemListPointer|\w*StateData2MovementDelay|\w*StateData1(MovementStatus|[XY]Adjusted)|\w*SavedROMBank|MapViewVRAMPointer|\w+End$'
    r'|SpriteDataStart|SavedSpriteImageIndex|\w*IntraAnimFrameCounter|ItemPrices|PredefHL|PredefDE|InGameTradeTextPointerTablePointer|BoxMon\d+Nick|CalculateWhoseStats|Buffer$|ChangeMonPicPlayerTurnSpecies'
    r'|SerialExchangeNybbleReceiveData|SlotMachineAllowMatchesCounter|HPBarTempHP|PikaPicAnimObjectDataBuffer|AnimPalette|NumStepsToTake|NormalMaxPPList|BadgeNumberTile|Predef(ParentBank|Bank|BC|ID)|AnimCounter|GainBoostedExp|ExpAmountGained|AnimatedObject\w*|Safari(Bait|Escape)Factor)')

def within(a, b): i = iter(b); return all(x in i for x in a)
def compare(part, show=20):
    """prints what differs in the results of the two games"""
    (labels, a), (_, b) = (pickle.loads((OUT/f'story_{part}_{k}.pkl').read_bytes()) for k in ('gb', 'gg')); bad = []; what = {}; shots = []; soft = []; total = 0
    x, y = [x[0] for x in a], [x[0] for x in b]
    print(f'{part}: {len(a)} steps')
    if x != y: bad.append('steps'); print('  not the same steps:', [i for i in x if i not in y][:20], [i for i in y if i not in x][:20])
    b = {x[0]: x for x in b}
    for label, p, r in a:
        if label not in b: continue
        _, q, s = b[label]
        if isinstance(p, str):
            if p != q: bad.append(label); i = next(i for i, (m, n) in enumerate(zip(p+' ', q+' ')) if m != n); print(f'  {label}: at {i}: ...{p[max(0, i-20):i+60]} / ...{q[max(0, i-20):i+60]}')
            continue
        x, y = lines(p), lines(q)
        if '(no end)' in label: n = max(min(len(x), len(y))-3, 0); x, y = x[:n], y[:n+3]
        if x != y and (within(x, y) or within(y, x)): soft.append(label) # one page more: a key was pressed a moment earlier
        elif x != y:
            bad.append(label); print(f'  {label}: other text')
            for l in [l for l in difflib.unified_diff(x, y, lineterm='', n=0) if l[:2] not in ('--', '++', '@@')][:4]: print('     ', l[:200])
        r, s = zlib.decompress(r), zlib.decompress(s); o = 0
        for k, n in labels:
            u, v = r[o:o+n], s[o:o+n]
            if re.search(r'(Name|Nick|OT)$', k): u, v = u.split(b'\x50')[0], v.split(b'\x50')[0]
            if k == 'wToggleableObjectList': u, v = u.split(b'\xff')[0], v.split(b'\xff')[0] # the original writes behind its end
            if u != v and not SKIP.match(k) and '(no end)' not in label: what.setdefault(k, []).append((label, r[o:o+n].hex()[:60], s[o:o+n].hex()[:60]))
            o += n
        ys = {y for _, y in q}
        for t, x in p:
            if not line(t): continue
            total += 1
            if x in ys or not any(u == t for u, _ in q): continue
            x = zlib.decompress(x); d, y = min((sum(i != j for i, j in zip(x, y)), y) for y in (zlib.decompress(y) for u, y in q if u == t)); shots.append((d, label, x, y))
    for k, v in sorted(what.items(), key=lambda x: -len(x[1])): print(f'  {k}: {len(v)}', *v[:2])
    if soft: print(f'  {len(soft)} with pages that only one game showed long enough:', ', '.join(soft[:show]))
    shots.sort(key=lambda s: -s[0]); print(f'  {len(shots)} of {total} pictures differ:', ', '.join(f'{l} {d}' for d, l, *_ in shots[:show]))
    if shots: sheet([(b''.join(bytes((v*85,))*3 for v in z), 160, 144) for s in shots[:48] for z in s[2:]], str(OUT/f'story_{part}.png'), 12)
    return bad or what

def tables(t):
    """the engine's own answers, asked routine by routine: species, moves, items, trainers, wild mons"""
    p = t.poke; fresh(t); t.warp(*BEDROOM); t.hold(); s = t.state()
    machines = re.findall(r'^\s*(add_[th]m) (\w+)', (REF/'constants/item_constants.asm').read_text(), re.M); machines = [MOVE[m] for _, m in machines]; assert len(machines) == 55
    heads = [('wMonHeader', 11), ('wMonHMoves', 4), ('wMonHGrowthRate', 1), ('wMonHLearnset', 7)]
    for m in range(1, 191):
        p('wCurSpecies', m); p('wCurPartySpecies', m); t.calls('GetMonHeader'); r = [t.field(*h) for h in heads]
        p('wNamedObjectIndex', m); t.calls('GetMonName'); r.append(t.name())
        p('wPokedexNum', m); t.calls('IndexToPokedex')
        if not t.peek('wPokedexNum'): continue # no such species
        r.append(t.peek('wPokedexNum')); t.note(f'species {m}', r)
        can = []
        for v in machines: p('wMoveNum', v); can.append(t.calls('CanLearnTM')['bc'] & 255)
        t.note(f'machines of {m}', can)
        r = []; w = t.addr('wEnemyMon1Moves')
        for lv in (*range(1, 60, 2), 70, 80, 100):
            p(w, 0, 0, 0, 0); p('wEnemyMon1PP', 0, 0, 0, 0); p('wCurEnemyLevel', lv); p('wLearningMovesFromDayCare', 0); p('wPredefDE', *BE(w)); t.calls('WriteMonMoves'); r.append(t.field(w, 4))
        t.note(f'moves of {m}', r); r = []
        for lv in (2, 7, 25, 50, 99):
            p('wCurEnemyLevel', lv); p('wEnemyMon1HPExp', *[0x44]*10); p('wEnemyMon1DVs', 0x9a, 0x5f); d = t.addr('wEnemyMon1MaxHP')
            for b in (0, 1): p('wMonDataLocation', 1); t.calls('CalcStats', bc=b << 8, de=d, hl=t.addr('wEnemyMon1HPExp')-1); r.append(t.field(d, 10))
        t.note(f'stats of {m}', r)
    for g in range(6):
        p('wMonHGrowthRate', g); t.note(f'growth {g}', [t.calls('CalcExperience', grab='hExperience', n=3, de=lv << 8).hex() for lv in range(1, 101)])
        m = {0: 0xb0, 3: 0x54+0, 4: 0x8b, 5: 0x99}.get(g, 0x24)
        for e in (0, 1, 500, 8000, 30000, 125000, 400000, 800000, 1000000):
            p('wLoadedMonSpecies', m); p('wLoadedMonExp', e >> 16, e >> 8 & 255, e & 255); t.note(f'level of {m} with {e}', t.calls('CalcLevelFromExperience')['de'] >> 8)
    p('wItemPrices', *LE(t.addr('ItemPrices'))); p('wListMenuID', 2)
    for i in [*range(1, 98), *range(196, 251)]:
        p('wCurItem', i); a = t.calls('GetItemPrice', grab='hItemPrice', n=3).hex(); p('wNamedObjectIndex', i); t.calls('GetItemName'); 83 < i < 196 or t.calls('IsKeyItem'); t.note(f'item {i}', a, t.name(), t.peek('wIsKeyItem')) # (the floors of the elevators are not in its list)
    for i in range(1, 166): p('wNamedObjectIndex', i); t.calls('GetMoveName'); t.note(f'move {i}', t.name())
    for i in range(249):
        p('wGrassRate', *[0]*21); p('wWaterRate', *[0]*21); p('wCurMap', i); t.calls('LoadWildData'); r = [t.field('wGrassRate', 21), t.field('wWaterRate', 21)]
        for v in (0, 110, 200, 250): t.dice(0, v); r.append(t.calls('ReadSuperRodData')['de'])
        t.dice(0); t.note(f'wild mons of map {i}', r)
    names = re.findall(r'^\tdw (\w+)', (REF/'data/trainers/parties.asm').read_text(), re.M); body = (REF/'data/trainers/parties.asm').read_text()
    for c, n in enumerate(names, 1):
        k = len(re.findall(r'^\tdb ', re.search(rf'^{n}:\n(.*?)(?=^\w|\Z)', body, re.M | re.S)[1], re.M))
        for i in range(1, k+1):
            p('wEnemyPartyCount', *[0]*(8+6*44)); p('wTrainerClass', c); p('wTrainerNo', i); p('wLinkState', 0); p('wIsInBattle', 2); t.calls('ReadTrainer')
            t.note(f'{n} {i}', t.field('wEnemyPartyCount', 8+6*44), t.field('wAmountMoneyWon', 3)); p('wIsInBattle', 0)
        p('wTrainerClass', c); t.calls('GetTrainerName_'); t.note(f'name of {n}', t.name())
    t.load(s); route = next(m for m in maps('Route1') if m[0] == 'Route1'); t.warp(route[1], route[2], 14, 30); t.hold(); r = [] # in the tall grass
    for v in range(0, 256, 3): z = t.calls('TryDoWildEncounter', dict(hRandomAdd=0, hRandomSub=v))['zero']; r.append((z, t.peek('wCurEnemyLevel'), t.peek('wCurPartySpecies')))
    assert any(z for z, *_ in r); t.note('encounters', r)

PARTS = dict(
    tables=tables, hidden=hidden, items=items, journeys=journeys,
    full=lambda t: texts(t, full, 'b b b b b b b b b b start b'),
    # the long ones
    fresh=lambda t: texts(t, fresh, 'a a a a a a a a a a b b b b start b'),
    scripts0=lambda t: scripts(t, fresh, 0),
    scripts1=lambda t: scripts(t, full, 1),
    scripts2=lambda t: scripts(t, fresh, 2),
    scripts3=lambda t: scripts(t, fresh, 3),
    talk2=lambda t: talk(t, 2), talk3=lambda t: talk(t, 3), talk4=lambda t: talk(t, 4),
    trainers=trainers, mons=mons, field=field,
)
def main(todo):
    bad = 0
    for part in todo:
        pids = []; sys.stdout.flush()
        for k in ('gb', 'gg'):
            pid = os.fork()
            if not pid:
                try:
                    t = Story(k); PARTS[part](t); (OUT/f'story_{part}_{k}.pkl').write_bytes(pickle.dumps(([(k, n) for k, _, n in t.labels], t.out)))
                    print(k, t.frame, 'frames', flush=True); os._exit(0)
                except Exception: traceback.print_exc(); os._exit(1)
            pids.append(pid)
        assert not any([os.waitpid(p, 0)[1] for p in pids]), 'a game crashed'
        bad += bool(compare(part))
    return bad
if __name__ == '__main__': a = sys.argv[1:]; sys.exit(main(list(PARTS) if a == ['long'] else a or list(PARTS)[:5]))
