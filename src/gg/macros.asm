; Z80 instructions the SM83 does not have, and Game Gear ports.

DEF VDP_DATA  EQU $be
DEF VDP_CTRL  EQU $bf
DEF VDP_VLINE EQU $7e
DEF PSG_PORT  EQU $7f

; code that lives in slot 2 ($8000), always mapped except while FRAM is
IF DEF(_YELLOW)
DEF BANK_HOME2 EQU $30
ELSE
DEF BANK_HOME2 EQU $2d
ENDC

; VRAM: $0000 BG patterns (index = GB tile id), $2000 sprite patterns (2 per OAM entry),
;       $3000 name table of vBGMap0, $3800 name table of vBGMap1, $3f00 sprite attribute table
DEF OBJ_SOURCES EQU 22 + 6 * DEF(_YELLOW) ; entries of gObjSrc
DEF HP_ROWS EQU 14 ; screen rows that can hold a coloured HP bar (size of gRowSub)
; OAM attribute bits the original leaves alone
DEF OAM_SUB_1 EQU 1 << 1 ; bits 1-2: object sub-palette 0-2 (OBP1 is sub-palette 3)
DEF OAM_SUB   EQU 3 << 1
DEF B_OAM_SUB EQU 1
DEF OAM_GRASS EQU 1 << 3 ; hidden by the grass tile
DEF GG_LEFT EQU 48 ; LCD position inside the 256x192 frame
DEF GG_TOP  EQU 24
DEF LATE_END EQU 110 ; no new upload of a sprite from this line on (Yellow)
DEF GG_MAP_ROWS EQU 28 ; a name table is 28 rows tall, not 32

MACRO out_a ; port
	db $d3, \1
ENDM
MACRO in_a ; port
	db $db, \1
ENDM
MACRO outi
	db $ed, $a3
ENDM
MACRO otir
	db $ed, $b3
ENDM
MACRO ldir
	db $ed, $b0
ENDM
MACRO lddr
	db $ed, $b8
ENDM
MACRO out_c_d ; out (c), d
	db $ed, $51
ENDM
MACRO out_c_e ; out (c), e
	db $ed, $59
ENDM
MACRO out_c_a ; out (c), a
	db $ed, $79
ENDM
MACRO ex_de_hl
	db $eb
ENDM
MACRO ex_af
	db $08
ENDM
MACRO exx
	db $d9
ENDM
MACRO ex_sp_hl ; ex (sp), hl
	db $e3
ENDM
MACRO ld_a_r
	db $ed, $5f
ENDM
MACRO im1
	db $ed, $56
ENDM
MACRO sbc_hl_de
	db $ed, $52
ENDM
MACRO sbc_hl_bc
	db $ed, $42
ENDM
MACRO ld_hl_mem ; ld hl, (nn)
	db $2a
	dw \1
ENDM
MACRO ld_mem_hl ; ld (nn), hl
	db $22
	dw \1
ENDM
MACRO ld_de_mem
	db $ed, $5b
	dw \1
ENDM
MACRO ld_mem_de
	db $ed, $53
	dw \1
ENDM
MACRO ld_bc_mem
	db $ed, $4b
	dw \1
ENDM
MACRO ld_mem_bc
	db $ed, $43
	dw \1
ENDM
MACRO djnz
	db $10
	db LOW(\1 - @ - 1)
ENDM

MACRO vdp_reg ; register, value (uses a)
	ld a, \2
	out_a VDP_CTRL
	ld a, $80 | (\1)
	out_a VDP_CTRL
ENDM
MACRO vdp_addr_hl ; hl = VRAM address with bit 14 already set (uses a)
	ld a, l
	out_a VDP_CTRL
	ld a, h
	out_a VDP_CTRL
ENDM

MACRO beach_status_bar ; GGVideo: Pikachu's Beach asks for the interrupt at line 125 of the LCD: the status bar, from line 128 on, does not scroll
IF DEF(_YELLOW)
	in_a VDP_VLINE
	sub GG_TOP + 120
	cp SCREEN_HEIGHT_PX - 120
	jr nc, .below
.bar
	in_a VDP_VLINE
	cp GG_TOP + 127
	jr c, .bar
	vdp_reg 8, GG_LEFT ; from the next line on
.wait
	in_a VDP_VLINE
	cp GG_TOP + SCREEN_HEIGHT_PX
	jr c, .wait
.below
ENDC
ENDM

MACRO di_for_long ; GGAddObjSource: up to 66 lines without interrupts (uses a). Yellow: not when the interrupt handler is due, or the picture comes late
IF DEF(_YELLOW)
.wait\@
	in_a VDP_VLINE
	sub GG_TOP + SCREEN_HEIGHT_PX - 75
	cp 75 + 1
	jr c, .wait\@
ENDC
	di
ENDM

MACRO upload_deadline ; GGSprites: b = last line to start an upload; the more sprites, the earlier. Yellow: 1.25 lines for each, because one that comes too late does no harm (too_late, attributes_now)
	ld a, [gObjPeak]
	srl a
IF DEF(_YELLOW)
	srl a
	ld c, a
	srl a
	srl a
	add c
	ld c, a
	ld a, OBJ_DEADLINE - 4
	sub c
ELSE
	ld c, a
	srl a
	srl a
	srl a
	sub c
	add OBJ_DEADLINE
ENDC
	ld b, a
ENDM

MACRO upload_start ; GGSprites: a = V counter -> lines since the start of V-blank; hl = attributes. Yellow: an upload in tall grass takes some lines more than the others
	sub GG_TOP + 144
IF DEF(_YELLOW)
	bit 3, [hl] ; OAM_GRASS
	jr z, .noGrass\@
	add 6
.noGrass\@
ENDC
ENDM

MACRO too_late ; GGSprites: no time to upload the entry with its attributes at hl. Yellow: nor any other; only the last visible one is still wanted
IF DEF(_YELLOW)
	ld a, l
	ld [gObjLate], a
	ld l, LOW(wShadowOAMEnd)
.back\@
	ld a, l
	and $fc
	sub OBJ_SIZE
	ld l, a
	ld a, [hl]
	dec a
	cp SCREEN_HEIGHT_PX + OAM_Y_OFS - 1
	jr nc, .back\@
	inc l
	ld a, [hl]
	dec a
	cp SCREEN_WIDTH_PX + OAM_X_OFS - 1
	jr nc, .back\@
	inc l
	ld c, l
	ld l, LOW(wShadowOAMEnd) - 1
	jp .next
ELSE
	ld a, [gObjLate]
	and a
	jr nz, .next
	ld a, l
	ld [gObjLate], a
	jr .next
ENDC
ENDM

MACRO attributes_now ; GGSprites: z = every upload is done. Yellow: and the attributes (a line for each) go out before the picture starts; they wait for the next frame otherwise
IF DEF(_YELLOW)
	jr nz, .wait
	ld a, [gObjTime]
	srl a
	srl a
	ld b, a
	in_a VDP_VLINE ; it goes back 6 on the way
	sub GG_TOP + 144
	add b
	cp 262 - 144 - 6 - 2
	jr c, .attributes
.wait
ELSE
	jr z, .attributes
ENDC
ENDM

MACRO late_sprites ; GGVideo: sprites that still have to be uploaded, while the picture is drawn. Yellow plays the music before them
IF DEF(_YELLOW)
	ret
GGVideoLate::
ENDC
	call GGLateSprites
ENDM

MACRO late_upload_done ; GGLateSprites: b = uploads left. Yellow: Pikachu takes 14 lines for each, and the handler must end before the next frame
IF DEF(_YELLOW)
	in_a VDP_VLINE
	sub LATE_END
	cp 192 - LATE_END
	ret c
ENDC
	dec b
ENDM

MACRO back_picture ; GGPutTiles.flipped: a = tiles; bit 1 of gTileFlip: a small back picture, see pics.asm
IF DEF(_YELLOW)
	ld b, a
	ld a, [gTileFlip]
	bit 1, a
	ld a, b
	jr z, .notBack
	call GGPutBackPic
	pop de
	ret
.notBack
ENDC
ENDM

; Yellow's sprites have to be faster, see sprites_yellow.asm. These are macros, because longjr.txt goes by the lines of sprites.asm

MACRO grass_obj ; GGChangeObj: nz = in tall grass. Yellow does not use the lines after it
IF DEF(_YELLOW)
	jp nz, GGGrassObj
	jr \1
ELSE
	jr z, \1
ENDC
ENDM

; Bit 7 of the key flags: the pattern in the buffer of bit 0 is not shown yet. If the tile changes again meanwhile, it goes to
; the same buffer: the other one is on the screen
MACRO shown_buffer ; GGChangeObj: bit 0 of a, flipped (with bit 7) if that buffer is not shown yet
IF DEF(_YELLOW)
	and $81
	ld h, a
	rlca
	xor h
	and 1
	or $80
ELSE
	and 1
ENDC
ENDM
MACRO shown_key ; put_x
	ld a, [bc]
IF DEF(_YELLOW)
	and $7f
	ld [bc], a
ENDC
ENDM
MACRO forget_keys ; GGInvalidateSprites. Yellow: only the buffer that is shown is kept. The tile goes too (0 is never in the grass, see KEY_VALID)
	ld hl, gOamKey
IF DEF(_YELLOW)
	ld b, OAM_COUNT
.key
	ld [hl], 0
	inc hl
	ld a, [hl]
	and $81
	ld [hli], a
	dec b
	jr nz, .key
	ret
ENDC
ENDM

; The shadow of who jumps off a ledge, the fishing rod and the balls of the Pokemon Center are the last entries of the OAM, far from
; the others. gObjSplit = Y of the first of the hidden entries between them (0: there are none) and of the first after them
MACRO no_split ; GGSprites
	ld c, 0
IF DEF(_YELLOW)
	ld a, c
	ld [gObjSplit], a
ENDC
ENDM
MACRO skip_hidden ; GGSprites.hidden: l = Y of a hidden entry, c = X + 1 of the last visible one
IF DEF(_YELLOW)
	ld a, l
.skip\@
	add OBJ_SIZE
	ld l, a
	cp LOW(wShadowOAMEnd)
	jr z, .last\@
	ld a, [hl]
	dec a
	cp SCREEN_HEIGHT_PX + OAM_Y_OFS - 1
	ld a, l
	jr nc, .skip\@
	ld [gObjSplit + 1], a
	srl a
	add LOW(gOamKey)
	ld e, a
	ld a, c
	and a
	jp z, .check
	add 2
	ld [gObjSplit], a
	jp .check
.last\@
	dec l
	jr .next
ENDC
	inc l
ENDM
MACRO obj_peak ; GGSprites: a = gObjEnd; the entries that take time
IF DEF(_YELLOW)
	ld hl, gObjSplit + 1
	cp [hl]
	dec hl
	jr nc, .behind
	ld [hl], 0 ; what comes after the hidden ones is beside the screen: the list ends before them
.behind
	inc [hl]
	dec [hl]
	jr z, .whole
	add [hl]
	inc hl
	sub [hl]
.whole
	ld [gObjTime], a
ENDC
	ld hl, gObjPeak
ENDM

MACRO send_attributes ; GGSprites.forwards
IF DEF(_YELLOW)
	jp GGSendAttributes
ELSE
	call .seekY
ENDC
ENDM

MACRO find_source ; GGUploadObj
IF DEF(_YELLOW)
	jp GGFindSource
ELSE
	ld d, OBJ_SOURCES
ENDC
ENDM

MACRO hp_row ; GGMapRows.hpBar: a = sub-palette, or $80 for a row of Pikachu's portrait
IF DEF(_YELLOW)
	bit 7, a
	jp nz, GGPortraitRow
	jp GGBarRow
ENDC
	ld c, a
ENDM

MACRO push_vram_tile ; GGUploadObj.fromVRAM, push bc: a quicker GGReadPattern for tiles that are needed in two planes
	push bc
IF DEF(_YELLOW)
	call GGReadObjTile
	jr .unpacked
ENDC
ENDM

MACRO GGRGB ; red, green, blue (0-31) triplets -> Game Gear colours
	REPT _NARG / 3
		dw ((\1) >> 1) | ((\2) >> 1) << 4 | ((\3) >> 1) << 8
		SHIFT 3
	ENDR
ENDM

; Slot 2 register: Home2 or 16 KB of FRAM. The interrupt handler puts Home2 back while it runs.
MACRO fram_on
	ld a, 8
	ld [$fffc], a
ENDM
MACRO fram_off ; preserves flags
	ld a, 0
	ld [$fffc], a
ENDM
