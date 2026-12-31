; The opening of Yellow, its title screen, the end credits, the trade and the diploma.
;@@ engine/movie/intro_yellow.asm AlternateSurfingPikachuSpritePalette ebaea537
; the parts of the picture that the blue palette does not suit
AlternateSurfingPikachuSpritePalette:
	ld de, .sprites
	jr YellowIntro_SetSpritePalettes
.sprites
	db LOW(wShadowOAMSprite08Attributes), LOW(wShadowOAMSprite14Attributes), LOW(wShadowOAMSprite16Attributes)
	db LOW(wShadowOAMSprite18Attributes), LOW(wShadowOAMSprite19Attributes), 0
;@@ engine/movie/intro_yellow.asm AlternateFlyingPikachuSpritePalette 622c5c5e
AlternateFlyingPikachuSpritePalette:
	ld de, .sprites
	jr YellowIntro_SetSpritePalettes
.sprites
	db LOW(wShadowOAMSprite18Attributes), LOW(wShadowOAMSprite19Attributes), LOW(wShadowOAMSprite20Attributes)
	db LOW(wShadowOAMSprite25Attributes), LOW(wShadowOAMSprite26Attributes), LOW(wShadowOAMSprite28Attributes), 0

YellowIntro_SetSpritePalettes:
	ld h, HIGH(wShadowOAM)
.loop
	ld a, [de]
	and a
	ret z
	inc de
	ld l, a
	set B_OAM_SUB, [hl]
	jr .loop

; wTileMap -> the map at de, with the display off
YellowIntro_CopyTileMap:
	hlcoord 0, 0
	ld b, SCREEN_HEIGHT
	di
	call GGMapRows
	ei
	ret
;@@ engine/movie/intro_yellow.asm YellowIntroScene2_PlaceGraphic 192269d9
YellowIntroScene2_PlaceGraphic:
	hlcoord 0, 0
	ld bc, SCREEN_AREA
	xor a
	call YellowIntro_FillMemory
	hlcoord 8, 6 ; column 20 of the map: Pikachu comes from the right
	ld de, SCREEN_WIDTH
;= 4-21
	ld de, vBGMap0 + TILEMAP_WIDTH - SCREEN_WIDTH
	jp YellowIntro_CopyTileMap
;@@ engine/movie/intro_yellow.asm YellowIntroScene3 ce2f8ab9
;= 1-11
	call YellowIntro_MaskCurrentAnimatedObjectStruct
;= 13-15
;@@ engine/movie/intro_yellow.asm YellowIntroScene4 27b36a61
;= 1-4
;= 31-42
;@@ engine/movie/intro_yellow.asm YellowIntroScene6 729546b9
;= 1-4
	call YellowIntro_PlaceSea
;= 26-34
;@@ engine/movie/intro_yellow.asm YellowIntroScene7 91c0cd20
;= 1-6
	ld a, [wYellowIntroSceneTimer]
	ld b, a
	ld a, 88
	sub b
	call YellowIntro_DrawSea
	ld a, LOW(wTempPic)
	ldh [hVBlankCopySource], a
	ld a, HIGH(wTempPic)
	ldh [hVBlankCopySource + 1], a
	xor a
	ASSERT LOW(vChars1) == 0
	ldh [hVBlankCopyDest], a
	ld a, HIGH(vChars1)
	ldh [hVBlankCopyDest + 1], a
	ld a, SEA_TILES
	ldh [hVBlankCopySize], a
	call DelayFrame ; the original needs two frames for each step of this scene
	ld a, 1
	ldh [hVBlankOccurred], a
	ret

;= 23-27
;@@ engine/movie/intro_yellow.asm YellowIntroScene10 c22104c0
YellowIntroScene10:
;= 2-6
	hlcoord 0, 0
	ld bc, SCREEN_AREA
	xor a
	call YellowIntro_FillMemory
	hlcoord 0, 0
	ld bc, SCREEN_WIDTH * 8
;= 13-14
	hlcoord 0, 8
;= 16-18
	hlcoord 12, 4
;= 20-22
	hlcoord 3, 7
;= 24-26
	ld de, vBGMap0
	call YellowIntro_CopyTileMap
;= 27-46
	ld bc, SCREEN_WIDTH
;= 48-53
;@@ engine/movie/intro_yellow.asm YellowIntroScene12 f125f369
YellowIntroScene12:
;= 2-6
	hlcoord 0, 0
	ld bc, SCREEN_AREA
;= 9-10
	hlcoord 0, 4
	ld bc, SCREEN_WIDTH * 10
;= 13-14
	hlcoord 5, 6
	ld de, SCREEN_WIDTH
;= 22-37
	hlcoord 4, 6
;= 39
	hlcoord 4, 7
;= 41
	hlcoord 5, 13
;= 43
	ld de, vBGMap0
	call YellowIntro_CopyTileMap
	call YellowIntro_MakeEyes
;= 44-52

; The sparks of the cheeks and the angry eyes would be 10 sprites on a line, so the lower halves of these eyes
; belong to the background: tiles $80-$83, with the yellow of the face instead of colour 0
YellowIntro_MakeEyes:
	ld hl, YellowIntroGraphics2 tile $f6
	ld de, wTempPic
	ld bc, 2 tiles
	ld a, BANK(YellowIntroGraphics2)
	call FarCopyData
	ld hl, wTempPic
	ld c, 2 * TILE_HEIGHT
.row
	ld a, [hli]
	or [hl]
	cpl
	dec hl
	or [hl]
	ld [hli], a
	inc hl
	dec c
	jr nz, .row
	ld de, vChars1
	di
	call .put
	ld a, 1
	ld [gTileFlip], a
	call .put
	xor a
	ld [gTileFlip], a
	ei
	ret
.put
	ld hl, wTempPic
	ld b, 2
	jp GGPutTiles

YellowIntro_PlaceEyes:
	hlcoord 7, 10 ; wTileMap still has the face
	ld a, $80
	ld [hli], a
	inc a
	ld [hl], a
	hlcoord 11, 10
	ld a, $83
	ld [hli], a
	dec a
	ld [hl], a
	ldh [hAutoBGTransferEnabled], a
	ret
;@@ engine/movie/intro_yellow.asm YellowIntroScene13 e0e8244a
YellowIntroScene13:
	ld a, [wYellowIntroSceneTimer]
	cp 40 ; after the last blink, before the eyes get angry. Both have the same lower halves
	call z, YellowIntro_PlaceEyes
;= 2-9
;@@ engine/movie/intro_yellow.asm YellowIntro_SpawnAnimatedObjectAndSavePointer 190ea778
YellowIntro_SpawnAnimatedObjectAndSavePointer:
; there is only one object at a time, so nobody needs the pointer
	jp SpawnAnimatedObject
;@@ engine/movie/intro_yellow.asm YellowIntro_MaskCurrentAnimatedObjectStruct 0a73a08e
YellowIntro_MaskCurrentAnimatedObjectStruct:
; the next scene starts with a white screen. Here a palette changes one frame later than on the Game Boy: do
; it now, or one picture would have no Pikachu
	call YellowIntro_BlankPalettes
	jp MaskAllAnimatedObjectStructs
;@@ engine/movie/intro_yellow.asm YellowIntro_PrepareNextScenePalette d89ddd15
YellowIntro_PrepareNextScenePalette:
; a = 0: Pikachu's palette for everything; 1: with the blue of the beach
	ld hl, .pikachu
	and a
	jr z, .copy
	ld hl, .beach
.copy
	ld de, gPals
	ld bc, 8
	call CopyData
	ld a, 1
	ld [gPalDirty], a
;= 4-20
; 4 for the background, 4 for the sprites. Background tiles $80-$ff (the kick) use the second one, and
; so do the sprites of YellowIntro_SetSpritePalettes
.pikachu
	db PAL_LOGO1, PAL_LOGO1, PAL_LOGO1, PAL_LOGO1, PAL_LOGO1, PAL_LOGO1, PAL_LOGO1, PAL_LOGO1
.beach
	db PAL_PIKACHUS_BEACH, PAL_LOGO1, PAL_PIKACHUS_BEACH, PAL_PIKACHUS_BEACH
	db PAL_PIKACHUS_BEACH, PAL_LOGO1, PAL_PIKACHUS_BEACH, PAL_PIKACHUS_BEACH
;@@ engine/movie/intro_yellow.asm YellowIntro_Copy8BitSineWave 248e1a01
; The original changes rSCY on every scanline: line L of the screen shows line L + wave of the map.
; The sea is the same tile everywhere, so here the wave moves inside the tiles: YellowIntro_DrawSea
; draws them again in each frame. Lines 40-127 repeat every 32, like the wave.
DEF SEA_TILES EQU 11
DEF SEA_FIRST EQU 17 ; first line with the wave
DEF SEA_END   EQU 129

YellowIntro_PlaceSea:
	hlcoord 0, 0
	ld de, .map
.row
	ld a, [de]
	inc de
	ld b, a
	ld a, [de]
	inc de
	push de
	ld d, a
	ld e, SCREEN_WIDTH / 2
.column
	ld [hl], b
	inc hl
	ld [hl], d
	inc hl
	dec e
	jr nz, .column
	pop de
	ld a, e
	cp LOW(.mapEnd)
	jr nz, .row
	ld de, vBGMap0
	call YellowIntro_CopyTileMap
	ld de, vBGMap0 + TILEMAP_WIDTH - SCREEN_WIDTH ; the map scrolls: fill the other columns too
	call YellowIntro_CopyTileMap
	xor a
	call YellowIntro_DrawSea
	ld hl, wTempPic
	ld de, vChars1
	ld b, SEA_TILES
	di
	call GGPutTiles
	ei
	ret
.map ; for each row, the tiles of the even and of the odd columns
	db $00, $00, $00, $00, $80, $81, $82, $83, $84, $85
REPT 2
	db $86, $86, $87, $87, $88, $88, $89, $89
ENDR
	db $86, $86, $87, $87, $88, $88
	db $8a, $8a, $10, $10
.mapEnd
	ASSERT .mapEnd - .map == SCREEN_HEIGHT * 2

; a = number of the frame. Draws tiles $80-$8a in wTempPic
YellowIntro_DrawSea:
	ld b, a
	ld hl, .tiles
	ld de, wTempPic
.tile
	ld a, [hli]
	and a
	ret z
	ld c, a ; line of the screen
	ld a, [hli]
	ld [wTempPic + SEA_TILES * TILE_SIZE], a
	push hl
.line
	ld a, c
	ld l, a
	cp SEA_FIRST
	jr c, .still
	cp SEA_END
	jr nc, .still
	dec a
	add b
	and 31
	ld hl, YellowIntroSineWave
	add l
	ld l, a
	jr nc, .noCarry
	inc h
.noCarry
	ld a, [hl]
	add c
	ld l, a
.still ; l = line of the map: nothing above 24, tiles $20 and $21 down to 31, then tile $10
	ld a, l
	ld h, HIGH($00 * TILE_SIZE)
	cp 24
	jr c, .found
	ld h, HIGH($10 * TILE_SIZE)
	cp 32
	jr nc, .found
	ld h, HIGH($20 * TILE_SIZE)
	and 7
	add a
	ld l, a
	ld a, [wTempPic + SEA_TILES * TILE_SIZE]
	jr .add
.found
	and 7
	add a
	ld l, a
	xor a
.add
	add l
	ld l, a
	push bc
	ld bc, YellowIntroGraphics1
	add hl, bc
	pop bc
	ld a, [hli]
	ld [de], a
	inc de
	ld a, [hl]
	ld [de], a
	inc de
	inc c
	ld a, c
	and 7
	jr nz, .line
	pop hl
	jr .tile
.tiles ; first line on the screen, offset of the tile for the odd columns
	db 16, 0, 16, TILE_SIZE, 24, 0, 24, TILE_SIZE, 32, 0, 32, TILE_SIZE
	db 40, 0, 48, 0, 56, 0, 64, 0, 128, 0
	db 0

YellowIntroSineWave:
;= 16-20

;@@ engine/movie/intro_yellow.asm Request7TileTransferFromC810ToC710 5bbde5cf
;@@ engine/movie/intro_yellow.asm InitYellowIntroGFXAndMusic 40fe0d22
;= 1-2
	ld [gMapFlags], a ; the letters of GAME FREAK were in front of the sprites
;= 3-24
	ld a, 1
	call GGSetPlanes ; see YellowIntro_PrepareNextScenePalette
;= 25-28
	xor a
	call GGSetPlanes
;= 29-37
	ld [wYellowIntroCurrentScene], a
	ld [wYellowIntroSceneTimer], a
;= 43-47
;@@ engine/movie/intro_yellow.asm YellowIntro_CopyData f055528b
;@@ engine/movie/intro_yellow.asm YellowIntro_FillMemory ef2f849f
YellowIntro_FillMemory:
	jp FillMemory ; it knows the VRAM

;@@ engine/gfx/animated_objects.asm UpdateCurrentAnimatedObjectFrame a80b2f41
	ASSERT OAM_HIGH_PALS == 0
;= 1-34
; When 30 sprites change together their upload leaves little time for this. An object that is not mirrored has
; the same sums for all its sprites
	ld a, [wCurAnimatedObjectOAMAttributes]
	and a
	jr nz, .mirrored
;= 36-42
	ld [wCurrentAnimatedObjectYCoord], a
;= 49-55
	ld [wCurrentAnimatedObjectXCoord], a
.sprite
	ld a, [wCurrentAnimatedObjectYCoord]
	add [hl]
	inc hl
	ld [de], a
	inc e
	ld a, [wCurrentAnimatedObjectXCoord]
	add [hl]
	inc hl
	ld [de], a
	inc e
;= 62-65
	inc e
	ld a, [wYellowIntroCurrentScene]
	cp 7
	jr z, .keepAttributes
	cp 11 ; like scene 7: they are all 0, except where AlternateFlyingPikachuSpritePalette changed them. Without its
	jr z, .keepAttributes ; colours in between those sprites would be uploaded twice
	ld a, [hl]
	and OAM_XFLIP | OAM_YFLIP | OAM_PRIO | OAM_PAL1
	ld [de], a
.keepAttributes
	inc hl
	inc e
;= 77-81
	jr nz, .sprite
	pop bc
	jr .finish
.mirrored
	cp OAM_XFLIP | OAM_YFLIP
	jr nz, .loop
; the somersaults on Pikachu's Beach: a tile at n goes to -n - 8, or ~n - 7
;= 36-42
	sub TILE_HEIGHT - 1
	ld [wCurrentAnimatedObjectYCoord], a
;= 49-55
	sub TILE_WIDTH - 1
	ld [wCurrentAnimatedObjectXCoord], a
.turnedSprite
	ld a, [hl]
	cpl
	inc hl
	ld b, a
	ld a, [wCurrentAnimatedObjectYCoord]
	add b
	ld [de], a
	inc e
	ld a, [hl]
	cpl
	inc hl
	ld b, a
	ld a, [wCurrentAnimatedObjectXCoord]
	add b
	ld [de], a
	inc e
;= 62-65
	inc e
	ld a, [hl]
	xor OAM_XFLIP | OAM_YFLIP
	and OAM_XFLIP | OAM_YFLIP | OAM_PRIO | OAM_PAL1
	ld [de], a
	inc hl
	inc e
;= 77-81
	jr nz, .turnedSprite
	pop bc
	jr .finish
;= 35-97
;@@ engine/movie/title.asm FillSpriteBuffer0WithAA c37262cc
; for GGPaintTiles: first tile, number of tiles, sub-palette. The logo and the speech bubble use 0
TitleScreenTilePalettes:
	db $80, $40, 2 ; Pikachu
	db $e0, $0f, 2 ; copyright
	db 0, 0, 0

;@@ engine/movie/title_yellow.asm TitleScreen_PlacePikachu e3e5f1e7
;= 1-13
	ret

; only after the logo has stopped: the rest of Pikachu is not on the screen before
TitleScreen_PlacePikachuEyes:
;= 14-19
;@@ engine/movie/title_yellow.asm TitleScreenUnusedTilemap 4b959b7d

;@@ engine/movie/credits.asm ScrollCreditsMonLeft 31b33e0d
;= all
;@@ engine/movie/trade.asm Trade_ShowPlayerMon 09eab6ed
Trade_ShowPlayerMon:
; the original slides the picture (background) and the text box (window) in from opposite sides
	ld a, LCDC_ON | LCDC_WIN_9800 | LCDC_WIN_OFF | LCDC_BLOCK21 | LCDC_BG_9C00 | LCDC_OBJ_8 | LCDC_OBJ_ON | LCDC_BG_ON
	ldh [rLCDC], a
	ld a, $86
;= 8-10
	call ClearScreen
	hlcoord 4, 10
;= 12-14
;= 18-24
;= 26-41

;@@ engine/events/diploma2.asm DisplayDiplomaBottom 24a8ffc3
; the second page is for the printer
;@@ engine/events/diploma2.asm DiplomaPikachuTiles 34f24fa7
;@@ engine/events/diploma2.asm CongratulationsTiles f19e198b
;@@ engine/events/diploma2.asm DiplomaMewTiles f4269854
;@@ engine/events/diploma2.asm DiplomaPlayTime a46d04e8
