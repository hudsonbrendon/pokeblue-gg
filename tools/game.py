"""Which game is built and checked: GAME=red, blue or yellow (default: blue) in the environment."""
import os, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
GAME = os.environ.get('GAME', 'blue')
YELLOW = GAME == 'yellow'
REF = ROOT/('ref/pokeyellow' if YELLOW else 'ref/pokered')
OUT = pathlib.Path(os.environ['OUT']).resolve() if 'OUT' in os.environ else ROOT/('build/yellow' if YELLOW else 'build')
GEN = OUT/'gen' if YELLOW else ROOT/'gen'
