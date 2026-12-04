"""Builds the README's SVG panels in the nought.digital style.

Fonts (Manrope, IBM Plex Mono; SIL OFL) are subset per file and embedded,
because GitHub renders README images without loading web fonts.

    python3 -m pip install fonttools brotli
    python3 assets/build.py
"""

import base64
import io
import math
from html import escape
from pathlib import Path

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

HERE = Path(__file__).parent
FONTS = HERE / "fonts"
OUT = HERE

# nought.digital palette
BASE = "#f4f4ec"
SURFACE = "#fffef8"
TEXT = "#20231e"
SAGE = "#737d60"
MUTED = "#62665b"
LINE = "#d5d7ca"
LOW = "#eeeee4"
HIGH = "#bdc2b0"
LIME = "#e6ff62"
GOLD = "#9b701d"
PINE = "#3d5135"

# Every panel carries a transparent margin of M on each side, so panels laid
# flush in the README sit 2*M apart, whatever GitHub does with paragraphs.
# Outer widths are 1200 (full), 600 (half) and 400 (third): one scale for all.
M = 10
W = 1200 - 2 * M
PAD = 56

FONT_FILES = {"sans": FONTS / "manrope.woff2", "mono400": FONTS / "plex400.woff2", "mono500": FONTS / "plex500.woff2"}
FAMILY = {
    "sans": "'Manrope',ui-sans-serif,system-ui,-apple-system,'Segoe UI',sans-serif",
    "mono": "'Plex',ui-monospace,SFMono-Regular,Menlo,monospace",
}

_metrics = {}


def _font_metrics(kind, weight):
    key = (kind, weight)
    if key not in _metrics:
        if kind == "sans":
            f = TTFont(FONT_FILES["sans"])
            f = instantiateVariableFont(f, {"wght": weight})
        else:
            f = TTFont(FONT_FILES["mono500" if weight >= 500 else "mono400"])
        cmap = f.getBestCmap()
        hmtx = f["hmtx"].metrics
        upm = f["head"].unitsPerEm
        _metrics[key] = (cmap, hmtx, upm)
    return _metrics[key]


def measure(text, size, weight=400, kind="sans", ls=0.0):
    cmap, hmtx, upm = _font_metrics(kind, weight)
    total = 0
    for ch in text:
        g = cmap.get(ord(ch))
        total += hmtx[g][0] if g else upm * 0.55
    return total * size / upm + ls * size * len(text)


def wrap(text, width, size, weight=400, kind="sans", ls=0.0):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if cur and measure(trial, size, weight, kind, ls) > width:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def arrow(x, y, s=12, color=TEXT, width=1.8):
    """North-east arrow, top-left at (x, y)."""
    return (
        f'<path d="M{x} {y + s} L{x + s} {y} M{x + s * 0.3} {y} H{x + s} V{y + s * 0.7}" '
        f'fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>'
    )


def check(x, y, s=12, color=PINE):
    return (
        f'<path d="M{x} {y + s * 0.55} L{x + s * 0.38} {y + s * 0.9} L{x + s} {y + s * 0.1}" '
        f'fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
    )


class Doc:
    def __init__(self, w, h, title, card=True, fill=BASE, stroke=LINE, rx=28):
        self.w, self.h, self.title = w, h, title
        self.parts, self.css = [], ""
        self.chars = {"sans": set(), "mono400": set(), "mono500": set()}
        self.card = (fill, stroke, rx) if card else None

    def add(self, s):
        self.parts.append(s)

    def _record(self, text, kind, weight):
        key = "sans" if kind == "sans" else ("mono500" if weight >= 500 else "mono400")
        self.chars[key].update(text)

    def text(self, x, y, txt, size, weight=400, fill=TEXT, kind="sans", ls=0.0, anchor="start", cls=""):
        self._record(txt, kind, weight)
        c = f' class="{cls}"' if cls else ""
        a = f' text-anchor="{anchor}"' if anchor != "start" else ""
        lsa = f' letter-spacing="{ls * size:.2f}"' if ls else ""
        self.add(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FAMILY[kind]}" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}"{lsa}{a}{c}>{escape(txt)}</text>'
        )

    def rich(self, x, y, spans, size, weight=400, kind="sans", ls=0.0, anchor="start"):
        """spans: [(text, fill)] or [(text, fill, weight)] on one baseline."""
        out = []
        for sp in spans:
            t, f = sp[0], sp[1]
            wgt = sp[2] if len(sp) > 2 else weight
            self._record(t, kind, wgt)
            out.append(f'<tspan fill="{f}" font-weight="{wgt}">{escape(t)}</tspan>')
        a = f' text-anchor="{anchor}"' if anchor != "start" else ""
        lsa = f' letter-spacing="{ls * size:.2f}"' if ls else ""
        self.add(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FAMILY[kind]}" font-size="{size}" '
            f'font-weight="{weight}" xml:space="preserve"{lsa}{a}>{"".join(out)}</text>'
        )

    def para(self, x, y, txt, width, size, lh, weight=400, fill=MUTED, kind="sans", ls=0.0):
        lines = wrap(txt, width, size, weight, kind, ls)
        for i, ln in enumerate(lines):
            self.text(x, y + i * lh, ln, size, weight, fill, kind, ls)
        return y + (len(lines) - 1) * lh

    def eyebrow(self, x, y, txt, fill=TEXT):
        self.text(x, y, txt.upper(), 15, 650, fill, ls=0.1)

    def pill(self, x, y, txt, kind="mono", size=14, h=32, fill=LOW, stroke=LINE, color=TEXT, weight=400, padx=14):
        w = measure(txt, size, weight, kind) + padx * 2
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" rx="{h / 2}" fill="{fill}" stroke="{stroke}"/>')
        self.text(x + padx, y + h / 2 + size * 0.36, txt, size, weight, color, kind)
        return w

    def _fontface(self):
        css = []
        for key, chars in self.chars.items():
            if not chars:
                continue
            f = TTFont(FONT_FILES[key])
            opts = Options()
            opts.flavor = "woff2"
            opts.layout_features = ["kern", "liga", "calt"]
            opts.name_IDs = []
            opts.notdef_outline = True
            sub = Subsetter(opts)
            sub.populate(text="".join(sorted(chars)) + " ")
            sub.subset(f)
            buf = io.BytesIO()
            f.flavor = "woff2"
            f.save(buf)
            b64 = base64.b64encode(buf.getvalue()).decode()
            if key == "sans":
                css.append(f"@font-face{{font-family:'Manrope';font-weight:200 800;src:url(data:font/woff2;base64,{b64}) format('woff2')}}")
            else:
                wgt = 500 if key == "mono500" else 400
                css.append(f"@font-face{{font-family:'Plex';font-weight:{wgt};src:url(data:font/woff2;base64,{b64}) format('woff2')}}")
        return "".join(css)

    def save(self, name):
        card = ""
        if self.card:
            fill, stroke, rx = self.card
            card = f'<rect x="0.75" y="0.75" width="{self.w - 1.5}" height="{self.h - 1.5}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
        reduce = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
        ow, oh = self.w + 2 * M, self.h + 2 * M
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{ow}" height="{oh}" viewBox="{-M} {-M} {ow} {oh}" '
            f'role="img" aria-label="{escape(self.title)}"><title>{escape(self.title)}</title>'
            f"<style>{self._fontface()}text{{font-kerning:normal}}{self.css}{reduce}</style>"
            f'{card}{"".join(self.parts)}</svg>'
        )
        (OUT / name).write_text(svg)
        print(f"{name:28} {len(svg) / 1024:6.1f} KB")


def fit_size(lines, width, start, weight=400, ls=-0.07, minimum=40):
    size = start
    while size > minimum and max(measure(l, size, weight, ls=ls) for l in lines) > width:
        size -= 1
    return size


# ---------------------------------------------------------------- hero


def hero():
    H = 660
    d = Doc(W, H, "Jake Henshall · Nought Digital. Intelligent systems. Properly engineered.")
    d.css = (
        "@keyframes pulse{0%,100%{opacity:1}50%{opacity:.2}}"
        "@keyframes flow{to{stroke-dashoffset:-20}}"
        + "".join(
            f"@keyframes row{i}{{0%,{a}%{{opacity:0;transform:translateY(8px)}}{a + 4}%,90%{{opacity:1;transform:none}}96%,100%{{opacity:0}}}}"
            f".r{i}{{animation:row{i} 10s ease-out -6s infinite}}"
            for i, a in [(1, 4), (2, 14), (3, 24), (4, 34)]
        )
        + "@keyframes glow{0%,100%{fill:#f6fbd8}50%{fill:#e6ff62}}"
        ".pulse{animation:pulse 2s ease-in-out infinite}"
        ".flow{stroke-dasharray:3 7;animation:flow 1.2s linear infinite}"
        ".glow{animation:glow 2.4s ease-in-out infinite}"
    )

    # nav
    d.add(f'<circle cx="{PAD + 12}" cy="46" r="10.5" fill="none" stroke="{TEXT}" stroke-width="6"/>')
    d.rich(PAD + 36, 55, [("nought", TEXT, 700), (" digital", TEXT, 400)], 26, ls=-0.035)
    d.text(W - PAD, 53, "Jake Henshall  ·  Founder & engineer", 17, 500, MUTED, anchor="end")
    d.add(f'<line x1="0" y1="92" x2="{W}" y2="92" stroke="{LINE}" stroke-width="1.5"/>')

    # left column
    colw = 548
    d.eyebrow(PAD, 158, "AI-first software architecture + engineering")
    lines = ["Intelligent", "systems. Properly", "engineered."]
    size = fit_size(lines, colw, 80)
    lh = size * 1.0
    y0 = 158 + 26 + size * 0.92
    d.text(PAD, y0, lines[0], size, 400, TEXT, ls=-0.07)
    d.rich(PAD, y0 + lh, [("systems. ", TEXT), ("Properly", SAGE)], size, ls=-0.07)
    d.text(PAD, y0 + 2 * lh, lines[2], size, 400, SAGE, ls=-0.07)
    y = d.para(
        PAD,
        y0 + 2 * lh + 56,
        "I'm Jake. I design and build AI-powered workflows, bespoke software and the integrations that hold them together.",
        colw - 20,
        21,
        33,
    )
    by = y + 40
    bw = measure("Discuss your project", 16, 600) + 72
    d.add(f'<rect x="{PAD}" y="{by}" width="{bw:.1f}" height="54" rx="3" fill="{TEXT}"/>')
    d.text(PAD + 24, by + 33, "Discuss your project", 16, 600, SURFACE)
    d.add(arrow(PAD + bw - 34, by + 21, 11, SURFACE))
    bx2 = PAD + bw + 16
    bw2 = measure("See how I work", 16, 600) + 72
    d.add(f'<rect x="{bx2:.1f}" y="{by}" width="{bw2:.1f}" height="54" rx="3" fill="none" stroke="{TEXT}" stroke-width="1.5"/>')
    d.text(bx2 + 24, by + 33, "See how I work", 16, 600, TEXT)
    d.add(arrow(bx2 + bw2 - 34, by + 21, 11, TEXT))

    # workflow panel
    pw, ph = 496, 432
    px, py = W - PAD - pw, 136
    d.add(
        '<defs><pattern id="dots" width="16" height="16" patternUnits="userSpaceOnUse">'
        f'<circle cx="2" cy="2" r="1.1" fill="{HIGH}"/></pattern>'
        '<filter id="sh" x="-10%" y="-10%" width="120%" height="130%"><feDropShadow dx="0" dy="10" stdDeviation="14" flood-color="#20231e" flood-opacity=".07"/></filter></defs>'
    )
    d.add(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="10" fill="{SURFACE}" stroke="{LINE}" stroke-width="1.5" filter="url(#sh)"/>')
    d.add(f'<circle class="pulse" cx="{px + 24}" cy="{py + 28}" r="4.5" fill="{PINE}"/>')
    d.text(px + 40, py + 33, "LIVE WORKFLOW", 14, 500, TEXT, kind="mono", ls=0.06)
    d.text(px + pw - 22, py + 33, "Run #2,041", 14, 500, MUTED, kind="mono", anchor="end")
    d.add(f'<line x1="{px}" y1="{py + 54}" x2="{px + pw}" y2="{py + 54}" stroke="{LINE}" stroke-width="1.2"/>')
    gy0, gy1 = py + 55, py + 238
    d.add(f'<rect x="{px + 1}" y="{gy0}" width="{pw - 2}" height="{gy1 - gy0}" fill="url(#dots)" opacity=".7"/>')

    cy = (gy0 + gy1) / 2
    ys = [cy - 54, cy, cy + 54]
    nw, nh = 124, 34
    ix = px + 22
    ox = px + pw - 22 - nw
    obw, obh = 150, 82
    obx = px + pw / 2 - obw / 2
    for i, (lbl, yy) in enumerate(zip(["Email", "Invoice PDF", "API event"], ys)):
        d.add(f'<path class="flow" d="M{ix + nw} {yy} C{ix + nw + 34} {yy} {obx - 34} {cy} {obx} {cy}" fill="none" stroke="{SAGE}" stroke-width="1.4"/>')
    for i, yy in enumerate(ys):
        d.add(f'<path class="flow" d="M{obx + obw} {cy} C{obx + obw + 34} {cy} {ox - 34} {yy} {ox} {yy}" fill="none" stroke="{SAGE}" stroke-width="1.4"/>')
    for lbl, yy in zip(["Email", "Invoice PDF", "API event"], ys):
        d.add(f'<rect x="{ix}" y="{yy - nh / 2}" width="{nw}" height="{nh}" rx="4" fill="{SURFACE}" stroke="{LINE}" stroke-width="1.2"/>')
        d.add(f'<circle cx="{ix + 14}" cy="{yy}" r="3" fill="{HIGH}"/>')
        d.text(ix + 26, yy + 5, lbl, 14, 500, TEXT)
    d.add(f'<rect x="{obx}" y="{cy - obh / 2}" width="{obw}" height="{obh}" rx="5" fill="{TEXT}"/>')
    d.text(obx + obw / 2, cy - 2, "Orchestrate", 17, 600, LIME, anchor="middle")
    d.text(obx + obw / 2, cy + 20, "route · trace · retry", 10.5, 400, HIGH, kind="mono", anchor="middle")
    for j, (lbl, yy) in enumerate(zip(["Rule check", "AI extract", "Person"], ys)):
        if j == 2:
            d.add(f'<rect class="glow" x="{ox}" y="{yy - nh / 2}" width="{nw}" height="{nh}" rx="4" fill="#f6fbd8" stroke="{SAGE}" stroke-width="1.2"/>')
            d.add(f'<circle cx="{ox + nw - 18}" cy="{yy}" r="5" fill="none" stroke="{PINE}" stroke-width="1.6"/>')
        else:
            d.add(f'<rect x="{ox}" y="{yy - nh / 2}" width="{nw}" height="{nh}" rx="4" fill="{SURFACE}" stroke="{LINE}" stroke-width="1.2"/>')
            d.add(check(ox + nw - 26, yy - 6, 12))
        d.text(ox + 14, yy + 5, lbl, 14, 500, TEXT)
    d.add(f'<line x1="{px}" y1="{gy1}" x2="{px + pw}" y2="{gy1}" stroke="{LINE}" stroke-width="1.2"/>')

    rows = [
        ("09:41:02", "Invoice received from supplier API", "OK"),
        ("09:41:03", "Fields extracted and validated", "OK"),
        ("09:41:03", "Policy rule: amount above £5,000", "FLAG"),
        ("09:41:04", "Paused for finance approval", "WAITING"),
    ]
    for i, (t, msg, st) in enumerate(rows):
        ry = gy1 + 44 + i * 40
        d.add(f'<g class="r r{i + 1}">')
        d.text(px + 22, ry, t, 14, 400, MUTED, kind="mono")
        d.text(px + 112, ry, msg, 14, 400, TEXT, kind="mono")
        if st == "WAITING":
            w = measure(st, 13, 500, "mono") + 16
            d.add(f'<rect x="{px + pw - 22 - w:.1f}" y="{ry - 17}" width="{w:.1f}" height="24" rx="2" fill="{LIME}"/>')
            d.text(px + pw - 30, ry, st, 13, 500, TEXT, kind="mono", anchor="end")
        else:
            d.text(px + pw - 22, ry, st, 13, 500, GOLD if st == "FLAG" else PINE, kind="mono", anchor="end")
        d.add("</g>")

    d.para(
        px,
        py + ph + 34,
        "An illustrative workflow: rules where rules are enough, AI where it adds value, a person where judgement matters.",
        pw,
        15,
        23,
        fill=MUTED,
    )
    d.save("hero.svg")


# ---------------------------------------------------------------- why


def why():
    d = Doc(W, 10, "Not another AI demo.")
    d.eyebrow(PAD, 104, "Why Nought")
    d.text(PAD, 186, "Not another", 68, 400, TEXT, ls=-0.07)
    d.text(PAD, 254, "AI demo.", 68, 400, TEXT, ls=-0.07)
    rx, rw = 620, W - 620 - PAD
    y = d.para(
        rx,
        100,
        "A demo is easy. A system that survives real data, broken integrations, unexpected inputs and changing business rules is a different job.",
        rw,
        21,
        33,
    )
    y = d.para(
        rx,
        y + 52,
        "I start by understanding the process. Then I decide what should be automated, where AI earns its place, and where a person stays in control.",
        rw,
        21,
        33,
    )
    y = max(y, 254) + 64
    d.add(f'<line x1="{PAD}" y1="{y}" x2="{W - PAD}" y2="{y}" stroke="{LINE}" stroke-width="1.2"/>')
    y += 58
    d.rich(PAD, y, [("We don't start with AI. ", TEXT, 600), ("We start with the problem.", SAGE, 400)], 24, ls=-0.02)
    d.text(W - PAD, y, "No theatre. No black box.", 15, 500, MUTED, kind="mono", anchor="end")
    d.h = y + 52
    d.save("why.svg")


# ---------------------------------------------------------------- services


def services():
    d = Doc(W, 10, "What I build: AI & intelligent systems, software & applications, modernisation & specialist engineering.")
    d.eyebrow(PAD, 104, "What I build")
    d.rich(PAD, 176, [("Architecture first. ", TEXT), ("Delivery included.", SAGE)], 56, ls=-0.065)
    groups = [
        ("01", "AI & intelligent systems", ["AI solutions architecture", "Agentic AI & automation", "AI engineering pipelines", "Human review built in"]),
        ("02", "Software & applications", ["Bespoke software & SaaS", "Websites & web apps", "iOS, macOS & desktop apps", "MVP & product development"]),
        ("03", "Modernisation & specialist", ["Legacy system modernisation", "WordPress & SuperControl", "Engineering for agencies", "Contract & overflow"]),
    ]
    gap = 20
    cw = (W - 2 * PAD - 2 * gap) / 3
    top = 228
    ch = 60 + 62 + 4 * 50 + 16
    for i, (num, title, items) in enumerate(groups):
        x = PAD + i * (cw + gap)
        d.add(f'<rect x="{x:.1f}" y="{top}" width="{cw:.1f}" height="{ch}" rx="14" fill="{SURFACE}" stroke="{LINE}" stroke-width="1.2"/>')
        d.text(x + 28, top + 46, num, 14, 500, SAGE, kind="mono")
        tsize = fit_size([title], cw - 56, 27, ls=-0.03, minimum=20)
        d.text(x + 28, top + 92, title, tsize, 500, TEXT, ls=-0.03)
        for j, it in enumerate(items):
            iy = top + 122 + j * 50
            d.add(f'<line x1="{x + 28:.1f}" y1="{iy}" x2="{x + cw - 28:.1f}" y2="{iy}" stroke="{LINE}" stroke-width="1"/>')
            d.text(x + 28, iy + 32, it, 19, 400, MUTED)
    d.h = top + ch + PAD
    d.save("services.svg")


# ---------------------------------------------------------------- process


def process():
    d = Doc(W, 10, "How I work: Think. Break. Build. Discover, Design, Build, Validate, Improve.")
    d.eyebrow(PAD, 104, "How I work")
    d.rich(PAD, 186, [("Think. ", TEXT), ("Break. ", SAGE), ("Build.", HIGH)], 72, ls=-0.07)
    steps = [
        ("Think", "Understand the problem. Challenge the brief."),
        ("Break", "Split it into decisions, risks and small increments."),
        ("Build", "Ship the smallest reliable version. Improve from evidence."),
    ]
    cw = (W - 2 * PAD) / 3
    for i, (k, v) in enumerate(steps):
        x = PAD + i * cw
        d.text(x, 252, k.upper(), 14, 500, SAGE, kind="mono", ls=0.08)
        d.para(x, 286, v, cw - 48, 20, 30, fill=TEXT)

    ty = 404
    stages = [
        ("01", "Discover", "Map the process, data and constraints."),
        ("02", "Design", "Architecture and decisions, written down."),
        ("03", "Build", "Working software early, in small increments."),
        ("04", "Validate", "Real data, edge cases, security and QA."),
        ("05", "Improve", "Measure, refine and extend from evidence."),
    ]
    sw = (W - 2 * PAD) / 5
    x0, x1 = PAD + 8, PAD + 4 * sw + 8

    # One 9s loop: the dot eases from stage to stage, pausing on each. As it
    # lands, the stage lights lime with a ripple and the track fills behind it.
    # Without animation (reduced motion) everything shows its finished state.
    arrive = [4 + 18 * i for i in range(5)]
    hold = 4
    css = []
    dot = ["0%{transform:translateX(0);opacity:0}", "3%{opacity:1}"]
    prog = ["0%{transform:scaleX(0);opacity:1}"]
    for i, t in enumerate(arrive):
        dot.append(f"{t}%,{t + hold}%{{transform:translateX({i * sw:.1f}px)}}")
        prog.append(f"{t}%,{t + hold}%{{transform:scaleX({i / 4})}}")
        css.append(
            f"@keyframes n{i}{{0%,{t - 0.5}%{{fill:{BASE}}}{t}%,92%{{fill:{LIME}}}97%,100%{{fill:{BASE}}}}}"
            f"@keyframes l{i}{{0%,{t - 0.5}%{{fill:{SAGE}}}{t}%,92%{{fill:{TEXT}}}97%,100%{{fill:{SAGE}}}}}"
            f"@keyframes p{i}{{0%,{t}%{{transform:scale(1);opacity:0}}{t + 0.5}%{{opacity:.9}}{t + 9}%,100%{{transform:scale(2.8);opacity:0}}}}"
            f".n{i}{{animation:n{i} 9s infinite}}.l{i}{{animation:l{i} 9s infinite}}"
            f".p{i}{{animation:p{i} 9s ease-out infinite}}"
        )
    dot.append(f"90%{{opacity:1}}96%,100%{{transform:translateX({4 * sw:.1f}px);opacity:0}}")
    prog.append("92%{opacity:1}97%,100%{transform:scaleX(1);opacity:0}")
    css.append("@keyframes dot{" + "".join(dot) + "}@keyframes prog{" + "".join(prog) + "}")
    css.append(
        ".dot{animation:dot 9s cubic-bezier(.65,0,.35,1) infinite}"
        ".prog{transform-box:fill-box;transform-origin:left center;animation:prog 9s cubic-bezier(.65,0,.35,1) infinite}"
        ".pop{transform-box:fill-box;transform-origin:center}"
        "@media (prefers-reduced-motion:reduce){.dot{display:none}}"
    )
    d.css = "".join(css)

    d.add(f'<line x1="{x0}" y1="{ty}" x2="{W - PAD}" y2="{ty}" stroke="{LINE}" stroke-width="1.5"/>')
    d.add(f'<line x1="{x0}" y1="{ty}" x2="{x1}" y2="{ty}" stroke="{HIGH}" stroke-width="1.5" stroke-dasharray="2 6"/>')
    d.add(f'<rect class="prog" x="{x0}" y="{ty - 1.25}" width="{x1 - x0:.1f}" height="2.5" rx="1.25" fill="{SAGE}"/>')
    for i, (n, name, desc) in enumerate(stages):
        x = PAD + i * sw
        d.add(f'<circle class="pop p{i}" cx="{x + 8:.1f}" cy="{ty}" r="8" fill="none" stroke="{SAGE}" stroke-width="1.5" opacity="0"/>')
        d.add(f'<circle class="n{i}" cx="{x + 8:.1f}" cy="{ty}" r="8" fill="{LIME}" stroke="{TEXT}" stroke-width="1.5"/>')
        d.text(x, ty + 48, n, 14, 500, TEXT, kind="mono", cls=f"l{i}")
        d.text(x, ty + 82, name, 25, 500, TEXT, ls=-0.03)
        d.para(x, ty + 114, desc, sw - 30, 16, 24)
    d.add(f'<g class="dot"><circle cx="{x0}" cy="{ty}" r="5" fill="{TEXT}" stroke="{SURFACE}" stroke-width="2"/></g>')
    d.h = ty + 114 + 2 * 24 + PAD + 8
    d.save("process.svg")


# ---------------------------------------------------------------- cards


def card(name, eyebrow, title, desc, tags, status=None, w=600 - 2 * M, h=372, title_size=46, desc_size=19):
    d = Doc(w, h, f"{title}: {desc}", fill=SURFACE, rx=22)
    p = 36
    d.text(p, p + 20, eyebrow.upper(), 13, 500, SAGE, kind="mono", ls=0.08)
    d.add(f'<circle cx="{w - p - 22}" cy="{p + 14}" r="22" fill="none" stroke="{LINE}" stroke-width="1.5"/>')
    d.add(arrow(w - p - 28, p + 8, 12, TEXT))
    ty = p + 20 + 40 + title_size * 0.8
    tw = measure(title, title_size, 400, ls=-0.06)
    d.text(p, ty, title, title_size, 400, TEXT, ls=-0.06)
    if status:
        sw = measure(status, 12, 500, "mono") + 20
        d.add(f'<rect x="{p + tw + 16:.1f}" y="{ty - title_size * 0.62:.1f}" width="{sw:.1f}" height="26" rx="2" fill="{LIME}"/>')
        d.text(p + tw + 26, ty - title_size * 0.62 + 17.5, status, 12, 500, TEXT, kind="mono")
    d.para(p, ty + 44, desc, w - 2 * p, desc_size, desc_size * 1.55)
    x = p
    for t in tags:
        x += d.pill(x, h - p - 32, t, size=13, h=32) + 8
    d.save(name)


def work():
    card("work-xlistr.svg", "Independent product", "XLISTR",
         "AI-assisted multichannel resale. iOS capture, central inventory and listing review in one workflow.",
         ["Swift", "Laravel", "Filament", "Marketplace APIs"])
    card("work-quiteful.svg", "Product · Hospitality", "Quiteful",
         "Multi-tenant hospitality data with validation, APIs and a single source of truth across connected experiences.",
         ["SaaS", "Multi-tenant", "APIs"])
    card("work-partsresolve.svg", "Product · Automotive", "Parts Resolve",
         "Evidence-backed vehicle-parts matching, supplier flows and traceable API results.",
         ["Data", "Matching", "APIs"])
    card("work-orchestrator.svg", "Nought Orchestrator", "Orchestrator",
         "Separate pipelines, one intelligent workflow. Routes work across QA, security and performance, with a human in control.",
         ["Claude Code", "Codex", "MCP", "CI"], status="IN DEVELOPMENT")
    kw = dict(w=400 - 2 * M, h=324, title_size=32, desc_size=16)
    card("side-crafttun.svg", "Side project", "CraftTun",
         "Desktop app for Craft CMS local development, with blueprints and container backends.", ["Tauri", "Docker"], **kw)
    card("side-foragemap.svg", "Side project", "Forage Map",
         "A community map for sharing and discovering wild food locations.", ["Next.js", "MapLibre"], **kw)
    card("side-alittlebitnuts.svg", "Side project", "A Little Bit Nuts",
         "Guides, restaurant checklists and FSA recall alerts for people with severe allergies.", ["Astro", "Content"], **kw)


# ---------------------------------------------------------------- clients


def clients():
    names = ["Arighi Bianchi", "Latham's Steel Doors", "AstraZeneca", "Fletchers", "Fluent Money", "Pure Padel",
             "The Snow Centre Manchester", "Cycle SOS", "Firstcom", "ESA RISK", "Syzygy Consulting", "Patient Claim Line"]
    d = Doc(W, 10, "Organisations I've worked with: " + ", ".join(names))
    d.eyebrow(PAD, 92, "Organisations I've worked with")
    size, gap, lh = 26, 44, 52
    rows, cur, x = [], [], PAD
    for n in names:
        w = measure(n, size, 400, ls=-0.03)
        if cur and x + w > W - PAD:
            rows.append(cur)
            cur, x = [], PAD
        cur.append((n, x, w))
        x += w + gap
    rows.append(cur)
    y = 156
    for r, row in enumerate(rows):
        y = 156 + r * lh
        for k, (n, x, w) in enumerate(row):
            d.text(x, y, n, size, 400, TEXT, ls=-0.03)
            if k < len(row) - 1:
                d.add(f'<circle cx="{x + w + gap / 2:.1f}" cy="{y - 9}" r="2.5" fill="{HIGH}"/>')
    d.h = y + 64
    d.save("clients.svg")


# ---------------------------------------------------------------- stack


def stack():
    rows = [
        ("Build", ["Laravel", "PHP", "Filament", "Python", "Go", "TypeScript", "React", "Next.js", "Astro", "Tailwind", "WordPress", "Craft CMS"]),
        ("Native", ["Swift", "SwiftUI", "Tauri", "macOS", "iOS"]),
        ("AI", ["Claude Code", "Codex", "MCP", "OpenRouter", "Ollama", "LangChain", "Supabase", "Qdrant"]),
        ("Ship", ["Docker", "GitHub Actions", "PostgreSQL", "MySQL", "Redis", "AWS", "Vercel"]),
    ]
    d = Doc(W, 10, "Toolkit: " + "; ".join(f"{k}: {', '.join(v)}" for k, v in rows))
    d.eyebrow(PAD, 104, "Toolkit")
    d.rich(PAD, 172, [("The right tool, ", TEXT), ("not the newest one.", SAGE)], 52, ls=-0.065)
    y = 232
    lx = PAD + 140
    for label, items in rows:
        d.add(f'<line x1="{PAD}" y1="{y}" x2="{W - PAD}" y2="{y}" stroke="{LINE}" stroke-width="1"/>')
        d.text(PAD, y + 44, label.upper(), 14, 500, SAGE, kind="mono", ls=0.08)
        x, yy = lx, y + 20
        for it in items:
            w = measure(it, 15, 400, "mono") + 32
            if x + w > W - PAD:
                x, yy = lx, yy + 44
            d.pill(x, yy, it, size=15, h=36, fill=SURFACE, padx=16)
            x += w + 10
        y = yy + 36 + 20
    d.h = y + PAD - 16
    d.save("stack.svg")


# ---------------------------------------------------------------- cta + buttons


def cta():
    d = Doc(W, 360, "Have a messy process? Let's map it properly. Discuss your project.", fill=TEXT, stroke=TEXT)
    d.css = "@keyframes pulse{0%,100%{opacity:1}50%{opacity:.25}}.pulse{animation:pulse 2s ease-in-out infinite}"
    d.add(f'<circle class="pulse" cx="{PAD + 5}" cy="99" r="5" fill="{LIME}"/>')
    d.text(PAD + 22, 104, "TAKING ON PROJECTS", 15, 650, LIME, ls=0.1)
    d.text(PAD, 186, "Have a messy process?", 64, 400, SURFACE, ls=-0.07)
    d.text(PAD, 256, "Let's map it properly.", 64, 400, "#a9b292", ls=-0.07)
    bw = measure("Discuss your project", 17, 600) + 76
    bx, by = W - PAD - bw, 210
    d.add(f'<rect x="{bx:.1f}" y="{by}" width="{bw:.1f}" height="58" rx="3" fill="{LIME}"/>')
    d.text(bx + 26, by + 36, "Discuss your project", 17, 600, TEXT)
    d.add(arrow(bx + bw - 36, by + 23, 12, TEXT, 2))
    d.text(W - PAD, by + 100, "Direct to the person doing the work.", 14, 400, HIGH, kind="mono", anchor="end")
    d.save("cta.svg")


def button(name, label, w=400 - 2 * M, h=72):
    d = Doc(w, h, label, fill=SURFACE, rx=h / 2)
    d.text(30, h / 2 + 6, label, 18, 500, TEXT, ls=-0.01)
    d.add(f'<circle cx="{w - h / 2}" cy="{h / 2}" r="{h / 2 - 12}" fill="{TEXT}"/>')
    d.add(arrow(w - h / 2 - 6, h / 2 - 6, 12, SURFACE, 1.8))
    d.save(name)


if __name__ == "__main__":
    hero()
    why()
    services()
    process()
    work()
    clients()
    stack()
    cta()
    button("btn-site.svg", "nought.digital")
    button("btn-email.svg", "jake@nought.digital")
    button("btn-linkedin.svg", "LinkedIn")
