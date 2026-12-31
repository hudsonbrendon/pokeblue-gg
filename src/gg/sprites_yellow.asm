; Yellow: the parts of sprites.asm that have to be faster, because there is one more character on the screen.

; GGSprites.forwards
GGSendAttributes::
	call GGSprites.seekY
	ld a, [gObjEnd]
	and a
	jp z, GGSprites.none
	add 2
	ld e, a ; end of the visible entries
	ld hl, wShadowOAM
	ld a, [gObjSplit]
	and a
	jr z, .oneY
	push de
	ld e, a
	call .y
	pop de
	ld a, [gObjSplit + 1]
	ld l, a
.oneY
	call .y
	call GGSprites.endY
	inc e ; end of the X coordinates
	ld hl, wShadowOAMSprite00XCoord
	ld a, [gObjSplit]
	and a
	jr z, .x
	push de
	inc a
	ld e, a
	call .x
	pop de
	ld a, [gObjSplit + 1]
	inc a
	ld l, a
.x
	ld a, l
	srl a
	ld d, a ; index * 2
	add LOW(gOamKey) + 1
	ld c, a
	ld b, HIGH(gOamKey)
.xLoop
	put_x
	inc d
	inc d
	next_obj
	cp e
	jr nz, .xLoop
	ret
.y
	ld a, [gObjLate]
	and a
	jr nz, .checkKeys
.yLoop
	ld a, [hl]
	dec a
	cp SCREEN_HEIGHT_PX + OAM_Y_OFS - 1
	jr nc, .hide
	add GG_TOP - OAM_Y_OFS
.yOut
	out_a VDP_DATA
	ld a, l
	add OBJ_SIZE
	ld l, a
	cp e
	jr nz, .yLoop
	ret
.hide
	ld a, $e0
	jr .yOut
.checkKeys ; some of them have nothing to show yet
	ld a, l
	srl a
	add LOW(gOamKey) + 1
	ld c, a
	ld b, HIGH(gOamKey)
.checkLoop
	put_y
	next_obj
	cp e
	jr nz, .checkLoop
	ret

; GGUploadObj: c = tile, hl = gObjSrc
GGFindSource::
	ld de, 4
REPT OBJ_SOURCES
	ld a, c
	sub [hl]
	inc hl
	cp [hl]
	jp c, GGUploadObj.found
	add hl, de
ENDR
	ret

; ------------------------------------------------------------------ tall grass

; See GGUploadGrassObj of Red in sprites.asm for what the Game Boy does.
; With Pikachu there are two in the grass, and that is too slow for them. A tile is sent again only if it moved over the
; background, and its mask is good for the next one too, if that is at the same place of the grass. Who waits next to
; the grass, or jumps off a ledge, still counts as being in it: only what is above grass tiles is cut.

DEF GRASS_NOTES EQU $3700 ; VRAM behind the last row of the first name table: position of each OAM entry when it was sent

; the start of GGChangeObj for them. hl = attributes, de = key flags, a = b = flags
GGGrassObj::
	dec l
	dec l
	ldh a, [rSCX]
	add [hl]
	sub OAM_X_OFS
	ld [gPhaseX], a
	dec l
; the row of the background, 0-223
	ldh a, [rSCY]
	cp 224
	jr c, .inRange
	sub 32 ; see GGScroll
.inRange
	add [hl]
	jr c, .carry
	sub OAM_Y_OFS + 224
	jr nc, .row
	add 224
	jr c, .row
	sub 32
	jr .row
.carry
	add 256 - OAM_Y_OFS - 224
.row
	ld b, a
	ld a, l ; index * 4
	out_a VDP_CTRL
	ld a, HIGH(GRASS_NOTES)
	out_a VDP_CTRL
	ld a, [gPhaseX]
	ld c, a
	inc l
	inc l
	in_a VDP_DATA
	cp c
	jr nz, .moved
	ld a, [de]
	inc l
	xor [hl]
	dec l
	and KEY_FLAGS ^ OAM_YFLIP
	jr nz, .moved
	in_a VDP_DATA
	cp b
	jr nz, .moved
	ld a, [de]
	bit B_OAM_YFLIP, a
	jr z, .moved
	dec e
	ld a, [de]
	inc e
	cp [hl]
	jr nz, .moved
	ldh a, [hAutoBGTransferEnabled]
	and a
	jr z, .same
	ldh a, [hAutoBGTransferPortion]
	cp 2
	jr z, .moved ; the middle of the screen was sent: CUT may have removed the grass
.same
	pop bc
	pop de
	pop hl
	ret
.moved
	ld a, l
	and $fc
	out_a VDP_CTRL
	ld a, HIGH(GRASS_NOTES) | $40
	out_a VDP_CTRL
	push hl
	push de
	ld a, c
	out_a VDP_DATA
; the cell of the name table: hl = map + row / 8 * 64 + column / 8 * 2
	ld a, b
	and $f8
	ld l, a
	ld a, b
	out_a VDP_DATA
	and 7
	ld [gPhaseY], a
	ldh a, [rLCDC]
	and 1 << B_LCDC_BG_MAP
	rrca
	rrca
	rrca
	add $30 >> 3
	ld h, a
	add hl, hl
	add hl, hl
	add hl, hl
	ld a, c
	rrca
	rrca
	and $3e
	or l
	ld l, a
; b = the pixels of the tile that are in the left cell, d = the others
	ld a, c
	and 7
	ld [gPhaseX], a
	ld de, .left
	add e
	ld e, a
	jr nc, .noCarry
	inc d
.noCarry
	ld a, [de]
	ld b, a
	cpl
	ld d, a
	call .cells
	ld e, c
	ld a, [gPhaseY]
	and a
	jr z, .cellsRead ; not over two rows
	ld a, l
	add 64
	ld l, a
	jr nc, .samePage
	inc h
.samePage
	ld a, h
	and 7
	cp 7
	jr nz, .inMap
	ld a, h
	sub 7
	ld h, a
.inMap
	call .cells
.cellsRead ; e, c = pixels above grass in the upper and the lower cells
	ld a, [gPhaseY]
	swap a
	ld b, a
	ld a, [gPhaseX]
	or b
	ld hl, gMaskKey
	cp [hl]
	jr nz, .newMask
	inc hl
	ld a, e
	cp [hl]
	inc hl
	jr nz, .newMask2
	ld a, c
	cp [hl]
	jr z, .masked
.newMask2
	ld hl, gMaskKey
	ld a, [gPhaseY]
	swap a
	ld b, a
	ld a, [gPhaseX]
	or b
.newMask
	ld [hli], a
	ld [hl], e
	inc hl
	ld [hl], c
	ld b, e
; ix = where to enter the chain of rotations
	ld a, [gPhaseX]
	ld e, a
	ld d, 0
	ld hl, .aligned
	and a
	sbc_hl_de
	push hl
	db $dd, $e1 ; pop ix
	ld a, [gPhaseY]
	add LOW(gGrass)
	ld l, a
	ld h, HIGH(gGrass)
	ld de, gMask
	ASSERT HIGH(gGrass) == HIGH(gGrass + TILE_HEIGHT) && HIGH(gMask) == HIGH(gMask + TILE_HEIGHT)
.rotate
	ld a, [hl]
	db $dd, $e9 ; jp [ix]
REPT TILE_HEIGHT - 1
	rlca
ENDR
.aligned
	and b
	cpl
	ld [de], a
	inc l
	ld a, l
	cp LOW(gGrass) + TILE_HEIGHT
	jr nz, .sameRow
	ld l, LOW(gGrass)
	ld b, c
.sameRow
	inc e
	ld a, e
	cp LOW(gMask) + TILE_HEIGHT
	jr nz, .rotate
.masked
	pop de
	pop hl
	inc l
	ld a, [hl]
	and KEY_FLAGS | OAM_GRASS
	or OAM_YFLIP ; nobody is upside down in the grass: this tile will look changed when it leaves
	ld b, a
	jp GGChangeObj.noGrass

; z = tile a is tall grass, hl = wGrassTile. The forest has two kinds, $20 and $34, in the same squares; the mask is made from the first
MACRO grass_cell
	cp [hl]
	jr z, .grass\@
	xor $34
	jr nz, .grass\@
	ld a, [hl]
	cp $20
.grass\@
ENDM

; hl = left cell, b and d = pixels in it and in the next one -> c = those above grass
.cells
	ld c, 0
	ld a, l
	out_a VDP_CTRL
	ld a, h
	out_a VDP_CTRL
	push hl ; the VDP needs 29 cycles after the address
	ld hl, wGrassTile
	in_a VDP_DATA
	grass_cell
	pop hl
	jr nz, .right
	ld c, b
.right
	inc d
	dec d
	ret z ; it is not over two columns
	ld a, l
	and $3e
	cp $3e
	ld a, l
	jr nz, .next
	sub $40
.next
	add 2
	out_a VDP_CTRL
	ld a, h
	out_a VDP_CTRL
	push hl
	ld hl, wGrassTile
	in_a VDP_DATA
	grass_cell
	pop hl
	ret nz
	ld a, c
	or d
	ld c, a
	ret
.left
	db %11111111, %11111110, %11111100, %11111000, %11110000, %11100000, %11000000, %10000000

; hl = 2bpp tile -> mirrored in gTileBuf
MACRO mirror_tile
	push bc
	push de
	ld b, HIGH(GGReverseBits)
	ld de, gTileBuf
	REPT TILE_HEIGHT * 2
		ld c, [hl]
		inc hl
		ld a, [bc]
		ld [de], a
		inc e
	ENDR
	ld hl, gTileBuf
	pop de
	pop bc
ENDM

; hl = 2bpp tile, e = flags, b, c = masks for planes 2 and 3. Good for the V-blank and later
GGUploadGrassObj:
	bit B_OAM_XFLIP, e
	jr z, .notFlipped
	mirror_tile
.notFlipped
	ld d, b
	ld e, c
FOR N, TILE_HEIGHT
	ld a, [gMask + N]
	ld b, a
	and [hl]
	out_a VDP_DATA
	ld c, a
	inc hl
	ld a, [hl]
	inc hl
	and b
	out_a VDP_DATA
	or c
	ld c, a
	and d
	nop
	nop
	out_a VDP_DATA
	ld a, c
	and e
	nop
	nop
	nop
	out_a VDP_DATA
ENDR
	ret

; the same for Pikachu, see GGUploadPikachu
GGUploadGrassPikachu::
	bit B_OAM_XFLIP, e
	jr z, .notFlipped
	mirror_tile
.notFlipped
	ld d, [hl]
	inc hl
	ld e, [hl]
	inc hl
FOR N, TILE_HEIGHT
	ld a, [gMask + N]
	ld b, a
	and d
	ld c, a
	ld a, e
	and b
	ld b, a
	and c
	out_a VDP_DATA
	ld d, [hl]
	inc hl
	ld e, [hl]
	inc hl
	out_a VDP_DATA
	xor c
	REPT 4
		nop
	ENDR
	out_a VDP_DATA
	ld a, b
	REPT 4
		nop
	ENDR
	out_a VDP_DATA
ENDR
	ret

; hl = GB address of a BG tile: gTileBuf = its planes 0 and 1. Works while the picture is drawn (29 cycles between accesses)
GGReadObjTile:
	add hl, hl
	ld a, l
	out_a VDP_CTRL
	ld a, h
	and $1f
	out_a VDP_CTRL
	ld hl, gTileBuf
	ld b, TILE_HEIGHT
	nop
.row
REPT 2
	in_a VDP_DATA
	ld [hli], a
	nop
	nop
ENDR
	in_a VDP_DATA
	ld a, [hl]
	ld a, [hl]
	nop
	in_a VDP_DATA
	nop
	nop
	djnz .row
	ret
