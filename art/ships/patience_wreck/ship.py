"""The wreck of the Patience: the same ship, nine years after raiders took her in the Grindstone.

A hole in the port side, plates gone and drifting, every lamp still on. Leopold Nash sweeps the crew decks.
"""
from patience.ship import build as patience


def build():
    return patience(wreck=True)
