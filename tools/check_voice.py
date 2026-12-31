#!/usr/bin/env python3
"""Pikachu's voice: runs PlayPikachuSoundClip of the original and of the port on two small CPU models that count cycles, and
compares every sample: same bits, same rate, same length. Usage: GAME=yellow tools/check_voice.py [port.gg port.sym]"""
import os, pathlib, sys
R = pathlib.Path(os.environ.get('REPO', pathlib.Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(R/'tools')); os.environ.setdefault('GAME', 'yellow')
from game import *
GB_HZ, GG_HZ = 4194304, 3579545

def symbols(p): return {q[1]: (int(q[0].split(':')[0], 16), int(q[0].split(':')[1], 16)) for l in p.read_text().split('\n') if len(q := l.split(' ')) == 2 and ':' in q[0]}

class CPU:
    """only the instructions that these routines use; anything else stops with an error"""
    def __init__(s, rom, sym, gg, e):
        s.rom, s.sym, s.gg, s.t, s.log = rom, sym, gg, 0, []
        s.ram = bytearray(65536); s.r = dict(a=0, b=0, c=0, d=0, e=e, h=0, l=0); s.z = s.cy = 0; s.sp = 0xdff0
        s.bank, s.pc = sym['PlayPikachuSoundClip']; s.home = {sym[n][1]: n for n in ('DelayFrame',)}; s.wait = 0; s.ram[sym['hLoadedROMBank'][1]] = s.bank
        s.push(0xffff)
        while s.pc != 0xffff: s.step()
    def rd(s, a): return s.ram[a] if a >= 0x8000 else s.rom[a if a < 0x4000 else s.bank*0x4000 + a - 0x4000]
    def wr(s, a, v):
        if a == (0xfffe if s.gg else 0x2000): s.bank = v; return
        assert a >= 0xa000, f'write to {a:04x}'
        s.ram[a] = v; s.log.append((s.t, a, v))
    def push(s, v): s.sp -= 2; s.ram[s.sp:s.sp+2] = v.to_bytes(2, 'little')
    def pop(s): v = int.from_bytes(s.ram[s.sp:s.sp+2], 'little'); s.sp += 2; return v
    def f(s): v = s.rd(s.pc); s.pc += 1; return v
    def ff(s): return s.f() | s.f() << 8
    def pair(s, i): h, l = ('bc', 'de', 'hl')[i]; return s.r[h] << 8 | s.r[l]
    def setp(s, i, v): h, l = ('bc', 'de', 'hl')[i]; s.r[h], s.r[l] = v >> 8 & 255, v & 255
    def get(s, i): return s.rd(s.pair(2)) if i == 6 else s.r['bcdehl?a'[i]]
    def put(s, i, v): s.wr(s.pair(2), v) if i == 6 else s.r.__setitem__('bcdehl?a'[i], v)
    def alu(s, k, v):
        a = s.r['a']; x = [a+v, a+v+s.cy, a-v, a-v-s.cy, a & v, a ^ v, a | v, a-v][k]
        s.cy = int(x > 255 or x < 0); s.z = int(x & 255 == 0)
        if k != 7: s.r['a'] = x & 255
    def step(s):
        g = s.gg
        if s.pc in s.home: s.wait += 1; s.pc = s.pop(); return
        op = s.f(); x, y, z = op >> 6, op >> 3 & 7, op & 7; T = lambda gb, gg: setattr(s, 't', s.t + (gg if g else gb))
        cond = lambda c: (not s.z, s.z, not s.cy, s.cy)[c]
        if op in (0x00, 0xf3, 0xfb): T(4, 4)
        elif op == 0x2f: s.r['a'] ^= 255; T(4, 4)
        elif op == 0xcb:
            o = s.f(); i = o & 7; v = s.get(i); assert i != 6
            if o >> 3 == 4: s.cy = v >> 7; v = v << 1 & 255   # sla
            elif o >> 3 == 7: s.cy = v & 1; v >>= 1           # srl
            else: raise SystemExit(f'cb {o:02x} at {s.bank:02x}:{s.pc-2:04x} gg={s.gg}')
            s.z = int(v == 0); s.put(i, v); T(8, 8)
        elif g and op == 0x10:
            d = s.f(); s.r['b'] = s.r['b'] - 1 & 255; T(0, 13 if s.r['b'] else 8)
            if s.r['b']: s.pc += d - 256*(d > 127)
        elif g and op == 0xd3: p = s.f(); T(0, 11); s.log.append((s.t, p, s.r['a']))
        elif g and op == 0xdb: s.f(); T(0, 11)
        elif g and op == 0xed:
            assert s.f() == 0xb3
            while True:
                s.log.append((s.t + 16, s.r['c'], s.rd(s.pair(2)))); s.setp(2, s.pair(2) + 1); s.r['b'] = s.r['b'] - 1 & 255; T(0, 21 if s.r['b'] else 16)
                if not s.r['b']: break
        elif g and op == 0x32: a = s.ff(); T(0, 13); s.wr(a, s.r['a'])
        elif g and op == 0x3a: s.r['a'] = s.ram[s.ff()]; T(0, 13)
        elif not g and op == 0xe0: T(12, 0); s.wr(0xff00 + s.f(), s.r['a'])
        elif not g and op == 0xf0: s.r['a'] = s.ram[0xff00 + s.f()]; T(12, 0)
        elif not g and op == 0xea: a = s.ff(); T(16, 0); s.wr(a, s.r['a'])
        elif not g and op == 0xfa: s.r['a'] = s.ram[s.ff()]; T(16, 0)
        elif not g and op in (0x22, 0x2a):
            a = s.pair(2); T(8, 0)
            if op == 0x22: s.wr(a, s.r['a'])
            else: s.r['a'] = s.rd(a)
            s.setp(2, a + 1)
        elif op in (0x18, 0x20, 0x28, 0x30, 0x38):
            d = s.f(); ok = op == 0x18 or cond(y - 4); T(12 if ok else 8, 12 if ok else 7)
            if ok: s.pc += d - 256*(d > 127)
        elif x == 0 and z == 1 and y < 6: 
            if y & 1: v = s.pair(2) + s.pair(y >> 1); s.cy = v >> 16; s.setp(2, v); T(8, 11)
            else: s.setp(y >> 1, s.ff()); T(12, 10)
        elif x == 0 and z == 3 and y < 6: s.setp(y >> 1, s.pair(y >> 1) + (-1 if y & 1 else 1)); T(8, 6)
        elif x == 0 and z in (4, 5): v = s.get(y) + (1 if z == 4 else -1) & 255; s.put(y, v); s.z = int(v == 0); T(4 if y != 6 else 12, 4 if y != 6 else 11)
        elif x == 0 and z == 6: v = s.f(); s.put(y, v); T(8 if y != 6 else 12, 7 if y != 6 else 10)
        elif op in (0x12,): T(8, 7); s.wr(s.pair(1), s.r['a'])
        elif op in (0x1a,): s.r['a'] = s.rd(s.pair(1)); T(8, 7)
        elif x == 1 and op != 0x76: m = 6 in (y, z); s.put(y, s.get(z)); T(8 if m else 4, 7 if m else 4)
        elif x == 2: s.alu(y, s.get(z)); T(8 if z == 6 else 4, 7 if z == 6 else 4)
        elif x == 3 and z == 6: s.alu(y, s.f()); T(8, 7)
        elif op == 0xcd: a = s.ff(); s.push(s.pc); s.pc = a; T(24, 17)
        elif op == 0xc9: s.pc = s.pop(); T(16, 10)
        elif op == 0xc3: s.pc = s.ff(); T(16, 10)
        elif x == 3 and z == 2 and y < 4: a = s.ff(); ok = cond(y); s.pc = a if ok else s.pc; T(16 if ok else 12, 10)
        elif x == 3 and z == 0 and y < 4: ok = cond(y); s.pc = s.pop() if ok else s.pc; T(20 if ok else 8, 11 if ok else 5)
        elif x == 3 and z == 5: s.push(s.pair(y >> 1) if y < 6 else s.r['a'] << 8 | s.z << 1 | s.cy); T(16, 11)
        elif x == 3 and z == 1:
            v = s.pop(); T(12, 10)
            if y < 6: s.setp(y >> 1, v)
            else: s.r['a'], s.z, s.cy = v >> 8, v >> 1 & 1, v & 1
        else: raise SystemExit(f'{op:02x} at {s.pc-1:04x}: not in this model')

def main(gg=OUT/f'poke{GAME}.gg', sym=OUT/f'poke{GAME}.sym'):
    a = symbols(REF/f'poke{GAME}.sym'); b = symbols(pathlib.Path(sym)); ra = (REF/f'poke{GAME}.gbc').read_bytes(); rb = pathlib.Path(gg).read_bytes()
    n = len(ra[a['PikachuCriesPointerTable'][0]*0x4000 + a['PikachuCriesPointerTable'][1] - 0x4000:][:126])//3; worst = [0]*4
    for e in range(n):
        x, y = CPU(ra, a, False, e), CPU(rb, b, True, e); assert x.wait == y.wait == 3
        X = [(t/GB_HZ, int(v > 0)) for t, p, v in x.log if p == 0xff1c][1:]                # rAUD3LEVEL; the first one is the set-up
        V = [(t/GG_HZ, v & 15) for t, p, v in y.log if p == 0x7f and v >> 4 == 13]         # volume of tone 2
        assert [v for _, v in V[:15]] == [*range(15, 0, -1)] and [v for _, v in V[-15:]] == [*range(1, 16)], (V[:15], V[-15:])
        Y = [(t, int(v == 0)) for t, v in V[15:-15]]; assert {v for _, v in V[15:-15]} <= {0, 15}
        W = [v & 15 for t, p, v in y.log if p == 0x7f and v >> 4 == 11]; assert W == [15] + [3 if v else 15 for _, v in Y] + [15] # tone 1: the same, softer
        assert [v for _, v in X] == [v for _, v in Y] and len(X) % 8 == 0, f'clip {e+1}: other samples'
        dx, dy = X[-1][0]-X[0][0], Y[-1][0]-Y[0][0]; rate = (len(X)-1)/dx, (len(Y)-1)/dy
        jit = max(abs((p[0]-X[0][0]) - (q[0]-Y[0][0])*dx/dy) for p, q in zip(X, Y)); tot = x.t/GB_HZ, y.t/GG_HZ
        worst = [max(p, q) for p, q in zip(worst, (abs(rate[1]/rate[0]-1), jit, abs(tot[1]/tot[0]-1), tot[0]))]
        if e < 3: print(f'clip {e+1}: {len(X)} samples, {rate[0]:.1f} and {rate[1]:.1f} per second, {dx:.4f} and {dy:.4f} s, routine {tot[0]:.4f} and {tot[1]:.4f} s')
    print(f'{n} clips: rate within {worst[0]*100:.4f}%, samples within {worst[1]*1e6:.2f} us of their place, whole routine within {worst[2]*100:.3f}%, longest {worst[3]:.2f} s')

if __name__ == '__main__': main(*sys.argv[1:])
