"""Yellow: opening, title screen, credits and diploma. See src/edits.py for the format."""
import re

SKIP = [
    # the credits have no window and scroll the whole screen: nothing to split
    ('engine/movie/credits.asm', ('\tldh a, [rWX]\n', 5, 'e6c35217')),
    ('engine/movie/credits.asm', '\tldh [rSCX], a\n'),
    ('engine/movie/title.asm', '\tldh [rSCX], a\n'),
    ('engine/movie/title2.asm', '\tldh [rSCX], a\n'),
    # another list of tiles, see below
    ('engine/movie/title.asm', ('\tcall LoadScreenTilesFromBuffer2\n', 2, '4e7fb399')),
    # no player on the diploma
    ('engine/events/diploma.asm', ('\tcall Delay3\n', 3, 'c5c1a95b')),
]

EDITS = [
    # the title screen of Red, unused
    ('main.asm', 'INCLUDE "engine/movie/title_rb.asm"\n', ''),
    ('engine/movie/title.asm', ('.printerDebug ; unreferenced\n', 19, '5f1215e1'), ''),
    ('engine/movie/title.asm', '\tcall FillSpriteBuffer0WithAA\n', ''),
    ('engine/movie/title.asm', ('\tcall LoadScreenTilesFromBuffer2\n', 2, '4e7fb399'), """;= 1
	ld hl, TitleScreenTilePalettes
	call GGPaintTiles
;= 2
"""),
    # the eyes are sprites: they wait for the rest of Pikachu
    ('engine/movie/title.asm', '\tld c, 36\n', """	call Delay3
	callfar TitleScreen_PlacePikachuEyes
	ld c, 36 - 3
"""),
    # a new picture of Pikachu is up to 30 sprites to upload, more than a frame with the rest of the work. If a frame
    # passed during the work do not wait for another one, or the animation falls behind the music
    ('engine/movie/intro_yellow.asm', '\tcall DelayFrame\n\tjr .loop\n', """	ldh a, [hVBlankOccurred]
	and a
	call nz, DelayFrame
	ld a, 1
	ldh [hVBlankOccurred], a
	jr .loop
"""),
    # loading a scene takes 4 frames less than on the Game Boy: keep the white pause, the music goes on
    ('engine/movie/intro_yellow.asm', '\tcall DelayFrame\n\tcall DelayFrame\n\tcall DisableLCD\n', """	ld c, 2 + 4
	call DelayFrames
	call DisableLCD
"""),
    # the angry eyes have only their upper halves, see YellowIntro_MakeEyes
    ('data/sprite_anims/intro_oam.asm', '\tdbw $f4, .OAMData_PikachuEyes ', '\tdbw $f4, .OAMData_AngryEyes '),
    ('data/sprite_anims/intro_oam.asm', ('.OAMData_PikachuEyes:\n', 10, '38295aea'), """;= 1-10

.OAMData_AngryEyes:
	db 4
;= 3-4
;= 7-8
"""),
    # the bank of the opening and of the surfing game was full: 4 KB of tiles go elsewhere
    ('gfx/yellow_intro.asm', 'YellowIntroGraphics2:', 'PUSHS\nSECTION "Yellow Intro Graphics", ROMX\nYellowIntroGraphics2:'),
    ('gfx/yellow_intro.asm', 'YellowIntroGraphics2End::\n', 'YellowIntroGraphics2End::\nPOPS\n'),
    # GGMapRows puts the background in front of the sprites: the small stars fall behind the lower bar
    ('engine/movie/splash.asm', '; Make Gamefreak logo flash.\n', """	ld a, $10
	ld [gMapFlags], a
	ld a, PAL_REDMON
	ld [gPals + 4], a

; Make Gamefreak logo flash.
"""),
    # The colours of the Game Boy Color: three of the four palettes for the small stars, that of the logo for the
    # big one. Only one palette can use OBP1, so the logo and the stars exchange OBP0 and OBP1. See also transform()
    ('engine/movie/splash.asm', '\tcall LoadShootingStarGraphics\n', """	call LoadShootingStarGraphics
	ld hl, gPals + 4
	ld a, PAL_GAMEFREAK
	ld [hli], a
	ld [hl], PAL_VIRIDIAN
	inc hl
	ld [hl], PAL_BLUEMON
	inc hl
	ld [hl], a
	ld [gPalDirty], a
"""),
    ('engine/movie/splash.asm', '\tld a, $f9\n\tldh [rOBP0], a\n\tld a, $a4\n', '\tld a, $a4\n\tldh [rOBP0], a\n\tld a, $f9\n'),
    ('engine/movie/splash.asm', '\tld hl, rOBP0\n', '\tld hl, rOBP1\n'),
    ('engine/movie/splash.asm', '\tldh a, [rOBP1]\n\txor %10100000\n\tldh [rOBP1], a\n', '\tldh a, [rOBP0]\n\txor %10100000\n\tldh [rOBP0], a\n'),
    ('engine/movie/splash.asm', '\tand $f0\n\tor b\n', """	ld a, b ; 4 (orange) and 5 (red), 6 (green), 7 (blue) -> object palette 0, 1, 2
	sub 5
	jr nc, .starPalette
	xor a
.starPalette
	add a
	or OAM_PRIO
"""),
    # what is left of the copy between the decompression buffers
    *[(f, '\tld a, BANK("Sprite Buffers")\n\tcall OpenSRAM\n\tcall CloseSRAM\n', '')
      for f in ('engine/movie/hall_of_fame.asm', 'engine/movie/oak_speech/oak_speech.asm')],
]

def transform(files):
    f = 'engine/movie/splash.asm' # the logo uses OBP1, the big star OBP0
    files[f], n = re.subn(r'(\tdbsprite .*, \$(?:8[d-f]|9[0-3]), )0\n', r'\1OAM_PAL1\n', files[f]); assert n == 7, n
    files[f], n = re.subn(r'OAM_PAL1 \| OAM_HIGH_PALS', '0', files[f]); assert n == 4, n
