"""Yellow: Pikachu behind the player, his portrait, the objects of the maps."""
import re

SKIP = [('engine/gfx/sprite_oam.asm', ('\tld a, [hl]\n', 8, '4595ece2'))]

EDITS = [
    # the bits that select a palette of the Game Boy Color select one of ours here (OAM_SUB)
    ('constants/oam_constants.asm', 'DEF OAM_HIGH_PALS EQU 1 << 2', 'DEF OAM_HIGH_PALS EQU 0'),
    # attributes: see the same lines of Red in src/edits.py. The table has the attributes last
    ('engine/gfx/sprite_oam.asm', ('\tld a, [hl]\n', 12, '964fdcc2'), """	ldh a, [hSpritePriority]
	bit BIT_SPRITE_UNDER_GRASS, [hl]
	jr nz, .lowerHalf
	res 3, a ; OAM_GRASS
.lowerHalf
	ld b, a
;= 1
	and $f0
	or b
;= 12
"""),
    # his picture ID was that of a boulder; only GGSpritePalettes looks at it
    ('engine/pikachu/pikachu_follow.asm', '\tld a, $49\n', '\tld a, SPRITE_PIKACHU\n'),
    # and the player has his colour while he surfs on him
    ('home/overworld.asm', '\tld b, BANK(SurfingPikachuSprite)\n', """	ld a, SPRITE_PIKACHU
	ld [wSpritePlayerStateData1PictureID], a
	ld b, BANK(SurfingPikachuSprite)
"""),
    ('home/overworld.asm', '\tld [wPlayerState], a\n\tld b, BANK(RedSprite)\n', """	ld [wPlayerState], a
	ASSERT SPRITE_RED == 1
	inc a
	ld [wSpritePlayerStateData1PictureID], a
	ld b, BANK(RedSprite)
"""),
]

def transform(files):
    # the pictures of the portrait: 25 tiles row by row instead of a compressed picture, column by column
    f = 'gfx/pikachu.asm'
    files[f], n = re.subn(r'\.pic"', '.2bpp"', files[f]); assert n == 23, n
    label = 'PikachuScared1GFX::\n' # 16240 bytes before it
    assert files[f].count(label) == 1
    files[f] = files[f].replace(label, 'SECTION "Pikachu Graphics 3", ROMX\n\n'+label)
    f = 'data/pikachu/pikachu_pic_animation.asm'
    files[f], n = re.subn(r'(\tpikapicanimgfx) -1,', r'\1 25,', files[f]); assert n == 23, n
    f = 'data/pikachu/pikachu_pic_tilemaps.asm'
    for l in ('PikaAnimTilemap_1:\n', 'PikaAnimTilemap_42:\n', 'PikaAnimTilemap_23:\n'):
        assert files[f].count(l) == 1, l
    files[f] = files[f].replace('PikaAnimTilemap_1:\nPikaAnimTilemap_42:\n', 'PikaAnimTilemap_Columns: ; unreferenced\n')
    files[f] = files[f].replace('PikaAnimTilemap_23:\n', 'PikaAnimTilemap_1:\nPikaAnimTilemap_42:\nPikaAnimTilemap_23:\n')
