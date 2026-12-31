"""Yellow: scripts of the maps. See src/edits.py for the format."""
EDITS = [
    # the list had no end: the search went on through the code after it, which is not the same here
    ('scripts/PokemonTower2F.asm', '\tdb $0F ; end?', '\tdb -1 ; end'),
    # the register of the refresh counts only to 127, so each number was never more than that above the one before:
    # twice that and the line of the picture make a byte that takes all values, as the original's timer
    ('engine/math/random.asm', '\tldh a, [rDIV]\n', '\tdb $db, VDP_VLINE\n\tld c, a\n\tdb $ed, $5f\n\tadd a\n\txor c\n', 2),
]
