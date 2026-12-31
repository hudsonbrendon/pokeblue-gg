"""Yellow: palettes, and the code for the Game Boy Color goes away. See also src/colors.py, gg/color.asm and patch/colour.asm"""
import re
import colors

EDITS = [
    ('main.asm', ('SECTION "BG Map Attributes (Debug)", ROMX\n', 13, '3160fca7'), ''),
    # two effects that make the white of the background gray: in colour they have to keep it, as on the Super Game Boy
    ('engine/battle/animations.asm', '[wOnSGB] ; running on SGB?', '[GGInColour]'),
    ('engine/battle/animations.asm', ('\tld a, [wOnSGB]\n', 5, 'b76d1d7e'), '\tld a, [GGInColour]\n;= 2-5\n'),
    # the arrows of the Rocket Hideout stay blue while the player spins: their tiles are loaded again (Z = tileset FACILITY)
    ('engine/overworld/spinners.asm', '\n.gotSpinnerArrows\n', '\n.gotSpinnerArrows\n\tld a, 0\n\tjr nz, .sub\n\tld a, 2\n.sub\n\tpush hl\n\tcall GGSetPlanes\n\tpop hl\n'),
    ('engine/overworld/spinners.asm', '\tjr nz, .loop\n\tret\n', '\tjr nz, .loop\n\txor a\n\tjp GGSetPlanes\n'),
]

def transform(files):
    for f in files: files[f] = re.sub(r'\tcall UpdateCGBPal_\w+\n', '', files[f])
    # the background map has no attributes
    for f in ('engine/gfx/bg_map_attributes.asm', 'data/cgb/bg_map_attributes.asm'): del files[f]
    f = 'engine/battle/animations.asm'
    files[f] = re.sub(r'(?:; update BGMap attributes\n)?\tldh a, \[hOnCGB\]\n\tand a\n\tjr z, (\.\w+)\n\tld c, \d+\n\tfarcall LoadBGMapAttributes\n\1\n', '', files[f])
    # the palettes of the Game Boy Color, instead of the pale ones of the Super Game Boy, whose black is a gray
    f = 'data/sgb/sgb_palettes.asm'
    files[f] = 'SuperPalettes::' + files[f].partition('CGBBasePalettes:')[2]
    for name, c in colors.CGB.items():
        new = '\tGGRGB ' + ', '.join(','.join(map(str, s)) for s in c) + f' ; {name}\n'
        files[f], n = re.subn(rf'\tGGRGB .*; {name}\n', new, files[f]); assert n == 1, name
    left = [f for f, t in files.items() if re.search(r'UpdateCGBPal_|LoadBGMapAttributes|CGBBasePal|_SendSGBPacket|\bSendSGBPacket\b|wCGB', t)]
    assert not left, left
