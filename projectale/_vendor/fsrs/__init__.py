"""The FSRS scheduler: py-fsrs 6.3.4, https://github.com/open-spaced-repetition/py-fsrs (MIT).

A copy, so that nobody has to install anything besides Projectale. Changed from the original:
imports are relative, typing_extensions is imported for type checking only, and the optimizer,
which needs PyTorch, is left out.
"""
from .card import Card
from .rating import Rating
from .scheduler import Scheduler

__all__ = ["Card", "Rating", "Scheduler"]
