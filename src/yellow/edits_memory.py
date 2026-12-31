"""Yellow: RAM, the size of the save, sections that go away. See src/edits.py for the format."""
import re

EDITS = [
    # the palettes for the Game Boy Color; the battle animations also use wBattleObjPalID without one
    ('ram/wram.asm', ('SECTION "CGB Palette Data", WRAM0\n', 9, '2feeffbb'), ';= 1\n;= 8\n'),
    ('ram/wram.asm', '\tds $eb - 1\n', '\tds $d0 - 1\n'),
    # gaps that the common transform leaves: this one pads to a fixed size, the next one is inside a union
    ('ram/wram.asm', '\tds 128 - (wYellowVersionMemoryEnd - wYellowVersionMemory)\n', ''),
    ('ram/wram.asm', '\tds 18\nENDU\n', 'ENDU\n'),
    # Yellow's second lock is in one of two cans; the second byte was in the gap after this, now the first of the events
    ('ram/wram.asm', 'wSecondLockTrashCanIndex:: db\n', 'wSecondLockTrashCanIndex:: dw\n'),
    # what the save has room for, see gg/save_ram.asm
    ('constants/pokemon_data_constants.asm', 'DEF HOF_TEAM_CAPACITY EQU 50', 'DEF HOF_TEAM_CAPACITY EQU 14'),
    # a bank of garbage
    ('main.asm', ('SECTION "bank30", ROMX\n', 8, '7953c79e'), ''),
]

SKIP = [
    ('ram/wram.asm', ('; the stack grows downward\n', 2, 'c260f0eb')),
    ('constants/pokemon_data_constants.asm', 'DEF HOF_TEAM_CAPACITY EQU 50'),
    # evolution.asm is in a bank with room here
    ('main.asm', 'INCLUDE "engine/movie/evolution.asm"\n'),
]

# state of the original unpacker of pictures (home/uncompress.asm)
UNPACKER = 'CurPosX CurPosY Width Height InputCurByte InputBitCounter OutputBitOffset LoadFlags UnpackMode ' \
           'OutputPtr OutputPtrCached DecodeTable0Ptr DecodeTable1Ptr'.split()


def transform(files):
    f = 'ram/wram.asm'; t = files[f]

    def cut(start, end):
        nonlocal t
        assert t.count(start) == 1 and t.count(end) == 1, (start, end)
        i, j = t.index(start), t.index(end)
        assert i < j, (start, end)
        block, t = t[i:j], t[:i] + t[j:]
        return block, i

    # the gaps inside these two: Yellow clears them by their labels
    for name in 'wBattleStatusData', 'wGameProgressFlags':
        block, i = cut(name + '::', name + 'End::')
        t = t[:i] + re.sub(r'\n\tds \d+(?=\n)', '', block) + t[i:]
    for name in UNPACKER:
        t, n = re.subn(rf'\nwSprite{name}:: d[bw](?=\n)', '', t)
        assert n == 1, name
    # the names of the moves are printed as soon as they are written: they can share memory with
    # the end of the blocks around the player, which the screen backups at its start already destroy
    line = 'wMovesString:: ds NUM_MOVES * MOVE_NAME_LENGTH\n'
    assert t.count(line) == 1
    t = t.replace(line, '')
    end = t.index('\nENDU', t.index('\nwTileMapBackup::'))
    t = t[:end] + '\nNEXTU\n\tds SCREEN_AREA\n' + line + t[end + 1:]
    # wild monsters come with every map and the enemy's party with every battle: not saved
    block, _ = cut('UNION\nwGrassRate::', 'wTrainerHeaderPtr::')
    files[f] = t.rstrip('\n') + '\n\nSECTION "Enemy Party", WRAM0\n\n' + block

    f = 'ram/hram.asm'; depth, out = 0, []
    for l in files[f].split('\n'):
        depth += (l == 'UNION') - (l == 'ENDU')
        if depth or not re.match(r'\tds \d+$', l) or out[-1].endswith('::'): out.append(l)
    files[f] = '\n'.join(out)
