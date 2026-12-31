; Yellow's versions of the routines of patch/home.asm. What needs no change has two hashes there.
;@@ home/init.asm Init 3f5f223a
Init::
	di
	ld sp, wStack
	xor a
	ldh [rLCDC], a
	ld hl, STARTOF(WRAM0)
	ld bc, $dff8 - STARTOF(WRAM0) ; all but the registers of the cartridge
;= 28-34
	ld a, 1
;= 45-46
	call GGInitVDP

	ld a, SCREEN_HEIGHT_PX ; move the window off-screen
;= 61-67

;= 74-103
;@@ home/vblank.asm VBlank d42bfbf8
VBlank::
;= 3-6

	in_a VDP_CTRL ; acknowledge
	and $40 ; more than 8 sprites on a line
	ld b, a
	ld a, [gObjReverse]
	and 1
	or b
	ld [gObjReverse], a
	ldh a, [rLCDC]
	bit B_LCDC_ENABLE, a
	jr nz, .lcdOn
; the Game Boy has no V-blank while the LCD is off. The music stands still, but the notes go on fading
	ld a, [$fffc]
	push af
	fram_off
	call GGSound
	pop af
	ld [$fffc], a
	jr .end
.lcdOn

;= 13-14
	ld a, [$fffc]
	push af
	fram_off

	call GGVideo
; the music comes before the rest: always at the same time, and the uploads take what is left of the frame
	ld a, [wAudioFadeOutControl]
	push af
;= 60
	pop bc
	ld a, [wAudioFadeOutControl]
	xor b
	jr nz, .newSong ; it was just set up, which takes 60 lines: its first notes, 150 more, come with the next frame
;= 62-67
.newSong
	call GGSound ; shadow registers -> PSG
	call GGVideoLate
;= 35-59

	pop af
	ld [$fffc], a
;= 71-73
.end
;= 78-82
;@@ home/lcdc.asm * 1dd104cc
; no interrupt on each scanline: a scene that sets hLCDCPointer has its own replacement
;@@ engine/joypad.asm ReadJoypad_ 910d53f0
; ReadJoypad does not leave bank 0
;@@ home/bankswitch2.asm OpenSRAM 9ee0effc
OpenSRAM::
; only the sprite buffers used these two
;@@ home/bankswitch2.asm CloseSRAM ea4603b3
CloseSRAM::
	ret
;@@ home/copy2.asm FarCopyData2
;= all
;@@ home/copy2.asm FarCopyDataDouble a509f9cd
FarCopyDataDouble::
; Expand bc bytes of 1bpp image data from a:hl to 2bpp data at de (always VRAM, LCD off).
;= 4-8
	call GGCopy1bppToVRAM
;= 32-34
;@@ home/copy2.asm CopyVideoData 0cae092e
CopyVideoData::
; Wait for the next VBlank, then copy c 2bpp
; tiles from b:de to hl, 8 tiles at a time.
; This takes c/8 frames.
	call GGAddObjSource
	ld a, [wIsInBattle]
	and a
	call nz, GGPicPlanes ; the animations redraw the pictures
;= 6-39

;= 41-48
;@@ home/copy2.asm CopyVideoDataDouble 0a4a8cd8
CopyVideoDataDouble::
; same for 1bpp tiles
	push bc
	set 7, b
	call GGAddObjSource
	pop bc
;= 5-37

;= 39-46
;@@ home/tilemap.asm FillMemory
;= all
;@@ home/copy2.asm FillMemory e35b5b35
FillMemory::
; Fill bc bytes at hl with a. hl may be a Game Boy VRAM address while the LCD is off.
	bit 6, h
	jp z, GGFillVRAM ; $80-$9F
;= 2-19
;@@ engine/menus/naming_screen.asm LoadEDTile e17006d3
LoadEDTile:
;= 6-7
	lb bc, BANK(ED_Tile), (ED_TileEnd - ED_Tile) / TILE_1BPP_SIZE
	jp CopyVideoDataDouble
