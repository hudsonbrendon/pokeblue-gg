; Yellow's versions of the routines of patch/save.asm that keep some lines of the original.
;@@ engine/menus/save.asm LoadMainData 3f46ed8d
LoadMainData:
	call OpenGameData
	jp nz, CheckSumFailed
	ld hl, sPlayerName
	ld de, wPlayerName
	ld bc, NAME_LENGTH
	ldir
	ld hl, sMainData
	ld de, wMainDataStart
	ld bc, wMainDataEnd - wMainDataStart
	ldir
;= 34-38
	ldir
	ld a, [sTileAnimations]
	ldh [hTileAnimations], a
	and a
	jp GoodCheckSum

; maps the FRAM. z = the checksum is right
OpenGameData:
	fram_on
;= 8-13
	ret
;@@ engine/menus/save.asm LoadCurrentBoxData 3bcb4712
LoadCurrentBoxData:
	call OpenGameData
;= 11-14
	ldir
;= 16-17
;@@ engine/menus/save.asm LoadPartyAndDexData 9685ad4b
LoadPartyAndDexData:
	call OpenGameData
;= 11-14
	ldir
;= 16-18
	ldir
;= 20-21
;@@ engine/menus/save.asm SaveMainData 594ac6fe
SaveMainData:
	fram_on
;= 6-8
	ldir
;= 10-12
	ldir
;= 14-16
	ldir
;= 25-26
	jr CloseGameData
;@@ engine/menus/save.asm SaveCurrentBoxData add3d136
SaveCurrentBoxData:
	fram_on
;= 5-7
	ldir
	jr CloseGameData
;@@ engine/menus/save.asm SavePartyAndDexData 804f7180
SavePartyAndDexData:
	fram_on
;= 5-7
	ldir
;= 9-11
	ldir
;= 13-19
	; fall through

; writes the checksum and unmaps the FRAM
CloseGameData:
;= 20-23
	fram_off
	ret
;@@ engine/menus/save.asm GetMonCountsForAllBoxes 229472b8
GetMonCountsForAllBoxes:
	fram_on
	ld hl, sBoxes
	ld bc, wBoxMonCounts
	ld de, PACKED_BOX
.loop
	ld a, [hl]
	ld [bc], a
	inc bc
	add hl, de
	ld a, c
	cp LOW(wBoxMonCounts + NUM_BOXES)
	jr nz, .loop
	fram_off
; copy the count for the current box from WRAM
	ld hl, wBoxMonCounts
;= 15-21
	ret
;@@ engine/menus/save.asm CheckPreviousSaveFile 140e135f
CheckPreviousSaveFile:
; z set: no valid save file, or its PlayerID is the current one
	fram_on
;= 5-7
	call OpenGameData
;= 14-24
	fram_off
	ret
;@@ engine/menus/save.asm EnableSRAM 487ef66e
;@@ engine/menus/save.asm DisableSRAM 25145c0a
;@@ engine/menus/main_menu.asm CheckForPlayerNameInSRAM dc88393b
CheckForPlayerNameInSRAM:
; carry = the player name in FRAM has a terminator, so that a game may have been saved
	fram_on
;= 8-15
	and a
	jr .done
.found
	scf
.done
	fram_off
	ret
