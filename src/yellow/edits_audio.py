"""Yellow's sound: see also patch/audio.asm"""
EDITS = [
    # padding of the original's bank $20
    ('audio.asm', 'IF !DEF(_DEBUG)\n\tINCBIN "garbage/bank20.2bpp", 185\nENDC\n', ''),
    # switched off, the wave channel is silent until its next note even if it is switched on at once: the shadow
    # register has to stay off for that. Every note switches it on.
    ('audio/engine_1.asm', '\tld a, AUD3ENA_ON\n\tldh [rAUD3ENA], a\n.skipSfxChannel3\n', '.skipSfxChannel3\n'),
]
