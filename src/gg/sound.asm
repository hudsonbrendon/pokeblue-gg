; The sound engines still write the Game Boy's registers, now shadows in RAM. Once per frame they are
; played on the PSG: pulse 1 and 2 on tones 0 and 1, wave on tone 2, noise on noise.
; Duty cycles have no equivalent. Length counters are not emulated: no sound data enables them.

DEF ENV_TO_FREQ EQU 1 ; NRx2 -> NRx3
DEF ENV_TO_GO   EQU 2 ; NRx2 -> NRx4

GGSound::
	ldh a, [rAUDTERM]
	out_a $06 ; stereo: same layout as NR51
	ldh a, [rAUDENA]
	rlca
	ld a, 15
	jr nc, .master ; sound off
	ldh a, [rAUDVOL]
	and 7
	ld e, a
	ld d, 0
	ld hl, .masterVolume
	add hl, de
	ld a, [hl]
.master
	ld [gSndMaster], a

; pulse 1
	call .sweep
	ld hl, rAUD1ENV
	ld de, gSnd1
	call .envelope
	or $90
	out_a PSG_PORT
	ld hl, rAUD1LOW
	call .period
	ld c, $80
	call .tone
; pulse 2
	ld hl, rAUD2ENV
	ld de, gSnd2
	call .envelope
	or $b0
	out_a PSG_PORT
	ld hl, rAUD2LOW
	call .period
	ld c, $a0
	call .tone
; wave
	ldh a, [rAUD3ENA]
	rlca
	ld a, 15
	jr nc, .wave
	ldh a, [rAUD3LEVEL]
	rlca
	rlca
	rlca
	and 3
	ld e, a
	ld d, 0
	ld hl, .waveVolume
	add hl, de
	ld a, [hl]
	call .addMaster
.wave
	or $d0
	out_a PSG_PORT
	ld hl, rAUD3LOW
	call .period
	add hl, hl ; the wave is 32 samples long: half the frequency of a pulse
	ld c, $c0
	call .tone
; noise
	ldh a, [rAUD4GO]
	rlca
	ldh a, [rAUD4POLY]
	ld hl, gSndNoise
	jr c, .setNoise
	cp [hl]
	jr z, .sameNoise
.setNoise
	ld [hl], a
	ld b, a
	and 7
	ld e, a
	ld d, 0
	ld hl, .noiseShift
	add hl, de
	ld a, b
	rrca
	rrca
	rrca
	rrca
	and 15
	sub [hl]
	jr nc, .notHigh
	xor a
.notHigh
	cp 3
	jr c, .notLow
	ld a, 2
.notLow
	or $e4
	out_a PSG_PORT
.sameNoise
	ld hl, rAUD4ENV
	ld de, gSnd4
	call .envelope
	or $f0
	out_a PSG_PORT
	ret

; hl = NRx2, de = volume and frame counter -> a = attenuation
.envelope
	ld b, [hl]
	inc hl
	inc hl
	bit 7, [hl]
	res 7, [hl]
	jr z, .running
	ld a, b ; note on
	rrca
	rrca
	rrca
	rrca
	and 15
	ld [de], a
	inc de
	ld a, b
	and 7
	ld [de], a
	dec de
	jr .volume
.running ; one step every n/64 s, taken as n frames
	ld a, b
	and 7
	jr z, .volume
	ld c, a
	inc de
	ld a, [de]
	dec a
	ld [de], a
	jr nz, .notYet
	ld a, c
	ld [de], a
	dec de
	ld a, [de]
	bit 3, b
	jr z, .fadeOut
	cp 15
	jr z, .volume
	inc a
	jr .step
.fadeOut
	and a
	jr z, .volume
	dec a
.step
	ld [de], a
	jr .volume
.notYet
	dec de
.volume
	ld a, [de]
	ld e, a
	ld d, 0
	ld hl, .attenuation
	add hl, de
	ld a, [hl]
.addMaster
	ld hl, gSndMaster
	add [hl]
	cp 15
	ret c
	ld a, 15
	ret

; hl = NRx3 -> hl = PSG divider of a pulse channel: (2048 - x) * 0.8516, 4 cents flat on every channel
.period
	ld e, [hl]
	inc hl
	ld a, [hl]
	and 7
	ld d, a
	ld hl, 2048
	and a
	sbc_hl_de
	ld d, h
	ld e, l
IF DEF(_YELLOW)
; in eighths, with x = 2048 - NRx3: 7x - x / 8 - x / 16 + x / 64 = 8x * 0.85352, a fifth of a cent flat.
; Whole numbers all along the way made the high notes a third of a semitone flat.
	add hl, hl
	add hl, hl
	add hl, hl
	and a
	sbc_hl_de
	call .div8
	srl d
	rr e
	and a
	sbc_hl_de
	srl d
	rr e
	srl d
	rr e
	add hl, de
	ret
ELSE
	call .div8
	call .div8
	srl d
	rr e
	and a
	sbc_hl_de
	ret
ENDC
.div8 ; de /= 8, hl -= de
	srl d
	rr e
	srl d
	rr e
	srl d
	rr e
	and a
	sbc_hl_de
	ret

; hl = divider, c = register
.tone
IF DEF(_YELLOW)
	ld de, 4 ; eighths -> nearest whole number
	add hl, de
.octave
	ld a, h
	cp 4 * 8
	jr c, .inRange
	srl h ; below 109 Hz: one octave up
	rr l
	inc hl
	inc hl
	jr .octave
.inRange
	srl h
	rr l
	srl h
	rr l
	srl h
	rr l
ELSE
	ld a, h
	cp 4
	jr c, .inRange
	srl h ; below 109 Hz: one octave up
	rr l
	jr .tone
.inRange
ENDC
	ld a, l
	and 15
	or c
	out_a PSG_PORT
	add hl, hl
	add hl, hl
	add hl, hl
	add hl, hl
	ld a, h
	out_a PSG_PORT
	ret

; pulse 1 frequency sweep, 128 Hz steps taken as two per frame; Yellow: two and 35/256
.sweep
	ldh a, [rAUD1SWEEP]
	ld b, a
	and 7
	ret z ; no shift
	ld c, a
	ld a, b
	rrca
	rrca
	rrca
	rrca
	and 7
	ret z ; no period
	ld d, a
	ld hl, gSndSweep
	ldh a, [rAUD1HIGH]
	rlca
	jr nc, .sweepRunning
	ld [hl], d
IF DEF(_YELLOW)
	jr .sweepAhead
ELSE
	ret
ENDC
.sweepRunning
IF DEF(_YELLOW)
	ld a, [gSndClock]
	add 35
	ld [gSndClock], a
	ld a, [hl]
	sbc 2
ELSE
	ld a, [hl]
	sub 2
ENDC
	jr z, .sweepStep
	jr nc, .sweepLater
.sweepStep
	add d
	ld [hl], a
IF DEF(_YELLOW)
	push de
	call .oneStep
	pop de
	ld hl, gSndSweep
	ld a, [hl]
	dec a
	bit 7, a
	ret z
	inc a ; a short period: one more step in this frame
	jr .sweepStep
.oneStep
	call .nextFrequency
	bit 3, h
	jr nz, .sweepOff
	ld a, l
	ldh [rAUD1LOW], a
	ld a, h
	ldh [rAUD1HIGH], a
; the hardware looks one step ahead, at the start of a note too, and switches the channel off if that is out of range
.sweepAhead
	bit 3, b
	ret nz
	call .nextFrequency
	bit 3, h
	ret z
.sweepOff
	xor a
	ld [gSnd1], a
	ldh [rAUD1ENV], a
	ret
; b = NR10 -> hl = frequency after one more step
.nextFrequency
	ld a, b
	and 7
	ld c, a
ENDC
	ldh a, [rAUD1LOW]
	ld l, a
	ldh a, [rAUD1HIGH]
	and 7
	ld h, a
	ld d, h
	ld e, l
.shift
	srl d
	rr e
	dec c
	jr nz, .shift
	bit 3, b
	jr nz, .sweepDown
	add hl, de
IF DEF(_YELLOW)
	ret
.sweepDown
	and a
	sbc_hl_de
	ret
ELSE
	bit 3, h
	jr z, .setFrequency
	xor a ; out of range: silence
	ld [gSnd1], a
	ldh a, [rAUD1ENV]
	and $f8
	ldh [rAUD1ENV], a
	ret
.sweepDown
	and a
	sbc_hl_de
.setFrequency
	ld a, l
	ldh [rAUD1LOW], a
	ld a, h
	ldh [rAUD1HIGH], a
	ret
ENDC
.sweepLater
	ld [hl], a
	ret

.attenuation ; 2 dB units
	db 15, 12, 9, 7, 6, 5, 4, 3, 3, 2, 2, 1, 1, 1, 0, 0
.masterVolume
	db 9, 6, 4, 3, 2, 1, 1, 0
.waveVolume ; mute, 100%, 50%, 25%; the waves are softer than a square
	db 15, 2, 5, 8
.noiseShift ; per divisor code: the highest clock shift that still sounds like the PSG's fastest noise
	db 6, 5, 4, 4, 3, 3, 3, 2
