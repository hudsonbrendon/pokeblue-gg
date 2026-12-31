; The portrait window: 5x5 pictures drawn with the tiles of the font, $80-$fc.
;@@ engine/pikachu/pikachu_pic_animation.asm StarterPikachuEmotionCommand_pikapic 2d57d8d6
;= 1-15
; The map uses the four background palettes, so the portrait takes the one of OBP1 (sprites with it, or with the
; colours of Pikachu in color.asm, are behind the window): planes 2 and 3 of its tiles are 3, and GGMapRows selects
; the palettes of the sprites for tiles $80-$ff on the rows that have $80 in gRowSub.
.RunPikapic:
	call PlacePikapicTextBoxBorder
	ldh a, [rOBP1]
	push af
	ldh a, [rBGP] ; all four shades, and dark in a dark cave
	ldh [rOBP1], a
	ld a, PAL_PIKACHU_PORTRAIT ; Yellow has one for it
	ld [gPals + 7], a
	ld a, $80
	ld [gPalDirty], a
	ld hl, gRowSub + 6
	ld b, 5
.row
	ld [hli], a
	djnz .row
; the last call clears gRowSub and brings the palettes of the map back
;= 19-23
	pop af
	ldh [rOBP1], a
; the picture is not a source for sprites. Those of the map are loaded again when the text closes
	ld hl, gObjSrc
	ld de, 4
	ld b, OBJ_SOURCES
.forget
	bit 7, [hl]
	inc hl
	jr z, .low
	ld [hl], d
.low
	add hl, de
	djnz .forget
	ret
;@@ engine/pikachu/pikachu_pic_animation.asm PikaPicAnimCommand_loadgfx 2828eff4
;= 1-17
	call RequestPikaPicAnimGFX
;= 27-33
;@@ engine/pikachu/pikachu_pic_animation.asm RequestPikaPicAnimGFX 0c228226
;= 1-9
	push hl
	ld a, 3
	call GGSetPlanes
	pop hl
	call CopyVideoDataAlternate
	xor a
	call GGSetPlanes
;= 12-13
;@@ engine/pikachu/pikachu_pic_animation.asm DecompressRequestPikaPicAnimGFX 1bca619f
;@@ engine/pikachu/pikachu_pic_animation.asm PikaPicAnimCommand_thunderbolt 73a32087
;= 1-58
	ldh [rOBP1], a ; the portrait
;= 60-61
;@@ engine/overworld/map_sprites.asm LoadMapSpriteTilePatterns d9e2cd98
LoadMapSpriteTilePatterns:
; Backwards: the last source that is added to gObjSrc is the first one that is found, and the first
; slot is Pikachu, who changes tiles all the time.
	ld a, 10
.loop
	ldh [hVRAMSlot], a
	call LoadStillTilePattern
	ldh a, [hVRAMSlot]
	cp 9
	call c, LoadWalkingTilePattern
	ldh a, [hVRAMSlot]
	sub 1
	jr nc, .loop
	ret
;@@ engine/gfx/mon_icons.asm UnusedPartyMonSpriteFunction 56118fba
;@@ engine/gfx/mon_icons.asm LoadMonPartySpriteGfxWithLCDDisabled 0cea1a49
;@@ engine/gfx/mon_icons.asm LoadMonPartySpriteGfx 29a54347
LoadMonPartySpriteGfx:
LoadMonPartySpriteGfxWithLCDDisabled:
; as in patch/engine.asm: the table is the source, 15 entries for each frame
	ASSERT (MonPartySpritePointersEnd - MonPartySpritePointers) == 30 * 5
	ld bc, (BANK(MonPartySpritePointers) | $c0) << 8 | $7c
	ld de, MonPartySpritePointers
	ld hl, vSprites
	jp GGAddObjSource
