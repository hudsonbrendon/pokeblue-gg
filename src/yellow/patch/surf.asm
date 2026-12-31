; Yellow: Pikachu's Beach, the printer, the link cable and the debug code.

; ------------------------------------------------------------------ Pikachu's Beach
; The Game Boy has the status bar in the window, bends the water with SCY on each line and reads the wave below Pikachu back from
; VRAM. Here the bar is in rows 16 and 17 of the map, which GGVideo does not scroll (it is called early, see SURF_BAR_LINE);
; six water tiles are drawn again in each frame; and a list of the wave patterns on the map answers for VRAM.
; The HP are in the bar too: as sprites they need an upload in every frame, and GGSprites holds all the others back for it.
;@@ engine/minigame/surfing_pikachu.asm SurfingPikachuMinigame 9f088aec
DEF SURF_WATER   EQU $0b ; water in the metatiles
DEF SURF_DYNAMIC EQU $50 ; tiles for flat water in rows 5 (sky), 6, 7, 8, 9 and 10; 11 is like 7 and so on
DEF SURF_BAR     EQU $56 ; status bar
DEF SURF_DIGITS  EQU SURF_BAR + 7
DEF SURF_HP_COLUMN EQU 15
DEF SURF_BAR_LINE EQU GG_TOP + 125 ; interrupt during the game: the scroll must change at line 128 of the LCD
; 256 aligned bytes in the buffers of the scanlines: the tiles above, a list, a counter, and the water without waves
DEF SURF_RAM      EQUS "((wLYOverrides + $ff) & $ff00)"
DEF SURF_PATTERNS EQU $60 ; for each 2 columns of the map: wave pattern - SurfingMinigameWavePattern00
DEF SURF_PHASE    EQU $70
DEF SURF_HP       EQU $74 ; the HP as they are in columns 14 to 19 of row 17
DEF SURF_STILL    EQU $80 ; a line of sky tile, then water. 4 bytes more on both sides
;= 1-27
	di
	vdp_reg 10, GG_TOP + SCREEN_HEIGHT_PX
	ei
;= 28-60
;@@ engine/minigame/surfing_pikachu.asm SurfingPikachuLoop 142686b2
;= 1-3
	di
	vdp_reg 10, SURF_BAR_LINE
	ei
;= 4-17
; DelayFrame, unless a V-blank came during this step: the notes of the music can take most of a frame, and the next step has to
; make up for it. But no column of the map may be lost
.wait
	di
	ldh a, [hRedrawRowOrColumnMode]
	ld b, a
	ldh a, [hVBlankOccurred]
	or b
	jr z, .step
	ei
	halt
	jr .wait
.step
	inc a
	ldh [hVBlankOccurred], a
	ei
	; the Game Boy has them after the V-blank
	ld a, [wSurfingMinigameBGMapReadBuffer + 2]
	ld [wSurfingMinigameBGMapReadBuffer], a
	ld a, [wSurfingMinigameBGMapReadBuffer + 3]
	ld [wSurfingMinigameBGMapReadBuffer + 1], a
;= 19-20
;@@ engine/minigame/surfing_pikachu.asm SurfingMinigame_ToggleStartFlag b0a30dae
;@@ engine/minigame/surfing_pikachu.asm SurfingPikachuMinigame_LoadGFXAndLayout ac430206
;= 1-22
	; both halves are object tiles, the second one is also of the background
	ld hl, SurfingPikachu1Graphics2
	ld de, vChars0
	ld bc, 128 tiles
	ld a, BANK(SurfingPikachu1Graphics2)
	call FarCopyData
	ld hl, SurfingPikachu1Graphics2 + 128 tiles
	ld de, vChars1
	ld bc, 128 tiles
	ld a, BANK(SurfingPikachu1Graphics2)
	call FarCopyData

	ld hl, SurfingPikachu1Graphics1 + SURF_WATER tiles
	ld de, SURF_RAM + SURF_STILL + 1 tiles
	ld bc, 1 tiles
	ld a, BANK(SurfingPikachu1Graphics1)
	call FarCopyData
	ld hl, SURF_RAM + SURF_STILL + 1 tiles
	ld de, SURF_RAM + SURF_STILL + 2 tiles
	ld bc, 4 tiles + 4
	call CopyData ; the copy reads what it writes: more water
	ld hl, SURF_RAM + SURF_STILL
	ld de, vChars2 tile SURF_DYNAMIC
	ld bc, 6 tiles
	call CopyData
	ld hl, SurfingPikachuStatusBarGraphics
	ld de, vChars2 tile SURF_BAR
	ld bc, SurfingPikachuStatusBarGraphicsEnd - SurfingPikachuStatusBarGraphics
	call CopyData

;= 29-53
	hlbgcoord 0, 5
	ld e, SURF_DYNAMIC
.water
	ld a, e
	ld bc, TILEMAP_WIDTH
	call FillMemory
	call SurfingMinigame_NextWaterTile
	bit 1, h ; row 16
	jr z, .water

;= 59-65

;= 68-70
	ld a, SCREEN_HEIGHT_PX ; no window
;= 72-98
;@@ engine/minigame/surfing_pikachu.asm SurfingPikachuMinigame_SetBGPals fd8895b4
SurfingPikachuMinigame_SetBGPals:
; the shades that go with the palettes of the beach
;= 11-14
;@@ engine/minigame/surfing_pikachu.asm SurfingPikachuMinigame_DrawStaticTilemapLayout 9dbe1378
SurfingPikachuMinigame_DrawStaticTilemapLayout:
	ld hl, SurfingPikachuStatusBarTiles
	debgcoord 0, 16
	ld bc, 2 * TILEMAP_WIDTH
	jp CopyData

SurfingPikachuStatusBarGraphics:
; the window begins at line 126, the bar at 128: rows 2-7 of a tile, and rows 0-1 of the one below
MACRO surf_bar_tile
	INCBIN "gfx/surfing_pikachu/surfing_pikachu_1a.2bpp", (\1) * TILE_SIZE + 4, TILE_SIZE - 4
	IF _NARG == 2
		INCBIN "gfx/surfing_pikachu/surfing_pikachu_1a.2bpp", (\2) * TILE_SIZE, 4
	ELSE
		ds 4, 0
	ENDC
ENDM
	surf_bar_tile $15, $17
	surf_bar_tile $16, $18
	surf_bar_tile $17
	surf_bar_tile $18
	surf_bar_tile $19
	surf_bar_tile $1b
	surf_bar_tile $1c
	INCBIN "gfx/surfing_pikachu/surfing_pikachu_1b.2bpp", $d0 tiles + 2, 10 tiles - 2 ; the digits, one line higher: line 0 of each is empty
	ds 2, 0
SurfingPikachuStatusBarGraphicsEnd:
;@@ engine/minigame/surfing_pikachu.asm SurfingPikachuStatusBarTiles 3482d31d
SurfingPikachuStatusBarTiles: ; two rows of the map
	db 0, SURF_BAR, SURF_BAR + 1
	ds TILEMAP_WIDTH - 3, 0
	db 0, SURF_BAR + 2, SURF_BAR + 3
	ds 7, SURF_BAR + 4
	db 0, 0, SURF_BAR + 5, SURF_BAR + 6
	db 0
	ds 4, SURF_DIGITS
	ds TILEMAP_WIDTH - (SURF_HP_COLUMN + 4), 0
;@@ engine/minigame/surfing_pikachu.asm SurfingPikachuMinigame_InitStaticSpriteLayout f8a1b16e
;= 1-2
;= 8-23
;@@ engine/minigame/surfing_pikachu.asm SurfingPikachuHPDigitTiles e0ee6a97
;@@ engine/minigame/surfing_pikachu.asm SurfingMinigame_RunGame 4af1c2df
;= 1-14
; before the map: its new columns contain the HP
;= 17-18
;= 15-16
;= 19-51
;@@ engine/minigame/surfing_pikachu.asm SurfingMinigame_DrawHP 465b967a
;= 1-2
	ld hl, SURF_RAM + SURF_HP + 1
;= 4-5
	call .PlaceBCDNumber
	ld de, SURF_RAM + SURF_HP + 1
	ld hl, (vBGMap0 + 17 * TILEMAP_WIDTH + SURF_HP_COLUMN) * 2 & $3fff | $4000
	ld b, 4
.send
	di
	vdp_addr_hl
	ld a, [de]
	out_a VDP_DATA
	ei
	inc hl
	inc hl
	inc e
	djnz .send
	ret

.PlaceBCDNumber:
	ld a, [de]
;= 9-11
	add SURF_DIGITS
	ld [hli], a
;= 17-18
	add SURF_DIGITS
	ld [hli], a
;= 21-22
;@@ engine/minigame/surfing_pikachu.asm SurfingMinigame_MaskCurrentAnimatedObject 19189a6b
;@@ engine/minigame/surfing_pikachu.asm SurfingMinigame_ReadBGMapBuffer 8e6c012a
SurfingMinigame_ReadBGMapBuffer:
; two tiles of the map where Pikachu is; SurfingPikachuLoop takes them after the V-blank
;= 3-9
;= 13-17
	ld d, a
	ld hl, wSurfingMinigameBGMapReadBuffer + 2
	call .tile
	inc e
	bit 5, e
	jr z, .tile
	ld e, 0 ; the Game Boy goes on in the next row
	inc d
.tile ; column e, row d
	push hl
	ld a, e
	srl a
	add SURF_PATTERNS
	ld l, a
	ld h, HIGH(SURF_RAM)
	ld a, d
	srl a
	add [hl]
	ld c, a
	ld b, 0
	ld hl, SurfingMinigameWavePattern00
	add hl, bc
	ld a, [hl]
	add a
	add a
	ld c, a
	bit 0, d
	jr z, .upper
	set 1, c
.upper
	bit 0, e
	jr z, .left
	inc c
.left
	ld hl, SurfingMinigame_BGMetatileTable
	add hl, bc
	ld a, [hl]
	pop hl
	ld [hli], a
	ret

SurfingMinigame_NextWaterTile: ; e = the one for the next row
	inc e
	ld a, e
	cp SURF_DYNAMIC + 6
	ret c
	ld e, SURF_DYNAMIC + 2
	ret
;@@ engine/minigame/surfing_pikachu.asm SurfingMinigame_DrawResultsScreen e9199b9e
;= 1-9
	ld hl, SurfingPikachuStatusBarTiles
	decoord 0, 16
	ld bc, SCREEN_WIDTH
	call CopyData
	ld hl, SurfingPikachuStatusBarTiles + TILEMAP_WIDTH
	ld bc, SCREEN_WIDTH
	call CopyData
	ld hl, SURF_RAM + SURF_HP + 1
	decoord SURF_HP_COLUMN, 17
	ld bc, 4
	call CopyData
;= 10-71
;@@ engine/minigame/surfing_pikachu.asm SurfingMinigame_GenerateBGMap 7a6bf4cf
;= 1-41
	ld a, e
	sub LOW(SurfingMinigameWavePattern01) ; de is at the end of the pattern
	push af
	; the lowest lines of the sky show flat water
	ld hl, wRedrawRowOrColumnSrcTiles + 6 * 2 + 1
	ld c, 2
.sky
	ld a, [hl]
	dec hl
	cp SURF_WATER
	jr nz, .noWater
	dec hl
	ld [hl], SURF_DYNAMIC
	inc hl
.noWater
	dec c
	jr nz, .sky
	ld hl, wRedrawRowOrColumnSrcTiles + 6 * 2
	ld e, SURF_DYNAMIC + 1
.row
	ld c, 2
.tile
	ld a, [hl]
	cp SURF_WATER
	jr nz, .slope
	ld [hl], e
.slope
	inc hl
	dec c
	jr nz, .tile
	call SurfingMinigame_NextWaterTile
	ld a, l
	cp LOW(wRedrawRowOrColumnSrcTiles + 16 * 2)
	jr nz, .row
	ld b, h
	ld c, l
;= 42-51
	; the bar in these two columns
	ld hl, SurfingPikachuStatusBarTiles
	add hl, de
	ld a, [hli]
	ld [bc], a
	inc bc
	ld a, [hl]
	ld [bc], a
	inc bc
	push de
	ld e, TILEMAP_WIDTH - 1
	add hl, de
	pop de
	ld a, e
	sub SURF_HP_COLUMN - 1
	cp 6
	jr nc, .noHP
	add SURF_HP
	ld l, a
	ld h, HIGH(SURF_RAM)
.noHP
	ld a, [hli]
	ld [bc], a
	inc bc
	ld a, [hl]
	ld [bc], a
	ld a, e
	srl a
	add SURF_PATTERNS
	ld l, a
	ld h, HIGH(SURF_RAM)
	pop af
	ld [hl], a
;= 52-87
;@@ engine/minigame/surfing_pikachu.asm SurfingMinigame_AdvanceWaveFunctionFromA 4d0a5bb6
;@@ engine/minigame/surfing_pikachu.asm SurfingPikachuMinigameIntro 703d9f37
;= 1-9
	ld bc, 128 tiles
;= 11-12
	ld hl, SurfingPikachu1Graphics3 + 128 tiles
	ld de, vChars2
	ld bc, 16 tiles
;= 11-12
	ld hl, GGSurfTitleTiles
	call GGPaintTiles
;= 13-68
;@@ engine/minigame/surfing_pikachu.asm SurfingMinigame_UpdateLYOverrides 5585ba6d
SurfingMinigame_UpdateLYOverrides:
; Line y of the LCD shows line y + wave[y + t] of the background. Lines 40 to 87 of flat water make six tiles; the slopes of the
; waves do not move. 17 lines of time
	ld hl, SURF_RAM + SURF_STILL
	ldh a, [hLCDCPointer] ; 0 on the way to the results
	and a
	jr z, .send
	ld l, SURF_PHASE
	ld a, [hl]
	inc a
	and 31
	ld [hl], a
	ld bc, SurfingMinigame_LYOverridesInitialSineWave + (40 - 1) % 32
	add c
	ld c, a
	jr nc, .noCarry
	inc b
.noCarry
	ld d, h
	ld e, 0
.lines
REPT 4
	ld a, [bc]
	inc bc
	add a
	add e
	add SURF_STILL
	ld l, a
	ld a, [hl]
	inc l
	ld [de], a
	inc e
	ld a, [hl]
	ld [de], a
	inc e
ENDR
	ld a, e
	cp 6 tiles
	jr nz, .lines
	ld l, 0
.send
	ld a, l
	ldh [hVBlankCopySource], a
	ld a, h
	ldh [hVBlankCopySource + 1], a
	ld hl, vChars2 tile SURF_DYNAMIC
	ld a, l
	ldh [hVBlankCopyDest], a
	ld a, h
	ldh [hVBlankCopyDest + 1], a
	ld a, 6
	ldh [hVBlankCopySize], a
	ret
;@@ engine/minigame/surfing_pikachu.asm SurfingMinigame_InitScanlineOverrides a5ec6d70
;@@ engine/minigame/surfing_pikachu.asm SurfingPikachuMinigame_NormalPals 9b4b6a86
;@@ engine/minigame/surfing_pikachu.asm SurfingMinigame_LYOverridesInitialSineWave 468135dc
SurfingMinigame_LYOverridesInitialSineWave:
REPT 3
;= 2-6
ENDR

;@@ engine/gfx/animated_objects.asm RunObjectAnimations 6af8d8f7
;= 1-24
	ld a, LOW(wShadowOAMEnd)
	sub l
	ret z
	srl a
	srl a
	ld b, a ; sprites that are not used
	xor a
.unused
REPT OBJ_SIZE
	ld [hl], a
	inc l
ENDR
	djnz .unused
.quit
	ret

; ------------------------------------------------------------------ the printer
; Nobody answers here. What the Game Boy does without a printer stays: music, the picture, the message with "Press B to Cancel".
;@@ engine/printer/serial.asm * dbbbcc9c
; no serial port
;@@ engine/printer/printer.asm * 433b41e4
;= 1-7
	xor a
	ldh [hAutoBGTransferEnabled], a
	callfar DrawDexEntryOnScreen ; not seen, but heard
;= 29-33
	call GBPrinter_UpdateStatusMessage
;= 65-69

;= 118-122
	jr PrintDiploma.printing

;= 160-164
.printing
	call GBPrinter_UpdateStatusMessage
	call ReloadMapAfterPrinter
	jp Printer_PlayMapMusic

;= 228-237
	call GBPrinter_UpdateStatusMessage
;= 307-316

;= 341-349
	jr PrintDiploma.printing

;= 480-515
GBPrinter_UpdateStatusMessage:
	call Printer_ResetJoypadHRAM
	call SaveScreenTilesToBuffer1
;= 557-561
	ld de, .Error2
;= 571-577
.wait
	call DelayFrame
	call JoypadLowSensitivity
	ldh a, [hJoyHeld]
	and PAD_B
	jr z, .wait
	ld a, 1
	ldh [hCanceledPrinting], a
	jp LoadScreenTilesFromBuffer1

;= 582-584
;= 612-616

;= 631-772
;@@ engine/printer/printer2.asm * 592c4312
;= 1-185
;@@ home/printer.asm * f96d8f8b
;= 29-33

; ------------------------------------------------------------------ the link cable
; hSerialConnectionStatus stays CONNECTION_NOT_ESTABLISHED: the attendant tries for 90 frames and says that the room is for two
; friends with a cable. Everything behind that is out.
;@@ home/serial.asm * 42884cbe
; no serial interrupt. The battle and the Pokemon Centers call these
;= 292-332
;@@ engine/link/cable_club_npc.asm CableClubNPC b83ea0e7
;= 1-20
;= 43-46
	call DelayFrame
	jr .establishConnectionLoop
;= 103-105
;= 111-120
;@@ engine/link/cable_club_npc.asm Serial_SyncAndExchangeNybbleDouble
;@@ engine/link/cable_club_npc.asm CableClubNPCPleaseApplyHereHaveToSaveText
;@@ engine/link/cable_club_npc.asm CableClubNPCPleaseWaitText
;@@ engine/link/cable_club_npc.asm CableClubNPCLinkClosedBecauseOfInactivityText
;@@ engine/link/cable_club_npc.asm CableClubNPCPleaseComeAgainText
;@@ engine/link/cable_club_npc.asm CloseLinkConnection
;@@ engine/link/cable_club.asm * 2879b623
CableClub_Run: ; at each wait for a button
;= 937-982
;@@ engine/menus/link_menu.asm * 8653604f
; the attendant never gets here

; ------------------------------------------------------------------ debug
;@@ engine/debug/debug_menu.asm * a4ad660f
; only called by a debug build
;@@ engine/debug/debug_party.asm * ec5d0b90
PrepareNewGameDebug:
	ret
