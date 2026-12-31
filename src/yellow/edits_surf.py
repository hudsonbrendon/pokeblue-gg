"""Yellow: Pikachu's Beach and the printer. See src/edits.py for the format."""
EDITS = [
    # the shadow of the OAM does not have to follow the sprite data
    ('engine/minigame/surfing_pikachu.asm', '\tld hl, wSpriteDataEnd\n', '\tld hl, wShadowOAM\n'),
    # the HP are not sprites, the others move up
    ('engine/minigame/surfing_pikachu.asm', '\tld a, 15 * OBJ_SIZE\n', '\tld a, 10 * OBJ_SIZE\n'),
    ('engine/minigame/surfing_pikachu.asm', 'wShadowOAMSprite04XCoord', 'wShadowOAMSprite00XCoord'),
    ('engine/minigame/surfing_pikachu.asm', 'wShadowOAMSprite05XCoord', 'wShadowOAMSprite01XCoord', 2),
    # the second page of a printed Pokedex entry
    ('engine/menus/pokedex.asm', ('Pokedex_PrepareDexEntryForPrinting:\n', 30, 'f280d709'), ''),
]
