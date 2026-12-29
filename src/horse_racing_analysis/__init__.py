"""Horse racing analysis: ratings, sires, families, and the days between races.

Each study is a module of its own and works on plain lists of your own too: :mod:`.ratings`, :mod:`.sires`, :mod:`.families` and :mod:`.days`.
"""

from . import days, families, ratings, sires
from ._version import __version__

__all__ = ["days", "families", "ratings", "sires", "__version__"]
