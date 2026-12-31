#!/usr/bin/env python3
"""What emulators forgive and the console does not. A small Game Gear with a strict VDP plays the opening, the
first battle and then random keys on random maps and the scenes of check_films, and complains about: VRAM accesses less than GAP cycles apart while the picture is drawn, writes to ROM or
to registers of the flash cartridge, a start that depends on the contents of RAM, VRAM or FRAM, code of slot 2 while the FRAM is there, an interrupt between a VRAM address and its data
or inside its own handler, and anything that hangs. It also tells how deep the stack was (main thread + interrupt handler, of STACK bytes; at most: a warp of the test during an interrupt leaves 2 bytes there), frames without an interrupt and pictures switched on or off too late.
Needs the z80 package from PyPI. Usage: tools/check_vdp.py [visits to random maps [first seed [names of scenes, 'none' or 'all']]]"""
import bisect, collections, os, random, re, sys, zlib
import check_screens, z80
from story import *
from check_films import *
GAP, LINE = 29, 228 # cycles
END = 'VBlank.end' if YELLOW else 'VBlank.lcdOff' # where every path through the interrupt handler ends
PAINT = b'\xa5'

class Strict(Tester):
    def __init__(self, seed=1):
        rom, self.stub, self.old = testrom('gg', False)
        self.kind = 'gg'; self.late = []; self.shots = []; self.frame = 0; self.keys = set(); self.fast = collections.Counter(); self.bad = collections.Counter()
        self.sym = {q[1]: (int(q[0][:2], 16), int(q[0][3:], 16)) for q in (l.split(' ') for l in (OUT/f'poke{GAME}.sym').read_text().split('\n')) if len(q) == 2 and q[0][2:3] == ':'}
        self.rom = rom.read_bytes(); rnd = random.Random(seed).randbytes; self.names = {}
        for n, (b, a) in self.sym.items():
            if '.' not in n or n == END: self.names.setdefault(b, []).append((a, n))
        for v in self.names.values(): v.sort()
        self.m = m = z80.Z80Machine(); self.mem = m.memory; self.mem[0xc000:0x10000] = rnd(0x2000)*2; m.af, m.bc, m.de, m.hl, m.sp, m.ix, m.iy = (int.from_bytes(rnd(2)) for _ in range(7))
        self.vram = bytearray(rnd(0x4000)); self.cram = bytearray(rnd(64)); self.reg = bytearray(rnd(16)); self.sram = bytearray(rnd(0x4000)); self.fram = False
        self.bank = [0, 1, 2]; self.first = 0; self.code = self.at = self.buf = self.latch = 0; self.irq = True; self.count = 255
        self.line = 0; self.last = -99; self.base = self.tick = 0; self.next = LINE
        self.top = self.addr('wStack'); self.low = max(v[1] for n, v in self.sym.items() if v[0] == 0 and 0xc000 <= v[1] < self.top) # the RAM below the stack; its last variable is an array:
        self.low = max(self.low + 8*(self.low == self.addr('gGrass')), self.stub + 3 if self.stub < self.top else 0) # (gGrass), or the hook of the tests
        self.inside = 0; self.stale = False; self.note = collections.Counter(); self.deep = [0, 0]; self.trail = ['', '']; self.blame = ''; self.lates = []; self.worst = [0, 0]; self.savers = set()
        for s in range(3): self.map(s)
        for a, n in ((0, 0xc000), (0xdf00, 0x2100)): m.mark_addrs(a, n, m.WRITE_MARK)
        m.set_write_callback(self.write); m.set_input_callback(self.inp); m.set_output_callback(self.out); m.set_breakpoint(self.addr(END))
    pic = property(lambda self: (zlib.crc32(self.vram),))
    def map(self, s): self.mem[s*0x4000:s*0x4000+0x4000] = self.sram if s == 2 and self.fram else self.rom[self.bank[s]*0x4000:self.bank[s]*0x4000+0x4000]
    def name(self, pc):
        b = self.bank[1] if pc >> 14 == 1 else 0; v = self.names.get(b, [(0, '?')]); i = bisect.bisect_right(v, (pc, '~')) - 1
        return f'{v[i][1]}+{pc-v[i][0]:x}' if i >= 0 else f'{b:02x}:{pc:04x}'
    def where(self, sp=None, n=4):
        """the instruction and who called it (what is on the stack behind a call instruction; the bank is a guess)"""
        r = ['[irq] '*bool(self.inside) + self.name(self.m.pc)] if sp is None else []; sp = self.m.sp if sp is None else sp
        while sp < self.top and len(r) < n:
            a = self.mem[sp] | self.mem[sp+1] << 8; sp += 1
            if a > 3 and (self.mem[a-3] & 0xc7 == 0xc4 or self.mem[a-3] == 0xcd): r.append(self.name(a)); sp += 1
        return ' < '.join(r)
    def dirty(self, sp):
        """the lowest address that was written below sp since the last time"""
        d = bytes(self.mem[self.low:sp]); self.mem[self.low:sp] = PAINT*(sp-self.low)
        return sp - len(d.lstrip(PAINT)) if any(d[:8]) else sp # Init clears it
    def enter(self):
        """an interrupt was accepted"""
        sp = self.m.sp
        if self.inside: self.bad[f'interrupt inside the handler, at {self.where()}'] += 1
        if self.first is not None: self.bad[f'interrupt between the two bytes of a VDP command, at {self.name(self.mem[sp] | self.mem[sp+1] << 8)}'] += 1
        if self.low < sp < self.top:
            old = bytes(self.mem[self.low:self.top]); d = self.top - min(self.dirty(sp), sp+2)
            if d > self.deep[0]: self.deep[0] = d; self.trail[0] = ' < '.join(self.name(a) for a in self.calls(old[-d:]))
        self.inside = sp + 2
    def calls(self, d):
        r = [d[i] | d[i+1] << 8 for i in range(len(d)-1)]; return [a for a in r if a > 3 and a < 0x8000 and (self.mem[a-3] & 0xc7 == 0xc4 or self.mem[a-3] == 0xcd)][:14]
    def leave(self):
        if self.inside and self.low < self.m.sp < self.top:
            old = bytes(self.mem[self.low:self.inside]); d = self.inside - self.dirty(self.m.sp)
            if d > self.deep[1]: self.deep[1] = d; self.trail[1] = ' < '.join(self.name(a) for a in self.calls(old[-d:]))
        self.inside = 0; self.stale = True
    def write(self, a, v):
        if a < 0xc000:
            if a >= 0x8000 and self.fram: self.mem[a] = v; self.savers.add(self.name(self.m.pc).split('+')[0])
            else: self.bad[f'ROM write at {self.where()}'] += 1
            return
        self.mem[a] = self.mem[a ^ 0x2000] = v
        if a >= 0xfffd:
            self.bank[a-0xfffd] = v & 63; self.map(a-0xfffd)
            if v & 0xbf > 63 or a != 0xfffe and self.m.pc > 0x100: self.bad[f'register {a:04x} = {v:02x} at {self.where()}'] += 1 # (bit 6: the source of CopyVideoData is VRAM)
        elif a == 0xfffc:
            if v & ~8: self.bad[f'register fffc = {v:02x} at {self.where()}'] += 1
            if bool(v & 8) != self.fram: (self.m.mark_addrs if v & 8 else self.m.unmark_addrs)(0x8000, 0x4000, self.m._BREAKPOINT_MARK)
            if self.fram: self.sram[:] = self.mem[0x8000:0xc000]
            self.fram = bool(v & 8); self.map(2)
        elif a >= 0xfff8: self.bad[f'cartridge register {a:04x} written at {self.where()}'] += 1
    def now(self):
        t = self.m.frame_tick
        if t < self.tick: self.base += 100000
        self.tick = t; return self.base + t
    def access(self):
        t = self.now()
        if self.stale and not self.inside: self.bad[f'VRAM data after an interrupt, without its address, at {self.where()}'] += 1
        if t - self.last < GAP and self.reg[1] & 0x40 and self.line < 192: self.fast[f'{t - self.last} cycles at {self.where()}'] += 1
        self.last = t; self.first = None
    def out(self, p, v):
        p &= 255
        if p == 0xbe:
            self.access(); self.buf = v
            if self.code == 3:
                if self.at & 1: self.cram[self.at & 62] = self.latch; self.cram[self.at & 63] = v
                else: self.latch = v
            else: self.vram[self.at] = v
            self.at = self.at + 1 & 0x3fff
        elif p == 0xbf:
            if self.first is None: self.first = v; return
            self.at = self.first | (v & 63) << 8; self.code = v >> 6; self.first = None; self.stale = False
            if self.code == 2 and v & 15 == 1 and self.at & 0x40 and not self.reg[1] & 0x40 and 24 <= self.line < 168: self.lates.append(self.line); self.note['picture switched on too late'] += 1
            if self.inside and self.code == 2 and v & 15 == 1 and not self.at & 0x40 and self.reg[1] & 0x40 and 24 <= self.line < 168: self.lates.append(self.line); self.note[f'picture switched off by a late interrupt, held by {re.sub(r"[+]\w+", "", self.blame)}'] += 1
            if self.code == 0: self.buf = self.vram[self.at]; self.at = self.at + 1 & 0x3fff; self.last = self.now()
            elif self.code == 2: self.reg[v & 15] = self.at & 255
    def inp(self, p):
        p &= 255
        if p == 0xbe: self.access(); v = self.buf; self.buf = self.vram[self.at]; self.at = self.at + 1 & 0x3fff; return v
        if p == 0xbf: self.first = None; self.irq = False; return 0x1f
        if p == 0x7e: return self.line if self.line < 0xdb else self.line - 6
        if p == 0x00: return 0x40 if 'start' in self.keys else 0xc0
        if p == 0xdc: return 255 - sum(b for k, b in dict(up=1, down=2, left=4, right=8, b=16, a=32).items() if k in self.keys)
        return 255
    def verdict(self, label):
        d, h = self.deep; print(f'{label}: {self.frame} frames so far, stack {d} + {h} = {d+h} of {self.top-self.low}', flush=True)
        for k, v in self.note.most_common(12): print(f'  {v} x {k}', flush=True)
        if self.lates: print(f'  lines {min(self.lates)}-{max(self.lates)}', flush=True)
        for what, c in (('too fast', self.fast), ('forbidden', self.bad)):
            for k, v in c.most_common(20): print(f'  {what}: {v} x {k}', flush=True)
        ok = not self.fast and not self.bad; self.fast.clear(); self.bad.clear(); self.note.clear(); self.lates = []; self.worst = [max(p) for p in zip(self.worst, self.deep)]; self.deep = [0, 0]; return ok
    def state(self):
        self.now(); keep = ('fram', 'first', 'code', 'at', 'buf', 'latch', 'irq', 'count', 'line', 'last', 'base', 'tick', 'next', 'inside', 'stale')
        return bytes(self.m.get_state_view()), {k: bytes(getattr(self, k)) for k in ('vram', 'cram', 'reg', 'sram')}, list(self.bank), {k: getattr(self, k) for k in keep}
    def load(self, s): self.m.get_state_view()[:] = s[0]; self.bank = list(s[2]); self.__dict__.update({k: bytearray(v) for k, v in s[1].items()}, **s[3])
    def gray(self): return self.vram[0x3000:0x3f00]
    def go(self, name):
        if self.m.pc == self.stub: self.m.sp += 2 # EnterMap does not return
        super().go(name)
    def run(self, n=1, keys=()):
        self.keys = {keys} if isinstance(keys, str) else set(keys); m = self.m
        for _ in range(n):
            for self.line in range(262):
                if self.line <= 192:
                    self.count -= 1
                    if self.count < 0:
                        if self.irq and self.reg[0] & 16: self.note['frame without an interrupt, at ' + re.sub(r'\+\w+', '', self.where())] += 1
                        self.count = self.reg[10]; self.irq = True; self.blame = self.where()
                else: self.count = self.reg[10]
                while (left := self.next - self.now()) > 0:
                    if self.irq and self.reg[0] & 16:
                        if m.on_handle_active_int(): self.enter()
                        else: left = 1 # as soon as they are on
                    m.ticks_to_stop = left
                    if m.run() & m._BREAKPOINT_HIT:
                        if not self.fram or m.pc < 0x8000: self.leave()
                        else: self.bad[f'code of slot 2 while the FRAM is there, at {self.where()}'] += 1
                        m.ticks_to_stop = 0; m.step_over_breakpoint()
                self.next += LINE
            assert not m.halted or m.iff1 or self.irq, f'halt without interrupts at {self.where()}'
            self.frame += 1
            if self.mem[self.stub] != 0xc3: self.poke(self.stub, 0xc3, *self.old) # switched on, or cleared by a restart
    def peek(self, a, n=None):
        a = self.addr(a) if isinstance(a, str) else a; d = bytes(self.mem[a:a+(n or 1)]); return d if n else d[0]
    def poke(self, a, *v):
        a = self.addr(a) if isinstance(a, str) else a; self.mem[a:a+len(v)] = bytes(v)

def pika(p, slot=5, surf=False, happy=200, mood=128):
    """Yellow: the starter in the party, so that he follows the player"""
    if not YELLOW: return
    a = p.addr('wPartyMon1')+44*slot; m = p.peek(a, 44); name = p.peek('wPlayerName', 11); p.poke(p.addr('wPartySpecies')+slot, 0x54)
    p.poke(a, 0x54, *m[1:5], 23, 23, 163, *((57, 84, 45, 70) if surf else (84, 45, 70, 98)), *p.peek('wPlayerID', 2)); p.poke(p.addr('wPartyMonOT')+11*slot, *name)
    p.poke(p.addr('wPartyMonNicks')+11*slot, 0x8f, 0x88, 0x8a, 0x80, 0x82, 0x87, 0x94, 0x50); p.poke('wPikachuHappiness', happy); p.poke('wPikachuMood', mood)

def talk(p):
    """every portrait: he behind the player, who turns round and talks to him"""
    for happy in (40, 60, 110, 140, 180, 220, 255):
        for mood in (30, 100, 128, 180, 255):
            pika(p, 0, False, happy, mood); p.warp(0, 10, 5, 9); p.poke('wPikachuHappiness', happy); p.poke('wPikachuMood', mood)
            p.tap('down', hold=16, rest=30); p.tap('up', hold=2, rest=30); p.run(4, ['a']); film(p, 500)
            for _ in range(60):
                if p.peek('wTileMap', 360)[5*20+6] != 0x79: break
                p.tap('b', rest=10)
def grass(p):
    pika(p, 0); p.poke('wRepelRemainingSteps', 255)
    for where, path in (((12, 10, 10, 20), 'down4 right3 down5 left3 up3 right2'), ((12, 10, 10, 20), 'down3 left3 down5 right4 up3'), ((13, 10, 5, 50), 'up6 left3 right5 down4 left2'), ((14, 35, 25, 5), 'left3 down3 right6 up4')):
        p.warp(*where)
        for w in path.split():
            for _ in range(int(w[-1])): p.tap(w[:-1], hold=16, rest=4)
BEACH = [m for m in maps('SummerBeachHouse')] and maps('SummerBeachHouse')[0][1:3] if YELLOW else None
def beach(p, x=2, y=4, *keys):
    pika(p, 0, True); p.warp(*BEACH, x, y); p.poke('wPikachuMapScriptFlags', 0xff); p.poke('wSurfingMinigameHiScore', 0x34, 0x12); p.tap('up', rest=20)
    for k in keys: p.tap(k, rest=40)
def surfing(end, n=2600):
    def f(p):
        beach(p); p.tap('a', rest=60); p.until(lambda: 'YES' in p.text(), gap=60, limit=20); p.tap('a', rest=0); rnd = random.Random(end)
        for i in range(n):
            if i > 500 and 'YES' in p.text(): break # over, and he is asked for another one
            if i == n*2//3:
                if end == 'goal': p.poke('wSurfingMinigameDistance', 0x17, 0xf0); p.poke('wSurfingMinigameRadnessScore', 0x50, 0x03)
                if end == 'over': p.poke('wSurfingMinigamePikachuHP', 0x20, 0)
            p.run(1, [rnd.choice(('left', 'right', 'a', 'up', 'down'))] if i % 50 < 30 else ['start', 'b'] if end == 'quit' and i > n-10 else [])
        else: film(p, 1500, 'a', lambda: 'YES' in p.text(), 48)
        p.mash('b', 6, 30); q = p.pos(); p.tap('down', hold=20, rest=30); p.tap('right', hold=20, rest=30); assert p.pos() != q, f'the player does not move at {q}\n{p.text()}'
    return f
def attract(p): Strict.__init__(p, 77); p.run(9000)
def refuse(p): # Pikachu and the Thunder Stone
    pika(p, 0); item(0x21)(p); film(p, 900, 'a')
def pikafight(p):
    pika(p, 0); battle(0xb1, 40, then=fight('wBattleMon'))(p)
def rockets(n):
    def f(p): pika(p, 0); battle(200+30, number=n, then=fight('wEnemyMon', 4000))(p)
    return f
def swap(p): # Route 2: a Clefairy for the trader
    p.poke('wPartyMon1', 4); p.poke('wPartySpecies', 4); walk((0x30, 4, 4, 2), 'up', 'a')(p); p.until(lambda: 'YES' in p.text()); p.tap('a', rest=80); p.tap('a', hold=6, rest=30)
if YELLOW: FILMS = dict(attract=(attract, 0, ''), talk=(talk, 0, ''), grass=(grass, 0, ''), goal=(surfing('goal'), 0, ''), over=(surfing('over'), 0, ''), quit=(surfing('quit'), 0, ''), long=(surfing('long', 7000), 0, ''),
    dude=(lambda p: beach(p, 2, 4, 'a', 'a', 'b'), 400, 'b'), beachpika=(lambda p: beach(p, 5, 4, 'a'), 700, 'a up'), poster=(lambda p: beach(p, 3, 1, 'a'), 500, 'a'),
    print=(lambda p: beach(p, 13, 2, 'a', 'a', 'a', 'a'), 1500, 'b a'), printno=(lambda p: beach(p, 13, 2, 'a', 'a', 'a', 'b'), 1500, 'a'), refuse=(refuse, 0, ''), pikafight=(pikafight, 0, ''),
    rockets=(rockets(42), 0, ''), rockets4=(rockets(45), 0, '')) | FILMS | dict(trade=(swap, 4200, 'a'))

def screen(name): # a scene of check_screens
    def f(p):
        where, steps = check_screens.SCENES[name]; p.warp(*where)
        for step in steps:
            for k in step.split(':')[1].split(): p.run(int(k)) if k.isdigit() else p.tap(k, hold=6, rest=26)
            p.settle(10, 40, 600)
    return f
def again(p): # saves, switches the console off and on, goes on from there
    screen('save')(p); p.tap('b', rest=60); at = p.pos(); sav = bytes(p.sram); who = p.savers; Strict.__init__(p, 5); p.sram[:] = sav; p.savers = who
    p.run(1500); p.until(lambda: 'NEW GAME' in p.text(), 'start', 300, 4); assert 'CONTINUE' in p.text(), p.text()
    p.tap('a', rest=60); p.tap('a', rest=300); assert p.pos() == at, (p.pos(), at); p.tap('down', hold=20, rest=30); assert p.pos() != at, at
FILMS |= {'menu ' + n: (screen(n), 0, '') for n, (_, steps) in check_screens.SCENES.items() if steps} | dict(again=(again, 0, ''))

def home(p, rnd, where):
    """presses keys until the main loop of the map reaches its hook, where it waits"""
    p.poke(p.stub+1, p.stub & 255, p.stub >> 8)
    for n in range(1500):
        if p.m.pc == p.stub or bytes((p.stub & 255, p.stub >> 8)) in p.peek(p.m.sp, 32): return # there, or in an interrupt
        if not p.peek('wIsInBattle'): p.tap(rnd.choice('abb'), hold=4, rest=12); continue
        for k in rnd.choice(['b b up left a a a a a'.split()]*4 + ['b b down right a a'.split(), 'b down a a'.split()]): p.tap(k, hold=4, rest=12) # fight, run, next one
        if n > 20 and 'FIGHT' in p.text(): p.poke('wEnemyMonHP', 0, 1)
    raise AssertionError(f'never came back from {where}, now at {p.pos()}, {p.where()}\n{p.text()}')

def monkey(seed, visits):
    p = Strict(seed); rnd = random.Random(seed); p.run(30)
    to_battle(p)
    for _ in range(900):
        if p.peek('wIsInBattle'): break
        p.run(rnd.choice((18, 40)), [rnd.choice(('down', 'left', 'right'))]); p.tap('b')
    assert p.peek('wIsInBattle') == 2, 'no battle'
    home(p, rnd, 'the first battle'); print(f'seed {seed}: first battle over after {p.frame} frames', flush=True)
    places = [(n, w, x, y) for _, n, w, ps in maps() for x, y in ps]; log = []; seen = set()
    for i in range(visits):
        if i % 20 == 0:
            rich(p); p.party(*((sp, 100, mv) for sp, _, mv in MONS)); pika(p, i//20 % 2*5, True)
            for m in range(6): p.poke(p.addr('wPartyMon1Exp')+44*m, 0x13, 0x12, 0xd0) # what level 100 takes: nobody grows
        where = rnd.choice(places); p.poke('wCurOpponent', 0); p.warp(*where)
        if rnd.random() < .3 and not p.peek('wJoyIgnore'): p.poke('wEnemyMonHP', 0, 1); p.poke('wCurEnemyLevel', rnd.randrange(3, 60)); p.poke('wCurOpponent', rnd.choice((0xb1, 0x6b, 0x03, 0x19, 0x54, 201, 225, 234)))
        for _ in range(25):
            p.run(rnd.choice((4, 16, 48)), [rnd.choice(('up', 'down', 'left', 'right')*3 + ('a', 'a', 'a', 'b', 'start'))]); p.run(rnd.choice((4, 20)))
            seen.add(p.pic)
        home(p, rnd, where)
    return p.verdict(f'seed {seed}: {len(seen)} screens')

def scenes(names):
    """the films of check_films"""
    p = Strict(9); p.run(200); p.new_game(); rich(p); pika(p); s = p.state(); ok = p.verdict('new game')
    for name in names:
        setup, n, keys = FILMS[name]
        if setup in (reset, new): continue
        p.load(s); p.seen = {}
        try: setup(p); film(p, n, keys)
        except Exception as e: print(name, 'stopped:', repr(e)[:900], flush=True); ok = False
        ok &= p.verdict(name)
    d, h = p.worst; print(f'stack: main thread {d}, interrupt handler {h}; written to the FRAM by {sorted(p.savers)}', flush=True); return ok

if __name__ == '__main__':
    n, first = (list(map(int, sys.argv[1:3])) + [40, 1][len(sys.argv[1:3]):]); pids = []; names = sys.argv[3:]
    if names in ([], ['all']): names = list(FILMS)
    for job in ([] if names == ['none'] else [lambda: scenes(names)]) + ([lambda: monkey(first, n), lambda: monkey(first+1, n)] if n else []):
        pid = os.fork()
        if not pid:
            ok = False
            try: ok = job()
            except Exception as e: print(f'{type(e).__name__} {e}', flush=True)
            os._exit(not ok)
        pids.append(pid)
    sys.exit(any([os.waitpid(p, 0)[1] for p in pids]))
