import os
import random

from free import __version__

ART = r"""
  ███████╗██████╗ ███████╗███████╗██╗██╗██╗
  ██╔════╝██╔══██╗██╔════╝██╔════╝██║██║██║
  █████╗  ██████╔╝█████╗  █████╗  ██║██║██║
  ██╔══╝  ██╔══██╗██╔══╝  ██╔══╝  ╚═╝╚═╝╚═╝
  ██║     ██║  ██║██║     ███████╗██║██║██║
  ╚═╝     ╚═╝  ╚═╝╚═╝     ╚══════╝╚═╝╚═╝╚═╝
"""

TAGLINES = [
    "kod yazar - terminal kullanir - web'e erisir",
    "6 saglayici - canli model listesi - tek terminal",
    "anahtarin sende, modeller API'den canli gelir",
]

COLORS = [
    "\033[1;31m",
    "\033[1;33m",
    "\033[1;32m",
    "\033[1;36m",
    "\033[1;35m",
]


def _supports_color():
    if os.environ.get("NO_COLOR"):
        return False
    return hasattr(os, "get_terminal_size") and os.environ.get("TERM") != "dumb"


def render():
    lines = ART.strip("\n").splitlines()
    color = random.choice(COLORS) if _supports_color() else ""
    reset = "\033[0m" if color else ""
    for line in lines:
        print(f"{color}{line}{reset}")
    tagline = random.choice(TAGLINES)
    print(f"{color}  Free!!! v{__version__}{reset} — {tagline}")
    print()
