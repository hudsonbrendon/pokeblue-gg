"""Yellow: battles, animations and pictures. See src/edits.py for the format."""
import re

EDITS = [
    # the ghost of the Tower is drawn without a mon header: tell where its picture is
    ('engine/battle/init_battle.asm', ('\tld [hl], b\n', 2, 'd1ca0859'), """;= 1
	ld a, BANK(GhostPic)
	ld [wMonHPicBank], a
;= 2
"""),
    # the head of the player's picture becomes sprites: from VRAM, there are no decompression buffers
    ('engine/battle/core.asm', ('\tld a, BANK("Sprite Buffers")\n', 4, 'def19515'), """;= 3
	ld de, vBackPic
"""),
    ('engine/battle/core.asm', '\tcall CopyVideoData\n\tcall CloseSRAM\n', '\tcall CopyVideoData\n'),
    # the balls of Focus Energy have the colours of the mon they surround
    ('engine/battle/animations.asm', '\tld a, $3\n\tld [wBattleObjPalID], a\n', '\tld a, OAM_SUB_1 * 2\n\tld [wBattleObjPalID], a\n'),
    # the sprites cover the ghost before it leaves the background: 36 tiles to upload
    ('engine/battle/ghost_marowak_anim.asm', '\thlcoord 12, 0\n', '\tld c, PIC_SIZE / 8 + 1 ; as long as the original takes to copy them\n\tcall DelayFrames\n\thlcoord 12, 0\n'),
]

SKIP = [
    ('engine/battle/core.asm', ('\tld [hl], b\n', 2, 'd1ca0859')), # it is in init_battle.asm
    ('engine/battle/core.asm', ('\tld a, RAMG_SRAM_ENABLE\n', 6, '04b04608')),
    ('engine/battle/core.asm', ('\tcall CopyVideoData\n', 3, 'cc65affc')),
    ('engine/battle/animations.asm', ('\tld a, d\n', 5, 'c75a00aa')), # see BattleAnimWriteOAMEntry
    ('data/pokemon/mew.asm', ('MewPicFront:: INCBIN "gfx/pokemon/front/mew.pic"\n', 2, '10307537')),
]

def transform(files):
    # Animations choose one of 8 palettes of the Game Boy Color from the position of each sprite. Here the colour is that of
    # the type of the move (GGMoveColour) and those bits mean something else
    f = 'engine/battle/animations.asm'; t = files[f]
    for n, old, new in (
        (8, r'\tcp (?:40|88)\n\tjr c, (\.keepPalette\d)\n(?:\t.*\n)+?\1\n', ''),
        (3, r'\tld a, \$\d\n\tld \[wBattleObjPalID\], a\n(?!\tld a, \[wSpiral)', ''),
        (3, r'\tld b, a\n\tld a, \[wBattleObjPalID\]\n\tor b\n(?!\tld \[de\], a\n\tinc de\n\tdec c)', ''),
        (1, r'(?<=\.storeFlags1\n)\tld a, \[wBattleObjPalID\]\n\tor b\n', '\tld a, b\n'),
        (1, r'\tld a, \[wBattleObjPalID\]\n(?=\tld \[hli\], a ; attribute\n)', '\txor a\n'),
    ):
        t, k = re.subn(old, new, t); assert k == n, (k, n, old)
    files[f] = t
    # no palettes to convert: GGPalettes looks at the registers itself
    for f in files:
        if f.startswith('engine/battle/') or f == 'engine/gfx/screen_effects.asm':
            files[f] = re.sub(r'\tcall UpdateCGBPal_\w+\n', '', files[f])
