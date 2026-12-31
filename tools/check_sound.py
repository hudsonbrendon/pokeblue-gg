#!/usr/bin/env python3
"""Every piece of music, sound effect and cry, started in the bedroom of both games. Two comparisons, frame by frame:
1. the registers written by the sound engine and the memory of the engine: the same, apart from a constant delay
2. what GGSound writes to the PSG, with what the hardware of the Game Boy makes of the registers: which channels sound, how high, how
   loud. Known differences: no duty cycles, notes below 109 Hz an octave higher, the wave channel 4 dB softer, three kinds of noise.
Usage: tools/check_sound.py [kind [substring of names]]   kind: music, sfx (over the music of their engine), options, cry, move, all
AGAIN=1 in the environment: only the comparison, with the logs of the last run. 'all' takes some 15 minutes. Made for Yellow: in Red the
wave channel goes on after a cry, the high notes are a little flat and the fast frequency sweeps stop halfway"""
import bisect, math, os, pickle, struct, sys
from check_maps import *
import emu
emu.DEF['sb'] = ('sameboy', REF/f'poke{GAME}.gbc', REF/f'poke{GAME}.sym')  # its states keep the registers as they were written
ENGINES = ((1, 'Music_PalletTown'), (2, 'Music_WildBattle'), (3, 'Music_BikeRiding')) + ((4, 'Music_SurfingPikachu'),)*YELLOW

def names():
    """the constants: name -> label of the header in engine 1"""
    return re.findall(r'^\tmusic_const (\w+),\s*(\w+)', (REF/'constants/music_constants.asm').read_text(), re.M)

def tests(sym):
    """(name, kind, [(routine, a, c, frames before the next one)]). 'poke' instead of a routine: name of the variable, values"""
    rom = (REF/f'poke{GAME}.gbc').read_bytes(); ref = (REF/f'poke{GAME}.sym').read_text()
    def table(name, i): bank, a = re.search(rf'^(\w+):(\w+) {name}$', ref, re.M).groups(); return rom[int(bank, 16)*0x4000 + int(a, 16) - 0x4000 + 3*i:][:3]
    head = {n: sym[f'SFX_Headers_{n}'] for n, _ in ENGINES}; out = []; ident = {}
    for const, label in names():
        n = next(n for n, h in head.items() if h[0] == sym[label][0]); ident[label] = (sym[label][1] - head[n][1])//3, sym[label][0], n
    play = lambda label, wait: ('PlayMusic', *ident[label][:2], wait); battle = play('Music_WildBattle', 130)
    sound = lambda i, pitch, tempo: [battle, ('poke', 'wFrequencyModifier', (pitch, tempo)), ('PlaySound', i, 0, 0)]
    for const, label in names():
        if const.startswith('MUSIC_'): out.append((const, 'music', [play(label, 0)]))
    for n in ('Music_RivalAlternateStart', 'Music_RivalAlternateTempo', 'Music_RivalAlternateStartAndTempo', 'Music_Cities1AlternateTempo'): out.append((n, 'music', [(n, 0, 0, 0)]))
    for n, m in ENGINES:
        first = min(i for (i, _, k), c in ((ident[l], c) for c, l in names()) if k == n and c.startswith('MUSIC_'))
        known = {(sym[l][1] - head[n][1])//3: c for c, l in names() for l in [re.sub(r'_1$', f'_{n}', l)] if l in sym and sym[l][0] == head[n][0]}
        out += [(f'{known[i]} in engine {n}', 'sfx', [play(m, 130), ('PlaySound', i, 0, 0)]) for i in sorted(known) if i < first]
        # mono, earphones 1-3: bits 4 and 5 of the options
        out += [(f'engine {n} with sound option {o}', 'options', [('poke', 'wOptions', (o << 4 | 1,)), play(m, 130), ('PlaySound', ident['SFX_Noise_Instrument04_1'][0], 0, 20), ('PlaySound', ident['SFX_Get_Item2_1'][0], 0, 0)]) for o in range(4) if YELLOW]
        out += [(f'engine {n} {w}', 'options', [play(m, 130), ('poke', 'wMuteAudioAndPauseMusic', (1,), 30)] + s) for w, s in (('paused', []), ('after a pause', [('poke', 'wMuteAudioAndPauseMusic', (0,))]))]
    for i in range(190): n, pitch, tempo = table('CryData', i); out.append((f'cry of {i+1:02x}', 'cry', sound(ident['SFX_Cry00_1'][0] + 3*n, pitch, tempo)))
    for i in range(1, 166): n, pitch, tempo = table('MoveSoundTable', i); out.append((f'move {i}', 'move', sound(n, pitch, tempo)))
    return out

SIZE = 23 + 0xf2 # registers $FF10-$FF26, then the memory of the sound engine from wSoundID on

class Sound(Player):
    """main loop stopped, interrupts running"""
    def __init__(self, kind):
        rom, self.stub, self.old = testrom('gg' if kind == 'gg' else 'gb', False)
        opts = {'sameboy_model': 'Game Boy'}; super().__init__(kind, rom, opts=opts)
        self.run(200); self.poke(self.stub, 0xc3, *self.old); self.new_game(); assert self.pos() == (3, 6, 38), self.pos()
        self.watch = self.addr('wTileMapBackup')+320; self.idle(); self.run(3); self.start = self.state()
        if kind == 'gg':
            # around GGSound: a copy of all that, then what GGSound writes to the PSG, alternately in two buffers. The end of a frame of the
            # emulator is in the middle of the interrupt handler
            w = lambda v: struct.pack('<H', v); a, b = self.addr('wTileMapBackup'), self.addr('wTileMapBackup2'); self.count = b+300; sound = self.addr('GGSound')
            code = (b'\x21'+w(self.count)+b'\xcb\x46\x11'+w(a)+b'\x28\x03\x11'+w(b)+b'\x21\x10\xdf\x01'+w(23)+b'\xed\xb0\x21\x01\xc0\x01'+w(0xf2)+b'\xed\xb0\xed\x53'+w(self.count+2)+
                    b'\xcd'+w(sound)+b'\x21'+w(self.count)+b'\x34\xc9')
            d = bytearray(rom.read_bytes()); o = self.addr('VBlank'); d[o:o+300] = d[o:o+300].replace(b'\xcd'+w(sound), b'\xcd\x80\x3f')
            assert set(d[0x3f80:0x3fb0]) <= {0, 255}; d[0x3f80:0x3f80+len(code)] = code; st = self.start
            log = b'\xd3\x7f\x18\x06' + bytes(4) + b'\xd3\x06\xe5\x2a'+w(self.count+2)+b'\x77\x23\x22'+w(self.count+2)+b'\xe1\xc9' # rst $20, rst $28; the states of the emulator have a copy of that part of the ROM
            assert set(d[0x20:0x20+len(log)]) <= {0, 255}; d[0x20:0x20+len(log)] = log; st = st[:0x20] + log + st[0x20+len(log):]; o = (0x30 if YELLOW else 0x2d)*0x4000 + sound - 0x8000; n = 0
            for i in range(o, o+0x200):
                if d[i] == 0xd3 and d[i+1] in (0x7f, 6): d[i:i+2] = bytes((0xef if d[i+1] == 6 else 0xe7, 0)); n += 1
            assert n == 8, n
            f = OUT/f'testsound{os.getpid()}.gg'; f.write_bytes(d); super().__init__(kind, f); f.unlink(); self.run(5); self.start = st
        self.begin(); self.poke('wChannelOctaves', *bytes(8)) # a jingle leaves the same values everywhere
        i = next(t for t in tests(self.sym) if t[0] == 'MUSIC_PKMN_HEALED')[2][0]; self.call(*i[:3])
        for _ in range(400): self.tick()
        assert not any(self.peek('wChannelSoundIDs', 8)); self.start = self.state()
    def idle(self):
        """the main loop of the original only reads NR52: which channels are on"""
        a = self.stub if self.kind == 'gg' else self.watch+1
        if self.kind != 'gg': self.poke(a, 0xf0, 0x26, 0xea, self.watch & 255, self.watch >> 8, 0xc3, self.stub & 255, self.stub >> 8)
        self.poke(self.stub+1, a & 255, a >> 8)
    def begin(self): self.load(self.start); self.stuck = False; self.log = []; self.n = self.peek(self.count) if self.kind == 'gg' else 0
    def call(self, name, a=0, c=0):
        """the main loop waits for an interrupt, calls a routine of bank 0 and stops again"""
        if name == 'poke': self.poke(a, *c); return
        b, (bank, f) = self.addr('wTileMapBackup')+300, self.sym[name]
        far = (0x06, bank, 0x21, f & 255, f >> 8) if bank else (); f = self.addr('Bankswitch') if bank else f
        self.poke(b, 0x76, 0x3e, a, 0x0e, c, *far, 0xcd, f & 255, f >> 8, 0xc3, self.stub & 255, self.stub >> 8)
        self.poke(self.stub+1, b & 255, b >> 8); self.stuck = True
    def tick(self):
        """one frame; adds to the log what the interrupt handlers that ended in it left"""
        self.run(1)
        if self.stuck: self.idle(); self.stuck = False
        if self.kind == 'gg':
            r = self.ram(); n = r[self.count-0xc000]; assert n - self.n & 255 < 3
            while self.n != n:
                a = self.addr('wTileMapBackup2' if self.n & 1 else 'wTileMapBackup')-0xc000; self.log.append(r[a:a+SIZE+16]); self.n = self.n+1 & 255
        else:
            s = self.state(); o = struct.unpack_from('<I', s, s.rindex(b'BESS')-4)[0]
            while s[o:o+4] != b'CORE': o += 8 + struct.unpack_from('<I', s, o+4)[0]
            r = self.ram(); self.log.append(s[o+0x30:o+0x46] + r[self.watch-0xc000:][:1] + r[1:0xf3])

def listen(t, what, limit):
    t.begin(); kind = what[1]; seen = {}; quiet = 0; at = lambda n: t.addr(n) - 0xc001 + 23; ids, ptr, loops = at('wChannelSoundIDs'), at('wChannelCommandPointers'), at('wChannelLoopCounters')
    for name, a, c, *n in what[2]:
        t.call(name, a, c)
        for _ in range(*n) if n else (): t.tick()
    base = len(t.log)
    for i in range(limit):
        t.tick(); x = t.log[-1]
        quiet = 0 if any(x[ids + 4*(kind != 'music'):ids+8]) or i < 20 else quiet+1
        if quiet > (30 if kind == 'music' else 90): break
        if kind == 'music' and i > 3: # what the bedroom played before is over
            key = x[ptr:ptr+32] + x[loops:loops+8]
            if seen.get(key, i) < i-1: break # once around
            seen[key] = i
    return base, t.log


def pointers(a, b):
    """where a pointer of the original into its sound data is in the port"""
    labels = {}
    for n, (bank, addr) in a.items():
        if 0x4000 <= addr < 0x8000 and n in b and b[n][0] == bank: labels.setdefault(bank, []).append((addr, b[n][1]))
    tab = {k: sorted(v) for k, v in labels.items()}
    def f(bank, p):
        if not 0x4000 <= p < 0x8000 or bank not in tab: return p
        i = bisect.bisect(tab[bank], (p, 0xffff)) - 1; return tab[bank][i][1] + p - tab[bank][i][0]
    return f

MASK = {0x11: 0xc0, 0x16: 0xc0, 0x1a: 0, 0x15: 0, 0x1b: 0, 0x1f: 0, 0x20: 0, 0x26: 0x80, 0x14: 7, 0x19: 7, 0x1e: 7, 0x23: 0} # no such register, lengths (without effect), bits that GGSound
# clears; NR30: the port leaves the wave channel off where the original switches it off and on, silent until its next note

def fields(sym):
    """(name, offset, size) of what is compared"""
    out = [(f'NR{r-0x10 and (r-0x10)//5+1 or 1}{(r-0x10)%5}', r-0x10, 1) for r in range(0x10, 0x27) if MASK.get(r, 1)]
    v = sorted((a, n) for n, (b, a) in sym.items() if 0xc001 <= a < 0xc0f3 and b == 0)
    return out + [(n, a-0xc001+23, e-a) for (a, n), (e, _) in zip(v, v[1:]+[(0xc0f3, '')])]

def gameboy(sb, gg):
    """for each frame and channel: (volume on the left, on the right, frequency). The registers as the original wrote them; the port's
    copy still has the bits that start a note"""
    vol, count, period, up = [0]*4, [0]*4, [0]*4, [0]*4; f1 = sweep = 0; old = None
    for x, y in zip(sb, gg):
        start = [y[i] >> 7 for i in (4, 9, 14, 19)]; out = []
        for c, (env, f) in enumerate(((x[2], x[3] | (x[4] & 7) << 8), (x[7], x[8] | (x[9] & 7) << 8), (x[12], x[13] | (x[14] & 7) << 8), (x[17], x[18]))):
            if start[c]: vol[c], period[c], up[c], count[c] = env >> 4, env & 7, env >> 3 & 1, 0
            elif period[c]:
                count[c] += 64/59.7275
                while count[c] >= period[c]: count[c] -= period[c]; vol[c] = min(15, vol[c]+1) if up[c] else max(0, vol[c]-1)
            level = (0, 1, .5, .25)[env >> 5 & 3] if c == 2 else vol[c]/15
            if c == 0:
                p, s = x[0] >> 4 & 7, x[0] & 7 # a sweep changes the frequency register, half of which may be written again afterwards
                if start[0] or not old or x[3] != old[3]: f1 = f1 & 0x700 | x[3]
                if start[0] or not old or x[4] & 7 != old[4] & 7: f1 = f1 & 255 | (x[4] & 7) << 8
                if start[0]: sweep = 0
                elif p and s:
                    sweep += 128/59.7275
                    while sweep >= p:
                        sweep -= p; n = f1 + (-(f1 >> s) if x[0] & 8 else f1 >> s)
                        if n < 2048: f1 = n
                f = f1
            level *= x[22] >> c & 1 # the emulator's NR52: is the channel on?
            hz = 524288/(f & 7 or .5)/2**((f >> 4) + 1) if c == 3 else (131072 if c < 2 else 65536)/(2048-f)
            out.append((level*((x[20] >> 4 & 7)+1)/8*(x[21] >> (4+c) & 1), level*((x[20] & 7)+1)/8*(x[21] >> c & 1), hz))
        old = x; yield out

def psg(gg):
    """the same for the bytes that GGSound wrote: the stereo port, then the PSG until the volume of the noise"""
    period, loss = [0]*3, [15]*4; noise = 0; latch = None
    for x in gg:
        for b in x[SIZE+1:]:
            r = b >> 5 & 3
            if b & 0x90 == 0x90: loss[r] = b & 15
            elif b & 0x80 and r == 3: noise = b & 3
            elif b & 0x80: period[r] = period[r] & 0x3f0 | b & 15; latch = r
            else: period[latch] = period[latch] & 15 | (b & 63) << 4
            if b >= 0xf0: break
        level = [0 if a == 15 else 10**(-a/10) for a in loss]; hz = [3579545/32/(n or 1) for n in period] + [3579545/512/2**noise]
        yield [(level[c]*(x[SIZE] >> (4+c) & 1), level[c]*(x[SIZE] >> c & 1), hz[c]) for c in range(4)]

def heard(sb, gg, first):
    """differences between the two, in words. The clocks of the envelopes and of the sweep do not tick at the same time within a frame"""
    wrong = {}; loud = [[] for _ in range(4)]; A, B = list(gameboy(sb, gg)), list(psg(gg)); ideal = lambda hz: 3579545/32/hz
    def note(what, i): wrong.setdefault(what, []).append(i)
    for i in range(first, min(len(A), len(B))-1):
        for c in range(4):
            near = [A[k][c] for k in (i-1, i, i+1)]
            for side in (0, 1): # softer than .09: the PSG has no such volume
                if B[i][c][side] > .09 and not any(x[side] for x in near): note(f'channel {c+1} should be silent', i)
                if B[i][c][side] == 0 and all(x[side] > .09 for x in near): note(f'channel {c+1} is silent', i)
            p, q = max(A[i][c][:2]), max(B[i][c][:2])
            if p <= .09 or not q: continue
            loud[c].append(20*math.log10(q/p))
            if c < 3 and A[i][c][2] < 12000:
                n = [ideal(x[2]) for x in near]
                while max(n) >= 1023.5: n = [x/2 if x >= 1023.5 else x for x in n]
                if not min(n)-1.1 < ideal(B[i][c][2]) < max(n)+1.1: note(f'channel {c+1} is out of tune', i)
    out = [f'{k} {len(v)}x, first in frame {v[0]-first+3}' for k, v in wrong.items() if len(v) > 2]
    for c, l in enumerate(loud):
        if len(l) > 9 and abs(sum(l)/len(l) + 4*(c == 2)) > 1.5: out.append(f'channel {c+1} is {sum(l)/len(l):.1f} dB louder')
    return out

if __name__ == '__main__':
    kind, only = (sys.argv[1:] + ['all', ''][len(sys.argv)-1:])[:2]; pids = []
    for k in ('sb', 'gg') if 'AGAIN' not in os.environ else ():
        pid = os.fork()
        if not pid:
            t = Sound(k); R = {}
            for w in tests(t.sym):
                if kind in (w[1], 'all') and only.lower() in w[0].lower(): R[w[0]] = listen(t, w, 12000 if w[1] == 'music' else 1500)
            (OUT/f'sound_{kind}_{k}.pkl').write_bytes(pickle.dumps((t.sym, R))); os._exit(0)
        pids.append(pid)
    assert not any([os.waitpid(p, 0)[1] for p in pids]), 'a game crashed'
    (sa, A), (sb, B) = (pickle.loads((OUT/f'sound_{kind}_{k}.pkl').read_bytes()) for k in ('sb', 'gg'))
    F = fields(sa); assert F == fields(sb); move = pointers(sa, sb); bad = 0; bank = sa['wAudioROMBank'][1]-0xc001+23
    P = [o+i for n, o, s in F if n in ('wChannelCommandPointers', 'wChannelReturnAddresses') for i in range(0, 16, 2)] + [o for n, o, s in F if n == 'wSfxHeaderPointer']
    def port(x):
        """a frame of the original as the port should have it"""
        x = bytearray(x)
        for r, m in MASK.items(): x[r-16] &= m
        for o in P:
            le = o != P[-1]; p = x[o] | x[o+1] << 8 if le else x[o+1] | x[o] << 8; p = move(x[bank], p); x[o:o+2] = p.to_bytes(2, 'little' if le else 'big')
        return bytes(x)
    for name, (base, a) in A.items():
        raw = a, B[name][1]; a = [port(x) for x in a]; b = []
        for x in B[name][1]:
            x = bytearray(x[:SIZE])
            for r, m in MASK.items(): x[r-16] &= m
            b.append(bytes(x))
        swept = []; on = False # the port writes the result of a sweep in the shadows of the volume and the frequency: they differ until the next note
        for x in raw[1]: on = bool(x[0] & 0x70 and x[0] & 7) or on and not x[4] >> 7; swept.append(on)
        best = None
        for d in range(-3, 4):
            two = [(i, a[i], b[i+d]) for i in range(max(base+3, -d), min(len(a), len(b)-d))] # before that: the old music
            n = [(i, x, y) for i, x, y in two if x != y and not (swept[i+d] and x[:2]+x[5:] == y[:2]+y[5:])]; bytes_ = sum(p != q for _, x, y in n for p, q in zip(x, y))
            if best is None or bytes_ < cost: best = d, n, len(two); cost = bytes_
        d, n, total = best; words = []; diff = {}
        for i, x, y in n:
            for f, o, s in F:
                if x[o:o+s] != y[o:o+s]: diff.setdefault(f, [0, i-base, x[o:o+s].hex(), y[o:o+s].hex()])[0] += 1
        if n: words.append(f'{len(n)} of {total} frames differ (delay {d}): ' + ', '.join(f'{f} {v[0]}x, first in frame {v[1]}: {v[2]} {v[3]}' for f, v in list(diff.items())[:6]))
        if abs(len(a)-len(b)) > 3: words.append(f'it lasts {len(a)} and {len(b)} frames')
        s = max(0, -d); words += heard(raw[0][s:], raw[1][s+d:], base-s+3)
        if words: bad += 1; print(name + ':', '; '.join(words), flush=True)
    print(f'{len(A)-bad} of {len(A)} sounds are the same, {sum(len(x[1]) for x in A.values())} frames'); sys.exit(bad > 0)
