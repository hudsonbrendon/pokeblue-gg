"""The opening of the game, up to the first battle. Shared by the checks."""
from play import *
def to_pallet(p):
    p.new_game(); p.walk('right1 up5 right3'); p.run(60); p.walk('down5 left4 down1'); p.walk('down1')
def to_lab(p):
    to_pallet(p); p.walk('right5 up6'); p.run(60)
    p.until(lambda: p.peek('wCurMap') == 40, 'a', 30)          # Oak leads the way
    p.until(lambda: p.peek('wOaksLabCurScript') >= 6, 'a', 30)  # everybody has talked
    p.run(60)
def to_battle_red(p, ball=0):
    """ball 0-2: Charmander, Squirtle, Bulbasaur"""
    to_lab(p); p.until(lambda: not p.peek('wFontLoaded') & 1, 'b', 30) # the last press may have started another talk
    p.walk('down1 ' + f'right{ball+1}'); p.tap('up', rest=20); p.tap('a', rest=60)
    p.until(lambda: p.peek('wPartyCount') == 1, 'a', 30)
    p.until(lambda: 'nickname' in p.text(), 'a', 30); p.run(60)
    p.until(lambda: p.peek('wOaksLabCurScript') >= 10, 'b', 30); p.run(100)

def free(p, limit=200):
    """waits until the script gives the player back: a step down and one up both work"""
    for i in range(limit):
        q = p.pos(); p.run(18, ['down']); p.run(30); r = p.pos()
        if r != q:
            p.run(18, ['up']); p.run(30)
            if p.pos() == q or p.pos() != r and i > 3: return
        p.run(4, ['b']); p.run(16)
    raise RuntimeError(f'{p.kind}: the script never ends, at {p.pos()}')
def to_battle_yellow(p):
    """Pikachu in the grass, Eevee taken by the rival, Pikachu from Oak; the rival waits near the door"""
    p.new_game(); p.walk('right2 up5 right2'); p.run(60); p.walk('down5 left4 down3'); p.run(60); p.walk('right5 up5')
    try: p.walk('up1')
    except RuntimeError: pass # Oak was faster
    p.until(lambda: p.pos()[2] == 40, 'a', 40); p.run(400); free(p)
    if p.pos()[1] == 3: p.walk('down1')
    p.walk('right2'); p.tap('up', rest=20); p.mash('a', 14, 50); free(p)
    x, y, _ = p.pos()
    if y != 5: p.walk(f'down{5-y}' if y < 5 else f'up{y-5}')
    if x > 5: p.walk(f'left{x-5}')
    p.walk('up2'); p.tap('up', rest=20)
    p.until(lambda: p.peek('wPartyCount') == 1, 'a', 50); p.mash('b', 10, 50); free(p)
to_battle = to_battle_yellow if YELLOW else to_battle_red
