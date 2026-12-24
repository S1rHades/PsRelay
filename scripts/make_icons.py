"""Draws PSRelay's icon (v2.36) as SVG files.

The mark is an S that runs from one point to another: from your PS5 to the
screen you play on. The line between them is lit, like the menus. The
first three finishes, by their saved names: blueprint (shown as "Night", the default),
midnight ("Black") and paper ("Paper"). The names are older than the drawing;
they stay so a saved choice keeps working.

    python scripts/make_icons.py          # writes the SVGs
    node scripts/render_icons.js          # renders them to PNG (Playwright)
    python scripts/make_icons.py --pack   # packs the PNGs into .ico files

Sizes up to 48 px use the "mini" drawing: the same mark with a heavier line
and solid ends, so it stays readable.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "icon"
WEB = ROOT / "psrelay" / "ui" / "web"

# bg: top and bottom; line: the S; glow: the light round it; end: the two ends.
FINISHES = {
    "blueprint": dict(bg=("#1a2236", "#07090f"), line="#8cc2ff", glow="#2f7bff", end="#f3f6fc", halo=0.22, edge="#9cc4ff", edgeo=0.35),
    "midnight": dict(bg=("#11131a", "#000000"), line="#f3f6fc", glow="#8a93a8", end="#f3f6fc", halo=0.0, edge="#ffffff", edgeo=0.25),
    # v2.40: one for each Colour (psrelay/ui/web/themes.js ACCENTS)
    **{k: dict(bg=(top, bottom), line=line, glow=glow, end="#f3f6fc", halo=0.22, edge=line, edgeo=0.35) for k, top, bottom, line, glow in (
        ("teal", "#12302f", "#050d0e", "#6fd0d2", "#0b9aa2"), ("violet", "#231d42", "#0a0814", "#b0a4f6", "#7a5cff"),
        ("rose", "#381a2c", "#12070d", "#f09bcb", "#d63c95"), ("bronze", "#33261a", "#0f0a06", "#e3c08a", "#c4883e"),
        ("silver", "#2a303a", "#0c0e12", "#d6dce6", "#8c98ac"))},
    "paper": dict(bg=("#ffffff", "#e9eef6"), line="#1670d6", glow="#8cc2ff", end="#0b2e63", halo=0.0, edge="#0b4aa2", edgeo=0.22),
}
MINI_STROKE = {16: 50, 24: 44, 32: 40, 48: 36}
S_PATH = "M184 132H300C376 132 400 170 400 196S376 256 300 256H212C136 256 112 290 112 316S136 380 212 380H328"
ENDS = ((140, 132), (372, 380))

# Draw-on: the first end appears, the light runs along the S, the far end lands.
DRAW_CSS = """
.tm{transform-box:fill-box;transform-origin:center;animation:p .3s cubic-bezier(.3,1.7,.5,1) both}.t2{animation-delay:1s}
.s{stroke-dasharray:1 2;animation:d .85s .2s cubic-bezier(.4,0,.3,1) both}.gl{animation:g .5s .9s both}
@keyframes d{from{stroke-dashoffset:1.1}to{stroke-dashoffset:0}}@keyframes g{from{opacity:0}to{opacity:1}}
@keyframes p{from{transform:scale(0)}to{transform:scale(1)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def icon(finish: str = "blueprint", *, mini: int = 0, draw: bool = False, shape: str = "square", bg: bool = True) -> str:
    """One icon as an SVG string. mini: the pixel size it's drawn for (0 = full
    detail). shape: "square" (rounded square) or "round" (Android round icon)."""
    f = FINISHES[finish]
    top, bottom = f["bg"]
    s = MINI_STROKE[mini] if mini else 21
    if shape == "round":
        frame, edge = '<circle cx="256" cy="256" r="248"/>', '<circle cx="256" cy="256" r="246"/>'
    else:
        frame, edge = '<rect x="16" y="16" width="480" height="480" rx="112"/>', '<rect x="18" y="18" width="476" height="476" rx="110"/>'
    defs = ('<filter id="gw" x="0" y="0" width="512" height="512" filterUnits="userSpaceOnUse"><feGaussianBlur stdDeviation="16"/></filter>')
    parts = []
    if bg:
        defs += f'<linearGradient id="bg" x2="0" y2="1"><stop stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient>'
        parts.append(frame.replace("/>", ' fill="url(#bg)"/>'))
        if f["halo"]:
            defs += (f'<radialGradient id="ha" r=".6"><stop stop-color="{f["glow"]}" stop-opacity="{f["halo"]}"/>'
                     f'<stop offset="1" stop-color="{f["glow"]}" stop-opacity="0"/></radialGradient>')
            parts.append(frame.replace("/>", ' fill="url(#ha)"/>'))
        parts.append(edge.replace("/>", f' fill="none" stroke="{f["edge"]}" stroke-opacity="{f["edgeo"]}" stroke-width="4"/>'))
    pl = ' pathLength="1"' if draw else ""
    r, w = (s * .78, 0) if mini else (22, 15)
    ends = "".join(
        f'<circle class="tm t{n}" cx="{x}" cy="{y}" r="{r:g}" ' + (f'fill="{f["end"]}"/>' if mini else f'fill="{bottom}" stroke="{f["end"]}" stroke-width="{w}"/>')
        for n, (x, y) in enumerate(ENDS, 1))
    body = (f'<g fill="none" stroke-linecap="round" stroke-linejoin="round">'
            f'<path class="gl" d="{S_PATH}" stroke="{f["glow"]}" stroke-width="{56 if mini else 46}" filter="url(#gw)"/>'
            f'<path class="s"{pl} d="{S_PATH}" stroke="{f["line"]}" stroke-width="{s}"/></g>{ends}')
    if shape == "round":
        body = f'<g transform="translate(256 256) scale(.84) translate(-256 -256)">{body}</g>'
    style = f"<style>{DRAW_CSS}</style>" if draw else ""
    label = ' role="img" aria-label="PSRelay"' if bg else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512"{label}>'
            f'{style}<defs>{defs}</defs>{"".join(parts)}{body}</svg>\n')


def write_svgs():
    OUT.mkdir(parents=True, exist_ok=True)
    for fin in FINISHES:
        (OUT / f"{fin}.svg").write_text(icon(fin), encoding="utf-8")
        (OUT / f"{fin}-round.svg").write_text(icon(fin, shape="round"), encoding="utf-8")
        for z in MINI_STROKE:
            (OUT / f"{fin}-{z}.svg").write_text(icon(fin, mini=z), encoding="utf-8")
        # The in-app marks are drawn about 34 to 44 px: the 48 px drawing.
        (WEB / f"logo-{fin}.svg").write_text(icon(fin, mini=48), encoding="utf-8")
    (OUT / "symbol-blueprint.svg").write_text(icon("blueprint", bg=False), encoding="utf-8")
    (WEB / "logo-draw.svg").write_text(icon("blueprint", draw=True, bg=False), encoding="utf-8")  # the opening screen
    (OUT / "blueprint-draw.svg").write_text(icon("blueprint", draw=True), encoding="utf-8")
    (ROOT / "assets" / "logo.svg").write_text(icon("blueprint"), encoding="utf-8")
    (WEB / "logo.svg").write_text(icon("blueprint", mini=48), encoding="utf-8")


def pack_icos():
    from PIL import Image

    png = OUT / "png"
    for fin in FINISHES:
        imgs = [Image.open(png / f"{fin}-{z}.png").convert("RGBA") for z in (16, 24, 32, 48)]
        imgs += [Image.open(png / f"{fin}.png").convert("RGBA").resize((z, z), Image.LANCZOS) for z in (64, 128, 256)]
        big = imgs[-1]
        dest = [WEB / f"psrelay-{fin}.ico"]
        if fin == "blueprint":
            dest += [WEB / "psrelay.ico", ROOT / "assets" / "psrelay.ico"]
        for d in dest:
            big.save(d, format="ICO", sizes=[im.size for im in imgs], append_images=imgs[:-1])


if __name__ == "__main__":
    pack_icos() if "--pack" in sys.argv else write_svgs()
