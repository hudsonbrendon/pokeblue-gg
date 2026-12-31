; Pikachu's voice: samples of one bit on the PSG. The rest of the sound code is the original.

;@@ audio/pikachu_pcm.asm PlayPikachuSoundClip f99f8a92
; With a period of 1 a tone channel puts out a constant level, that of its volume. It goes from silence to the
; middle of the two levels of the clip in small steps, and back after it: one jump would be a click.
; Between silence and full volume there is half the swing of a square wave in the emulators, that make the waves of
; the chip symmetrical, and all of it if they are not. Half a second channel puts the clip between the two.
; The other channels are mute meanwhile. GGSound sets everything again on the next frame.
;= 1
;= 5-25
;= 28-29
	ld hl, .setUp
	ld bc, (.setUpEnd - .setUp) << 8 | PSG_PORT
	otir
	ld a, $66 ; tones 1 and 2 on both sides, nothing else
	out_a $06
	ld a, $de
.fadeIn ; 14 steps of 0.16 ms
	out_a PSG_PORT
	ld b, 40
.waitIn
	djnz .waitIn
	dec a
	cp $d0
	jr nz, .fadeIn
;= 62-64
	ld a, $bf
	out_a PSG_PORT
	ld a, $d1
.fadeOut
	out_a PSG_PORT
	ld b, 40
.waitOut
	djnz .waitOut
	inc a
	cp $e0
	jr nz, .fadeOut
	; the envelopes went on during the clip on the Game Boy: a fading note is over by now
	ld hl, gSnd1
	ldh a, [rAUD1ENV]
	call .endNote
	ldh a, [rAUD2ENV]
	call .endNote
	ldh a, [rAUD4ENV]
	call .endNote
	; forget the interrupts of the clip: a late one would switch the display off in the middle of the picture
	in_a VDP_CTRL
;= 65-69
;= 83-93
.endNote
	and $f ; 1-7: fades out
	jr z, .held
	cp 8
	jr nc, .held
	ld [hl], 0
.held
	inc hl
	inc hl
	ret
.setUp
	db $df, $c1, $00, $bf, $a1, $00 ; tones 2 and 1: mute, period 1
.setUpEnd

;@@ home/pikachu_cries.asm * f0fea545
; b = bank, hl = clip: number of bytes, then one bit per sample, the high one first.
; A sample takes 45 machine cycles on the Game Boy: 1440 clocks of 4.194304 MHz per byte, 343.32 us. Here a byte takes
; 1229 cycles of 3.579545 MHz, 343.34 us. Whoever changes this loop has to count again.
;= 1
;= 3-10
.byte
	ld d, [hl]
	inc hl
	ld e, 8
.sample ; 154 cycles, 151 for the last one of the byte
	sla d
	sbc a
	cpl
	and $0f
	or $d0 ; volume of tone 2: $d0 = loudest for a set bit, $df = mute
	out_a PSG_PORT
	xor $60
	or 3 ; tone 1: $b3 or $bf
	out_a PSG_PORT
	dec e
	jr z, .last
	ld a, 3
.wait
	dec a
	jr nz, .wait
	nop
	nop
	cp [hl]
	jr .sample
.last
	nop
	cp [hl]
	cp [hl]
	cp [hl]
	dec bc
	ld a, b
	or c
	jp nz, .byte
;= 29-31
