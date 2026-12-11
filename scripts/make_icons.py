"""Draws PSRelay's relay-switch icon (v2.5) as SVG files.

The mark is the circuit symbol for a relay: a coil (the PS side) that throws
a switch (the R side), whose contact lights amber when it closes. Three
finishes: blueprint (the default), midnight and paper.

    python scripts/make_icons.py          # writes the SVGs
    node scripts/render_icons.js          # renders them to PNG (Playwright)
    python scripts/make_icons.py --pack   # packs the PNGs into .ico files

Sizes up to 48 px use the "mini" drawing: the same symbol, every part kept,
with heavier lines, solid terminals and no grid, so it stays readable.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "icon"
WEB = ROOT / "psrelay" / "ui" / "web"

FINISHES = {
    "blueprint": dict(bg=("#1670d6", "#062f66"), line="#f2f7ff", acc="#ffc247", gloss=0.10, edge="#ffffff", edgeo=0.18),
    "midnight": dict(bg=("#1b2333", "#0a0d14"), line="#8fe3ff", acc="#ffc247", gloss=0.06, edge="#ffffff", edgeo=0.18),
    "paper": dict(bg=("#ffffff", "#e9eef6"), line="#0b4aa2", acc="#e88a00", gloss=0.0, edge="#0b4aa2", edgeo=0.22),
}
MINI_STROKE = {16: 46, 24: 40, 32: 34, 48: 28}

DRAW_CSS = """
.arm,.gl{transform-box:view-box}.arm{transform-origin:316px 372px}.gl{transform-origin:412px 268px}
.tm{transform-box:fill-box;transform-origin:center}
.wp{stroke-dasharray:1;animation:d .7s ease-out both}
.wp:nth-child(2){animation-delay:.12s}.wp:nth-child(3){animation-delay:.22s}.wp:nth-child(4){animation-delay:.32s}.wp:nth-child(5){animation-delay:.42s}
.lk{animation:f .3s .6s both}.tm{animation:p .3s .5s cubic-bezier(.3,1.7,.5,1) both}.armw{animation:f .2s .75s both}
.arm{animation:s .5s .9s cubic-bezier(.3,1.7,.5,1) both}.ct{animation:l .2s 1.2s both}.gl{animation:g .5s 1.2s both}
@keyframes d{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}@keyframes f{from{opacity:0}to{opacity:1}}
@keyframes p{from{transform:scale(0)}to{transform:scale(1)}}@keyframes s{from{transform:rotate(24deg)}to{transform:rotate(0)}}
@keyframes l{from{fill:BG}to{fill:ACC}}@keyframes g{from{opacity:0;transform:scale(.4)}to{opacity:1;transform:scale(1)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def relay(finish: str = "blueprint", *, mini: int = 0, draw: bool = False, shape: str = "square", bg: bool = True) -> str:
    """One icon as an SVG string. mini: the pixel size it's drawn for (0 = full
    detail). shape: "square" (rounded square) or "round" (Android round icon)."""
    f = FINISHES[finish]
    L, A, (B0, B1) = f["line"], f["acc"], f["bg"]
    s = MINI_STROKE.get(mini, 28) if mini else 18
    grid = not mini
    pl = ' pathLength="1"' if draw else ""

    def term(x, y):
        if mini:
            return f'<circle class="tm" cx="{x}" cy="{y}" r="{s * .85:g}" fill="{L}"/>'
        return f'<circle class="tm" cx="{x}" cy="{y}" r="15" fill="{B1}" stroke="{L}" stroke-width="{s * .75:g}"/>'

    if shape == "round":
        frame = '<circle cx="256" cy="256" r="248"/>'
    else:
        frame = '<rect x="16" y="16" width="480" height="480" rx="112"/>'
    fill_frame = frame.replace("/>", ' fill="url(#bg)"/>')
    defs = (f'<radialGradient id="bg" cx=".5" cy=".42" r=".75"><stop offset="0" stop-color="{B0}"/><stop offset="1" stop-color="{B1}"/></radialGradient>'
            f'<linearGradient id="gl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="{f["gloss"]}"/><stop offset=".5" stop-color="#fff" stop-opacity="0"/></linearGradient>'
            f'<radialGradient id="rg"><stop offset="0" stop-color="{A}" stop-opacity=".75"/><stop offset=".45" stop-color="{A}" stop-opacity=".25"/><stop offset="1" stop-color="{A}" stop-opacity="0"/></radialGradient>'
            f'<clipPath id="c">{frame}</clipPath>')
    if grid:
        defs += (f'<pattern id="p1" width="16" height="16" patternUnits="userSpaceOnUse"><path d="M16 0H0V16" fill="none" stroke="{L}" stroke-opacity=".06" stroke-width="1"/></pattern>'
                 f'<pattern id="p2" width="64" height="64" patternUnits="userSpaceOnUse"><path d="M64 0H0V64" fill="none" stroke="{L}" stroke-opacity=".14" stroke-width="1.5"/></pattern>')
    parts = []
    if bg:
        parts.append(fill_frame)
        if grid:
            parts.append('<g clip-path="url(#c)"><rect width="512" height="512" fill="url(#p1)"/><rect width="512" height="512" fill="url(#p2)"/></g>')
        if f["gloss"]:
            parts.append(frame.replace("/>", ' fill="url(#gl)"/>'))
        if shape == "square":
            parts.append(f'<rect x="17.5" y="17.5" width="477" height="477" rx="110.5" fill="none" stroke="{f["edge"]}" stroke-opacity="{f["edgeo"]}" stroke-width="3"/>')
        else:
            parts.append(f'<circle cx="256" cy="256" r="246.5" fill="none" stroke="{f["edge"]}" stroke-opacity="{f["edgeo"]}" stroke-width="3"/>')
    sym = [
        f'<g fill="none" stroke="{L}" stroke-width="{s}" stroke-linecap="round" stroke-linejoin="round">'
        f'<rect class="wp"{pl} x="112" y="188" width="104" height="136" rx="4"/><path class="wp"{pl} d="M112 324 L216 188"/>'
        f'<path class="wp"{pl} d="M164 188 V127 M164 324 V385"/><path class="wp"{pl} d="M412 261 V127"/><path class="wp"{pl} d="M316 372 V385"/></g>',
        f'<path class="lk" d="M232 300 H368" fill="none" stroke="{L}" stroke-width="{s * .7:g}" stroke-linecap="round" stroke-dasharray="{"40 30" if mini else "14 16"}"/>',
        f'<circle class="gl" cx="412" cy="268" r="46" fill="url(#rg)"/>',
        term(164, 112), term(164, 400), term(412, 112), term(316, 400),
        f'<g class="armw"><g class="arm"><path d="M316 372 L404 276" stroke="{L}" stroke-width="{s}" stroke-linecap="round"/>'
        f'<circle cx="316" cy="372" r="{s * .8 if mini else 13:g}" fill="{L}"/></g></g>',
        f'<circle class="ct" cx="412" cy="268" r="{s * .9 if mini else 14:g}" fill="{A}" stroke="{A}" stroke-width="6"/>',
    ]
    body = "".join(sym)
    if shape == "round":
        body = f'<g transform="translate(256 262) scale(.84) translate(-256 -256)">{body}</g>'
    style = f"<style>{DRAW_CSS.replace('BG', B1).replace('ACC', A)}</style>" if draw else ""
    label = "PSRelay" if bg else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512"'
            f'{f" role=" + chr(34) + "img" + chr(34) + " aria-label=" + chr(34) + label + chr(34) if label else ""}>'
            f'{style}<defs>{defs}</defs>{"".join(parts)}{body}</svg>\n')


def write_svgs():
    OUT.mkdir(parents=True, exist_ok=True)
    for fin in FINISHES:
        (OUT / f"{fin}.svg").write_text(relay(fin), encoding="utf-8")
        (OUT / f"{fin}-round.svg").write_text(relay(fin, shape="round"), encoding="utf-8")
        for z in MINI_STROKE:
            (OUT / f"{fin}-{z}.svg").write_text(relay(fin, mini=z), encoding="utf-8")
        # The in-app marks are drawn about 34 to 44 px: the 48 px drawing.
        (WEB / f"logo-{fin}.svg").write_text(relay(fin, mini=48), encoding="utf-8")
        (WEB / f"logo-{fin}-draw.svg").write_text(relay(fin, mini=48, draw=True), encoding="utf-8")
    (OUT / "symbol-blueprint.svg").write_text(relay("blueprint", bg=False), encoding="utf-8")
    (OUT / "blueprint-draw.svg").write_text(relay("blueprint", draw=True), encoding="utf-8")
    (ROOT / "assets" / "logo.svg").write_text(relay("blueprint"), encoding="utf-8")
    (WEB / "logo.svg").write_text(relay("blueprint", mini=48), encoding="utf-8")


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
