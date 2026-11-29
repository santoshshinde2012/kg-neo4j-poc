"""Two palettes (GitHub light and dark) and the geometry shared by every figure.

Geometry is on a 4 px grid: cards 56 px high, a 28 px icon tile, 12 px card radius, 1 px card border, 1.5 px
connectors. Colors follow GitHub Primer so figures sit naturally on both GitHub themes.
"""

from __future__ import annotations

from dataclasses import dataclass

CARD_H = 56
CARD_R = 12
TILE = 28
TILE_R = 8
ICON = 18
PAD = 14
GAP = 10
LABEL_SIZE = 13
CLUSTER_R = 16


@dataclass(frozen=True, slots=True)
class Tone:
    tile: str
    fg: str
    stroke: str


@dataclass(frozen=True, slots=True)
class Theme:
    name: str
    card: str
    card_stroke: str
    text: str
    muted: str
    edge: str
    cluster: str
    cluster_stroke: str
    tones: dict[str, Tone]


LIGHT = Theme(
    name="light",
    card="#FFFFFF",
    card_stroke="#D0D7DE",
    text="#1F2328",
    muted="#59636E",
    edge="#8C959F",
    cluster="#F6F8FA",
    cluster_stroke="#D8DEE4",
    tones={
        "neutral": Tone("#EAEEF2", "#59636E", "#D0D7DE"),
        "accent": Tone("#DDF4FF", "#0969DA", "#54AEFF"),
        "ok": Tone("#DAFBE1", "#1A7F37", "#4AC26B"),
        "warn": Tone("#FFF8C5", "#9A6700", "#D4A72C"),
        "danger": Tone("#FFEBE9", "#CF222E", "#FF8182"),
    },
)

DARK = Theme(
    name="dark",
    card="#161B22",
    card_stroke="#30363D",
    text="#E6EDF3",
    muted="#9198A1",
    edge="#6E7681",
    cluster="#0F141B",
    cluster_stroke="#262C36",
    tones={
        "neutral": Tone("#21262D", "#9DA7B3", "#30363D"),
        "accent": Tone("#0D2A4F", "#58A6FF", "#1F6FEB"),
        "ok": Tone("#0F2D1B", "#3FB950", "#238636"),
        "warn": Tone("#2D2208", "#D29922", "#9E6A03"),
        "danger": Tone("#3C1117", "#F85149", "#DA3633"),
    },
)

THEMES = (LIGHT, DARK)
