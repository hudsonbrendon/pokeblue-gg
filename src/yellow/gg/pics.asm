; Back pictures of Yellow. The original doubles pictures of 28x28 pixels; they stay so in ROM (tools/build.py: halve), 4 bytes per
; tile, one for every two rows of it: 4 pixels of bit plane 0, 4 of bit plane 1. They are doubled here, on the way to VRAM.

; the end of GGPutTiles when bit 1 of gTileFlip is set. b = tiles, hl = source, de = planes 2 and 3; the VRAM address is set.
; Returns hl advanced. 35 lines for 8 tiles
GGPutBackPic::
	ld a, b
	add a
	add a
	ld b, a
.twoRows
	ld a, [hli]
	push hl
	ld c, a
	ld h, HIGH(GGDoubleBits)
	swap a
	and $f
	add LOW(GGDoubleBits)
	ld l, a
	ld a, c
	ld c, [hl]
	and $f
	add LOW(GGDoubleBits)
	ld l, a
	ld l, [hl]
REPT 2
	ld a, c
	out_a VDP_DATA
	ld a, l
	out_a VDP_DATA
	ld a, e
	out_a VDP_DATA
	ld a, d
	out_a VDP_DATA
ENDR
	pop hl
	djnz .twoRows
	ret

GGDoubleBits: ; abcd -> aabbccdd
FOR n, 16
	db (n & 1) * 3 | (n & 2) * 6 | (n & 4) * 12 | (n & 8) * 24
ENDR
	ASSERT HIGH(GGDoubleBits) == HIGH(GGDoubleBits + 15)
