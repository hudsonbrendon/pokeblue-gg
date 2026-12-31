"""Yellow: home and the overworld engine. See src/edits.py for the format."""
MOVED = [ # out of bank 0
    (('\tld a, [wMapViewVRAMPointer]\n', 9, '41f8ee48'), """	push bc
	ld bc, $40
	call GGMoveMapView
	pop bc
"""),
    (('\tld a, [wMapViewVRAMPointer]\n', 9, '2166406d'), """	push bc
	ld bc, -$40
	call GGMoveMapView
	pop bc
"""),
    (('\tldh a, [hSCY]\n', 3, 'ea8acc75'), '\tcall GGScrollMapY ; update background scroll Y\n'),
]

EDITS = [('engine/overworld/advance_player_sprite.asm', *e) for e in MOVED] + [
    ('home/overworld.asm', ('\tld a, [wTilesetBank]\n', 2, 'd23ba000'), """;= 1
	jp GGLoadTileset
"""),
    # a saved game goes on with the header in RAM, but its wild monsters are not in the save (edits_memory.py)
    ('home/overworld.asm', '\tbit BIT_NO_PREVIOUS_MAP, b\n\tret nz\n', """	bit BIT_NO_PREVIOUS_MAP, b
	jr z, .newMap
	callfar LoadWildData
	ret
.newMap
"""),
    # a bug of the game reads up to 256 pairs from a row of this table: in the cartridge it is the end of the bank,
    # so that the second switch is nearly always in trash can 0
    ('main.asm', 'INCLUDE "engine/events/hidden_events/vermilion_gym_trash2.asm"\n', """INCLUDE "engine/events/hidden_events/vermilion_gym_trash2.asm"
	ds 13 * 9 + 1 + 2 * 256 - 15 * 9, 0
"""),
    # the loop waits for two frames and has to do its work in one. With many sprites it does not always fit: if a frame passed
    # during the work do not wait for another one, or everybody walks slower. DelayFrame sets the flag again when it returns
    ('home/overworld.asm', 'OverworldLoop::\n\tcall DelayFrame\n', 'OverworldLoop::\n\tcall GGLoopDelay\n'),
    # but on the Game Boy the first turn of a step, which reads the map, always takes three frames: the frame that passes here does not count
    ('engine/overworld/advance_player_sprite.asm', '\tcall LoadCurrentMapView\n', """	ldh a, [hVBlankOccurred]
	push af
	call LoadCurrentMapView
	pop af
	ldh [hVBlankOccurred], a
"""),
    ('home/vblank.asm', 'DelayFrame::\n', """GGLoopDelay::
	ldh a, [hVBlankOccurred]
	and a
	ret z
DelayFrame::
"""),
    ('home/vblank.asm', '\tjr nz, .halt\n\tret\n', """	jr nz, .halt
	inc a
	ldh [hVBlankOccurred], a
	dec a ; what it always returns
	ret
"""),
]

SKIP = [('home/overworld.asm', e[0]) for e in MOVED] + [
    ('home/overworld.asm', ('\tld a, [wTilesetBank]\n', 2, '3417cfe6')),
]
