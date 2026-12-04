"""The sign-in use case as one map: who asks, which documents each person may read, and why the same question ends
in a cited answer for some and a refusal for others.

Three shores. Left, the identity mainland: four people and Keycloak, where groups become passport stamps. Middle, the
token check and the knowledge-graph island with four walled districts (one per document, with its access rules).
Right, the answer shore, where each route lands as a cited answer or as the same refusal a missing document gets.

Rules as everywhere: no title, no text on routes, short labels beside the element, Tabler icons by concept, Inter
outlined into paths. The map has its own palette because it is drawn as terrain, not as cards.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from . import concepts, fonts, icons
from .canvas import Canvas
from .theme import Theme

W, H = 2100, 1240
LBL, SMALL = 20, 16.5
SW = 1.9  # effective icon stroke in px, the same for every icon and glyph
Point = tuple[float, float]

# geometry
AX = 770  # axis of the token-check column
ICX, ICY, IA, IB = 1270, 616, 400, 468  # the island
PPL, PASS = 100, 540
OX0, OX1 = 330, 470
OCX = (OX0 + OX1) / 2
ROWS = {"santosh": 250, "ravi": 460, "leo": 670, "dana": 880}
DOCK = {"santosh": 508, "ravi": 536, "leo": 564, "dana": 592}
DX, DW, DH, R0, PITCH = 1090, 360, 150, 190, 234
CYS = [R0 + 98 + i * PITCH for i in range(4)]
PIN_X, CITED_Y, REFUSE_Y = 1838, 288, 700
NODE_X = DX + 80
CHORD = math.sqrt(22**2 - 14**2)  # where a route 14 px off center meets a radius-22 circle
NCH = math.sqrt(26**2 - 14**2)
IN_X, OUT_X = 980, 1580
UY = 1125

# glyphs Tabler has no outline icon for
LIGHTHOUSE = (
    "M10 21l0.8 -12h2.4l0.8 12z M9 9h6 M10.2 9l1.8 -4 1.8 4 M5 21h14 M7.5 6.5l-3 -1.5 M16.5 6.5l3 -1.5 "
    "M7.5 10l-3 0.5 M16.5 10l3 0.5"
)
BOAT = "M3 15h18l-2.5 4.5h-13z M12 15v-11 M12 4.5l6 8.5h-6"
PIN = "M12 21s-6.5 -6.2 -6.5 -11a6.5 6.5 0 0 1 13 0c0 4.8 -6.5 11 -6.5 11z M9.3 10l1.9 1.9 3.6 -3.6"

PEOPLE = [
    ("santosh", "Santosh", "Procurement", "/procurement"),
    ("ravi", "Ravi", "Risk", "/risk"),
    ("leo", "Leo", "Legal", "/legal"),
    ("dana", "Dana", "Finance AP", "/finance/ap"),
]
DISTRICTS = [
    ("Risk register", "Risk · Procurement", True, [("W", 40), ("E", 40)], "held"),
    ("Contracts", "Procurement · Legal", True, [("W", 40), ("E", 40)], "release-notes"),
    ("Policy", "Everyone signed in", False, [("W", 40), ("E", 40)], "manual"),
    ("Vendor master", "Procurement · Finance", True, [("W", 24)], "database"),
]

LABEL = (
    "The sign-in use case as a map. Santosh, Ravi, Leo and Dana ask the same question. Keycloak turns their groups "
    "into token claims, a token check lets them onto the knowledge-graph island, and each route only enters the "
    "documents its groups may read. Santosh and Ravi reach the Risk register and get a cited answer; Leo and Dana "
    "get the same refusal a missing document gets. Anyone without a valid token is turned back with HTTP 401."
)


@dataclass(frozen=True, slots=True)
class MapColors:
    """The terrain palette for one theme."""

    paper: str
    ink: str
    sub: str
    teal: str
    dteal: str
    fence: str
    ok: str
    kc: str
    gate: str
    sand: str
    sand_line: str
    island: str
    district: str
    gray: str
    lanes: dict[str, str]
    island_ring: str
    coast_line: str
    frame: str
    kc_fill: str
    kc_pillar: str
    gate_fill: str
    district_inner: str
    open_wall: str
    link: str
    card_line: str
    stranger: str
    question: str
    compass_ring: str
    compass_a: str
    compass_b: str


COLORS = {
    "light": MapColors(
        paper="#FFFFFF",
        ink="#1F2937",
        sub="#3A434C",
        teal="#1F6F5E",
        dteal="#17594B",
        fence="#8E3150",
        ok="#2E7D4F",
        kc="#5A4A8C",
        gate="#7A5418",
        sand="#F8F4EB",
        sand_line="#E2D6BC",
        island="#F2F8F5",
        district="#FBFDFC",
        gray="#8C959F",
        lanes={"santosh": "#2563B0", "ravi": "#E07B00", "leo": "#6A3D9A", "dana": "#E0508A"},
        island_ring="#D3E5DF",
        coast_line="#E6D9BD",
        frame="#E5E7EB",
        kc_fill="#F7F4FB",
        kc_pillar="#DCD3EC",
        gate_fill="#F3EBDD",
        district_inner="#A9CCC1",
        open_wall="#6FA698",
        link="#7FB3A4",
        card_line="#D9DEE3",
        stranger="#6B747E",
        question="#1F4E79",
        compass_ring="#D5DBE1",
        compass_a="#E9EEF2",
        compass_b="#F4F6F8",
    ),
    "dark": MapColors(
        paper="#0D1117",
        ink="#E6EDF3",
        sub="#9DA7B3",
        teal="#3FA98F",
        dteal="#7FD1BC",
        fence="#E5799E",
        ok="#56C27E",
        kc="#A99BE6",
        gate="#D9A55A",
        sand="#17140F",
        sand_line="#3A3326",
        island="#0E1B18",
        district="#111F1C",
        gray="#6E7681",
        lanes={"santosh": "#58A6FF", "ravi": "#F0883E", "leo": "#B392F0", "dana": "#F778BA"},
        island_ring="#1D3730",
        coast_line="#332D21",
        frame="#30363D",
        kc_fill="#1A1729",
        kc_pillar="#2E2847",
        gate_fill="#2A2114",
        district_inner="#24463D",
        open_wall="#2F7A68",
        link="#3F806F",
        card_line="#30363D",
        stranger="#8B949E",
        question="#79B8FF",
        compass_ring="#30363D",
        compass_a="#21262D",
        compass_b="#161B22",
    ),
}


def smooth(pts: list[Point], closed: bool = True) -> str:
    """A Catmull-Rom curve through the points, as cubic Bezier path data."""
    n = len(pts)
    d = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(n if closed else n - 1):
        p0, p1, p2, p3 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        if not closed:
            p0, p3 = pts[max(i - 1, 0)], pts[min(i + 2, n - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}"
    return d + ("Z" if closed else "")


def scurve(x0: float, y0: float, x1: float, y1: float, k: float = 0.5) -> str:
    dx = (x1 - x0) * k
    return f"C{x0 + dx:.1f} {y0} {x1 - dx:.1f} {y1} {x1} {y1}"


def bez(t: float, p0: Point, c1: Point, c2: Point, p1: Point) -> Point:
    u = 1 - t
    x, y = (
        u**3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t**3 * d for a, b, c, d in zip(p0, c1, c2, p1, strict=True)
    )
    return x, y


def island(grow: float = 0.0) -> str:
    pts: list[Point] = []
    for i in range(40):
        t = 2 * math.pi * i / 40
        c, s = math.cos(t), math.sin(t)
        j = 1 + 0.018 * math.sin(3 * t + 1) + 0.012 * math.sin(5 * t + 2)
        pts.append(
            (
                ICX + IA * (1 + grow) * math.copysign(abs(c) ** (2 / 3), c) * j,
                ICY + IB * (1 + grow) * math.copysign(abs(s) ** (2 / 3), s) * j,
            )
        )
    return smooth(pts)


def coast_pts(base: float, off: float, phase: float) -> list[Point]:
    return [
        (base + off + 13 * math.sin(y / 70 + phase) + 8 * math.sin(y / 37 + phase * 2), y)
        for y in range(-110, H + 221, 110)
    ]


def coast_path(base: float, off: float, phase: float) -> str:
    return smooth(coast_pts(base, off, phase), closed=False)


class _Map:
    def __init__(self, t: Theme) -> None:
        self.c = Canvas(W, H, t, margin=0, label=LABEL)
        self.k = COLORS[t.name]
        self.sea: dict[str, tuple[Point, Point, Point, Point]] = {}

    # ------------------------------------------------------------------ primitives

    def out(self, markup: str) -> None:
        self.c.add(markup)

    def text(
        self,
        s: str,
        x: float,
        y: float,
        size: float = SMALL,
        weight: int = 400,
        color: str | None = None,
        anchor: str = "start",
        bg: str | None = None,
    ) -> None:
        face = fonts.face(fonts.SANS, weight)
        w = face.width(s, size)
        x -= {"start": 0.0, "middle": w / 2, "end": w}[anchor]
        d = face.path(s, x, y, size)
        if bg:
            self.out(f'<path d="{d}" fill="{bg}" stroke="{bg}" stroke-width="8" stroke-linejoin="round"/>')
        self.out(f'<path d="{d}" fill="{color or self.k.sub}"/>')

    def _glyph(self, inner: str, cx: float, cy: float, size: float, color: str) -> None:
        s = size / 24
        self.out(
            f'<g transform="translate({cx - size / 2:.2f} {cy - size / 2:.2f}) scale({s:.4f})" fill="none" '
            f'stroke="{color}" stroke-width="{SW / s:.3f}" stroke-linecap="round" stroke-linejoin="round">{inner}</g>'
        )

    def icon(self, concept: str, cx: float, cy: float, size: float, color: str) -> None:
        """A Tabler icon by concept key, centered on (cx, cy)."""
        self._glyph(icons.body(concepts.icon_name(concept)), cx, cy, size, color)

    def glyph(self, d: str, cx: float, cy: float, size: float, color: str) -> None:
        self._glyph(f'<path d="{d}"/>', cx, cy, size, color)

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        rx: float = 8,
        fill: str | None = None,
        stroke: str = "none",
        sw: float = 2,
        dash: str | None = None,
        op: float = 1.0,
    ) -> None:
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        self.out(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill or self.k.paper}" '
            f'stroke="{stroke}" stroke-width="{sw}"{ds} opacity="{op}"/>'
        )

    def circ(
        self,
        cx: float,
        cy: float,
        r: float,
        fill: str | None = None,
        stroke: str = "none",
        sw: float = 2,
        dash: str | None = None,
    ) -> None:
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        self.out(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill or self.k.paper}" stroke="{stroke}" '
            f'stroke-width="{sw}"{ds}/>'
        )

    def path(self, d: str, color: str, width: float, dash: str | None = None, op: float = 1.0) -> None:
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        self.out(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" '
            f'stroke-linejoin="round"{ds} opacity="{op}"/>'
        )

    def line(self, d: str, color: str, width: float) -> None:
        self.out(f'<path d="{d}" stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>')

    def trail(self, d: str, color: str, dash: str | None = None, width: float = 5) -> None:
        self.path(d, self.k.paper, width + 6)
        self.path(d, color, width, dash=dash)

    # ------------------------------------------------------------------ the map

    def draw(self) -> Canvas:
        self.background()
        self.mainland()
        self.sea_routes()
        self.token_check()
        for i, district in enumerate(DISTRICTS):
            self.district(i, *district[:4])
        self.entities()
        self.acl_refresh()
        self.island_routes()
        for i, district in enumerate(DISTRICTS):
            self.node(CYS[i], district[4])
        self.people()
        self.notes()
        self.outcome(
            CITED_Y,
            self.k.ok,
            "Cited answer",
            ("Replace single source", "for Widget-X"),
            True,
            "Source: Vendor Risk Register",
            "[E1]",
        )
        self.outcome(
            REFUSE_Y,
            self.k.fence,
            "Could not answer",
            ("I could not find this.", "Nothing is hinted"),
            False,
            "Same reply as missing data",
        )
        self.compass()
        return self.c

    def background(self) -> None:
        k = self.k
        self.out(
            f'<defs><clipPath id="keycloak-map-panel"><rect x="17" y="17" width="{W - 34}" height="{H - 34}" '
            f'rx="18"/></clipPath></defs><rect width="{W}" height="{H}" fill="{k.paper}"/>'
        )
        self.out('<g clip-path="url(#keycloak-map-panel)">')
        self.rect(0, 0, W, H, rx=0, sw=0)
        for g in (0.07, 0.14):
            self.path(island(g), k.island_ring, 1, op=0.9)
        self.out(f'<path d="{island()}" fill="{k.island}" stroke="{k.teal}" stroke-width="2"/>')
        for off in (30, 60):
            self.path(coast_path(635, off, 0), k.coast_line, 1, op=0.9)
        self.path(coast_path(1795, -30, 1.3), k.coast_line, 1, op=0.9)
        for base, phase, edge in ((635, 0.0, -20), (1795, 1.3, W + 20)):
            pts = coast_pts(base, 0, phase)
            d = coast_path(base, 0, phase)
            self.out(
                f'<path d="M{edge} {pts[0][1]} L{pts[0][0]:.1f} {pts[0][1]:.1f} {d[d.index("C") :]} '
                f'L{edge} {pts[-1][1]} Z" fill="{k.sand}" stroke="{k.sand_line}" stroke-width="2"/>'
            )
        self.out("</g>")
        self.rect(16, 16, W - 32, H - 32, rx=18, fill="none", stroke=k.frame, sw=1)

    def mainland(self) -> None:
        k = self.k
        self.rect(34, 56, 252, 920, rx=16, stroke=k.sand_line, sw=2, op=0.7)
        self.icon("ask", 70, 112, 26, k.question)
        self.text("Same question", 98, 100)
        self.text("Single-source risk", 98, 126, LBL, 600, k.ink)
        self.text("for Widget-X?", 98, 150, LBL, 600, k.ink)
        self.out(f'<path d="M52 186 L268 186" stroke="{k.sand_line}" stroke-width="2"/>')
        self.out(
            f'<path d="M{OX0 - 12} 205 L{OCX} 150 L{OX1 + 12} 205Z" fill="{k.kc_fill}" stroke="{k.kc}" '
            f'stroke-width="2" stroke-linejoin="round"/>'
        )
        self.icon("secrets", OCX, 188, 22, k.kc)
        self.rect(OX0, 205, OX1 - OX0, 785, rx=4, fill=k.kc_fill, stroke=k.kc, sw=2)
        for cx in (OX0 + 16, OX1 - 16):
            self.out(f'<path d="M{cx} 220 L{cx} 910" stroke="{k.kc_pillar}" stroke-width="2"/>')
        self.line(f"M{OX0 - 10} 990 L{OX1 + 10} 990", k.kc, 4)
        self.text("Keycloak", OCX, 108, LBL, 600, k.kc, "middle")
        self.text("Realm kgpoc", OCX, 130, anchor="middle")
        self.text("Teams become", OCX, 946, anchor="middle")
        self.text("passport stamps", OCX, 968, anchor="middle")

    def sea_routes(self) -> None:
        for key, y in ROWS.items():
            lane = self.k.lanes[key]
            self.trail(f"M{PPL} {y} L{PASS} {y}", lane)
            seg = ((PASS, y), (PASS + 96, y), (AX - 130, DOCK[key]), (AX - 40, DOCK[key]))
            self.sea[key] = seg
            d = f"M{seg[0][0]} {seg[0][1]} C{seg[1][0]} {seg[1][1]} {seg[2][0]} {seg[2][1]} {seg[3][0]} {seg[3][1]}"
            self.path(d, self.k.paper, 9)
            self.path(d, lane, 4, dash="10 9")

    def token_check(self) -> None:
        k = self.k
        gx0, gw = AX - 24, 48
        for y0, concept, up in ((430, "support", True), (606, "secrets", False)):
            for mx in (gx0, gx0 + 18, gx0 + 36):  # battlements on the outer end of each tower
                self.rect(mx, y0 - 11 if up else y0 + 63, 12, 12, rx=2, fill=k.gate_fill, stroke=k.gate, sw=3)
            self.rect(gx0, y0, gw, 64, rx=4, fill=k.gate_fill, stroke=k.gate, sw=3)
            self.icon(concept, AX, y0 + 32, 26, k.gate)
        self.text("Token check", AX, 394, LBL, 600, k.gate, "middle", bg=k.paper)
        for i, s in enumerate(["Signed by realm", "Right audience", "Not expired"]):
            self.text(s, AX, 722 + i * 22, anchor="middle", bg=k.paper)
        self.out(
            f'<path d="M{AX} 780 L{AX} 800" stroke="{k.gate}" stroke-width="2" stroke-dasharray="2 6" '
            f'stroke-linecap="round"/>'
        )
        self.circ(AX, 828, 28, stroke=k.gate, sw=2)
        self.glyph(LIGHTHOUSE, AX, 828, 34, k.gate)
        self.text("Request ID", AX, 888, LBL, 600, k.ink, "middle", bg=k.paper)
        self.text("on every reply", AX, 910, anchor="middle", bg=k.paper)

    def district(self, i: int, label: str, rights: str, restricted: bool, gates: list[tuple[str, int]]) -> None:
        k = self.k
        y = R0 + i * PITCH
        self.rect(
            DX,
            y,
            DW,
            DH,
            rx=16,
            fill=k.district,
            stroke=k.teal if restricted else k.open_wall,
            sw=3,
            dash=None if restricted else "9 7",
        )
        self.rect(DX + 6, y + 6, DW - 12, DH - 12, rx=11, fill="none", stroke=k.district_inner, sw=1)
        for side, half in gates:
            gx = DX if side == "W" else DX + DW
            cy = y + 98
            self.rect(gx - 5, cy - half, 10, 2 * half, rx=0, fill=k.district)
            for py in (cy - half, cy + half):
                self.line(f"M{gx - 7} {py} L{gx + 7} {py}", k.teal, 3)
        color = k.fence if restricted else k.teal
        self.circ(DX + DW, y, 15, stroke=color, sw=2)
        self.icon("permission" if restricted else "roles", DX + DW, y, 17, color)
        self.text(label, DX + 28, y + 32, LBL, 600, k.ink)
        self.text(rights, DX + 28, y + 54)

    def pill(self, x: float, y: float, label: str) -> None:
        w = fonts.face(fonts.SANS, 500).width(label, SMALL) + 28
        self.rect(x - w / 2, y - 15, w, 30, rx=15, stroke=self.k.link, sw=2)
        self.text(label, x, y + 5.5, SMALL, 500, self.k.dteal, "middle")

    def entities(self) -> None:
        """Entity pills sit in the gaps and touch only the districts that mention them."""
        k = self.k
        g1 = R0 + DH + (PITCH - DH) / 2
        g3 = R0 + 2 * PITCH + DH + (PITCH - DH) / 2
        ents = [(1165, g1, "Project Orion", (0, 1)), (1322, g1, "Widget-X", (0, 1)), (1250, g3, "Globex Inc", (2, 3))]
        for x, y, _, ds in ents:
            for di in ds:
                wy = R0 + di * PITCH + DH if di == min(ds) else R0 + di * PITCH
                self.out(f'<path d="M{x} {y} L{x} {wy}" stroke="{k.link}" stroke-width="2"/>')
                self.circ(x, wy, 3.5, fill=k.link)
        for x, y, label, _ in ents:
            self.pill(x, y, label)
        my = CYS[3]
        self.out(f'<path d="M{NODE_X + 26} {my} L1290 {my}" stroke="{k.link}" stroke-width="2"/>')
        w = fonts.face(fonts.SANS, 500).width("Delta Logistics", SMALL) + 28
        self.pill(1290 + w / 2, my, "Delta Logistics")

    def acl_refresh(self) -> None:
        """A dashed path opens between the Risk register and Contracts when the source adds Legal."""
        k = self.k
        axl = DX + DW - 38
        g1 = R0 + DH + (PITCH - DH) / 2
        d = f"M{axl} {R0 + DH + 2} L{axl} {R0 + PITCH - 2}"
        self.path(d, k.paper, 8)
        self.path(d, k.lanes["leo"], 3, dash="3 8", op=0.9)
        self.circ(axl, g1, 16, stroke=k.ok, sw=2)
        self.icon("reset", axl, g1, 20, k.ok)
        self.text("acl-refresh adds Legal", axl + 28, g1 - 4, SMALL, 600, k.ink)
        self.text("Leo gets the answer", axl + 28, g1 + 18)

    def island_routes(self) -> None:
        """Each S-curve ends well left of the districts and then runs straight through a wall gate."""
        lanes = self.k.lanes
        sy = (CYS[0] - 14, CYS[0] + 14)
        for key, y1 in (("santosh", sy[0]), ("ravi", sy[1])):
            self.trail(
                f"M{AX - 40} {DOCK[key]} L800 {DOCK[key]} "
                + scurve(800, DOCK[key], IN_X, y1)
                + f" L{NODE_X - NCH:.1f} {y1}",
                lanes[key],
            )
            self.trail(f"M{NODE_X + NCH:.1f} {y1} L{PIN_X - CHORD:.1f} {y1}", lanes[key])
        merge = (REFUSE_Y - 14, REFUSE_Y + 14)
        for key, cy, my in (("leo", CYS[1], merge[0]), ("dana", CYS[2], merge[1])):
            self.trail(
                f"M{AX - 40} {DOCK[key]} L800 {DOCK[key]} "
                + scurve(800, DOCK[key], IN_X, cy)
                + f" L{NODE_X} {cy} L{OUT_X} {cy} "
                + scurve(OUT_X, cy, OUT_X + 120, my)
                + f" L{PIN_X - CHORD:.1f} {my}",
                lanes[key],
            )

    def node(self, cy: float, concept: str) -> None:
        self.circ(NODE_X, cy, 26, stroke=self.k.teal, sw=2)
        self.icon(concept, NODE_X, cy, 24, self.k.teal)

    def people(self) -> None:
        k = self.k
        for key, name, team, group in PEOPLE:
            y, lane = ROWS[key], k.lanes[key]
            self.circ(PPL, y, 30, stroke=lane, sw=3)
            self.icon("login", PPL, y, 26, lane)
            self.text(name, PPL, y + 58, LBL, 600, k.ink, "middle")
            self.text(team, PPL, y + 80, anchor="middle")
            self.rect(OCX - 22, y - 16, 44, 32, rx=7, stroke=k.kc, sw=2)
            self.icon("strong-id", OCX, y, 22, k.kc)
            self.rect(PASS - 17, y - 24, 34, 48, rx=5, stroke=lane, sw=2)
            self.circ(PASS, y - 6, 8, fill="none", stroke=lane, sw=2)
            self.line(f"M{PASS - 8} {y + 12} L{PASS + 8} {y + 12}", lane, 2)
            below = DOCK[key] <= y
            self.text(
                group, PASS + (0 if below else 14), y + 52 if below else y - 36, 17, 500, k.kc, "middle", bg=k.sand
            )
            bx, by = bez(0.76, *self.sea[key])
            self.circ(bx, by, 18, stroke=lane, sw=2)
            self.glyph(BOAT, bx, by - 1, 22, lane)

    def notes(self) -> None:
        """Ravi losing a group, and a caller with no valid token."""
        k = self.k
        self.line("M50 996 L50 1054", k.lanes["ravi"], 3)
        self.text("Ravi loses /risk", 64, 1010, LBL, 600, k.ink)
        self.text("Live: next question refused", 64, 1034)
        self.text("Token: at expiry, 5 min", 64, 1056)
        self.circ(PPL, UY, 27, stroke=k.gray, sw=2, dash="4 4")
        self.icon("review-queue", PPL, UY, 26, k.stranger)
        self.text("Anyone else", PPL, UY + 58, LBL, 600, k.ink, "middle")
        self.text("No or bad token", PPL, UY + 80, anchor="middle")
        self.trail(f"M{PPL + 27} {UY} L{AX - 26} {UY}", k.gray, dash="2 11")
        self.circ(AX, UY, 22, stroke=k.fence, sw=2)
        self.icon("kept-out", AX, UY, 26, k.fence)
        self.text("Turned back", AX, UY + 56, LBL, 600, k.fence, "middle", bg=k.paper)
        self.text("HTTP 401, nothing is read", AX, UY + 78, anchor="middle", bg=k.paper)

    def outcome(
        self, yc: float, color: str, title: str, lines: tuple[str, str], cited: bool, foot: str, tag: str = ""
    ) -> None:
        k = self.k
        self.circ(PIN_X, yc, 22, stroke=color, sw=2)
        if cited:
            self.glyph(PIN, PIN_X, yc - 1, 28, color)
        else:
            self.icon("unsupported", PIN_X, yc, 24, color)
        self.text(title, PIN_X + 36, yc + 7, LBL, 600, color)
        self.rect(1816, yc + 36, 250, 66, rx=6, stroke=k.card_line, sw=1)
        self.line(f"M1816 {yc + 41} L1816 {yc + 97}", color, 3)
        self.text(lines[0], 1830, yc + 63, SMALL, 500, k.ink)
        self.text(lines[1], 1830, yc + 87, SMALL, 500 if cited else 400, k.ink if cited else k.sub)
        if tag:
            self.text(tag, 2054, yc + 87, SMALL, 600, color, "end")
        self.text(foot, 1816, yc + 128)

    def compass(self) -> None:
        k = self.k
        x, y = 1990, 980
        self.circ(x, y, 34, stroke=k.compass_ring, sw=1)
        self.out(
            f'<path d="M{x} {y - 30} L{x + 7} {y} L{x} {y + 30} L{x - 7} {y}Z" fill="{k.compass_a}" '
            f'stroke="{k.gray}" stroke-width="1" stroke-linejoin="round"/>'
        )
        self.out(
            f'<path d="M{x - 30} {y} L{x} {y - 7} L{x + 30} {y} L{x} {y + 7}Z" fill="{k.compass_b}" '
            f'stroke="{k.gray}" stroke-width="1" stroke-linejoin="round"/>'
        )
        self.out(f'<path d="M{x} {y - 30} L{x + 7} {y} L{x - 7} {y}Z" fill="{k.fence}" opacity="0.85"/>')
        self.circ(x, y, 3, fill=k.gray)


def keycloak_map(t: Theme) -> Canvas:
    """The Keycloak use-case map in the given theme."""
    return _Map(t).draw()
