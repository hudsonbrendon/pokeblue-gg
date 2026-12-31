; Battles and pictures of Yellow. The back pictures are stored at half their size: see gg/pics.asm
;@@ home/pics.asm * 7620e8dd
;= 1-10
	ld a, [wMonHPicBank]
	ld [gPicBank], a
	ret

;= 43-47
	pop de
	; fall through

; postprocesses uncompressed sprite chunks to a 2bpp sprite and loads it into video ram
; de: destination location
LoadUncompressedSpriteData::
InterlaceMergeSpriteBuffers::
	ld h, d
	ld l, e
	ld a, [wSpriteInputPtr]
	ld e, a
	ld a, [wSpriteInputPtr + 1]
	ld d, a
	ld a, [gTileFlip] ; bit 1: ScaleSpriteByTwo was called
	ld b, a
	ld a, [wSpriteFlipped]
	or b
	ld [gTileFlip], a
	call GGPicPlanes
	ld a, [gPicBank]
	ld b, a
	ld c, PIC_SIZE
	call CopyVideoData
	xor a
	ld [gTileFlip], a
	ld [gPlanes], a
	ld [gPlanes + 1], a
	ret
;@@ engine/battle/scale_sprites.asm *
ScaleSpriteByTwo:
; back pictures are doubled while they go to VRAM: tell it to the next InterlaceMergeSpriteBuffers
	ld a, 2
	ld [gTileFlip], a
	ret
;@@ engine/battle/core.asm _LoadTrainerPic
;= all
;@@ engine/battle/init_battle.asm _LoadTrainerPic 375c3bb0
_LoadTrainerPic:
; wTrainerPicPointer contains pointer to pic
;= 2-7
	ld a, BANK(RedPicFront)
	jr nz, .loadSprite
	ld a, [wTrainerClass] ; Jessie & James are Rockets: their picture is in the same bank
	dec a
	ld hl, TrainerPicBanks
	ld c, a
	ld b, 0
	add hl, bc
	ld a, [hl]
;= 11-13
	jp LoadUncompressedSpriteData
;@@ engine/battle/animations.asm BattleAnimWriteOAMEntry e99f97da
;= 1-4
; attributes = palette of the mon that is on the same side of the screen
;= 8-11
;= 18-20
;= 26-27
	ld a, OAM_SUB_1 ; the player's
	jr c, .left
	add a
.left
;= 29-30
;@@ engine/battle/animations.asm ShakeEnemyHUD_WritePlayerMonPicOAM 7b81b8c3
; the 2 rows above line 56. The original copies 5: too many to upload in one frame
;= 1-2
;= 4-13
	ld b, 2
;= 15-21
	ld a, d
	add 5
	ld d, a
;= 24-27
;@@ engine/battle/animations.asm AnimationShakeEnemyHUD 884aa6f9
AnimationShakeEnemyHUD:
; Shakes the background above line 56 (the enemy HUD), like the original does by covering the rest
; with the window. The part of the player's pic that is above that line becomes sprites.
;= 5-8
;= 15-16
; the window hides the whole background and does not scroll: away with it
;= 20-21
	call ShakeEnemyHUD_WritePlayerMonPicOAM
	call Delay3 ; 14 tiles to upload before the background goes
	hlcoord 1, 5
	lb bc, 2, 7
	call ClearScreenArea
	call Delay3
	lb bc, 32, 2 ; frames, pixels
.loop
	ld a, c
	ldh [hSCX], a
	call DelayFrame
.wait
	ldh a, [rLY]
	cp 56
	jr nz, .wait
	xor a
	call GGSplitSCX
	dec b
	jr z, .done
	bit 0, b
	jr nz, .loop
	xor a ; change direction every two frames
	sub c
	ld c, a
	jr .loop
.done
;= 10-11
	call AnimationShowMonPic
	call ClearSprites
;= 67-68
;= 76-78
	ret
