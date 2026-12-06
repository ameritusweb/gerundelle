"""Where this domain finds Gerundelle, its sibling domains and its outside tools, in the gerundelle repository.

- Gerundelle: reference/v6, or $GERUNDELLE. It is put first on sys.path here, and $GERUNDELLE is set to it.
- A sibling domain: domains/<name> (domain("tetris", "run.py")). Cognitive chess v4 reads cognitive chess v2 (today's code) as its sibling.
- The engines: Stockfish $STOCKFISH, else `stockfish` on PATH (the mate oracle, the blunder check, the territory assumptions' tool);
  Rebel $REBEL and Leela $LC0_DIR with its nets in $LC0_NETS_DIR (the evidence arms only; unset, those arms cannot run).
- Warp chess's self-play openings (optional, only gameworld.opening_rooms reads them): $MINI_GAMES, else "mini_games" beside the
  repository.
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
GERUNDELLE = os.environ.get("GERUNDELLE", os.path.join(REPO, "reference", "v6")).replace("\\", "/")
os.environ.setdefault("GERUNDELLE", GERUNDELLE)
STOCKFISH = os.environ.get("STOCKFISH") or shutil.which("stockfish") or "stockfish"
REBEL = os.environ.get("REBEL", "rebel")
LC0_DIR = os.environ.get("LC0_DIR", "")
LC0_NETS_DIR = os.environ.get("LC0_NETS_DIR", "")
MINI_GAMES = os.environ.get("MINI_GAMES", os.path.join(os.path.dirname(REPO), "mini_games")).replace("\\", "/")
if GERUNDELLE not in sys.path:
    sys.path.insert(0, GERUNDELLE)


def domain(name, *rest):
    """A sibling domain's folder, or a file in it."""
    return os.path.join(REPO, "domains", name, *rest).replace("\\", "/")
