"""Renders engine/cc_layout.h's display list with PIL: a preview of the in-stream
Control Center (symbols included).
Usage: python tests/cc_preview.py <harness> W H out.png [background.png] [focus] [adjusting] [end_armed] [pending] [family]"""
import json, re, subprocess, sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]


def symbols():
    """engine/cc_symbols.h: name -> [(x, y, how)], in a 24 x 24 box."""
    h = (ROOT / "engine" / "cc_symbols.h").read_text(encoding="utf-8")
    points = [tuple(map(int, m)) for m in re.findall(r"\{(-?\d+), (-?\d+), (-?\d+)\}", h)]
    return {n: [(x / 100, y / 100, how) for x, y, how in points[int(i):int(i) + int(k)]]
            for n, i, k in re.findall(r'\{L"(\w+)", (\d+), (\d+)\}', h)}


FONT = "/usr/share/fonts/opentype/inter/Inter-Regular.otf"
BOLD = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
SYM = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def rgba(v):
    return ((v >> 24) & 255, (v >> 16) & 255, (v >> 8) & 255, v & 255)


def render(harness, W, H, out, bg=None, focus=None, adjusting=None, end_armed=0, pending=0, family=0, small=None):
    args = [harness, "layout", str(W), str(H)]
    if focus is not None:
        args += [str(focus), str(int(bool(adjusting))), str(end_armed), str(pending), str(family)]
    if small:
        args = [harness, "small", *(str(x) for x in small)]
    items = [json.loads(x) for x in subprocess.run(args, capture_output=True, text=True, check=True).stdout.splitlines()]
    if "canvas" in items[0]:
        W, H = items.pop(0)["canvas"]
    base = Image.open(bg).convert("RGB").resize((W, H)) if bg else Image.new("RGB", (W, H), (30, 60, 70))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    S = 2  # supersample shapes
    for d in items:
        if "hit" in d:
            continue
        k = d["kind"]
        if k == 4:  # a line with round ends
            pad = d["stroke"] / 2 + 2  # only the line's own box: a controller is some 70 of these
            ox, oy = int(min(d["x"], d["x"] + d["w"]) - pad), int(min(d["y"], d["y"] + d["h"]) - pad)
            bw, bh = int(abs(d["w"]) + 2 * pad) + 2, int(abs(d["h"]) + 2 * pad) + 2
            sh = Image.new("RGBA", (bw * S, bh * S), (0, 0, 0, 0))
            g = ImageDraw.Draw(sh)
            x, y, r = (d["x"] - ox) * S, (d["y"] - oy) * S, d["stroke"] * S / 2
            x1, y1 = x + d["w"] * S, y + d["h"] * S
            g.line([x, y, x1, y1], fill=rgba(d["rgba"]), width=max(1, round(2 * r)))
            for cx, cy in ((x, y), (x1, y1)):
                g.ellipse([cx - r, cy - r, cx + r, cy + r], fill=rgba(d["rgba"]))
            layer.alpha_composite(sh.resize((bw, bh), Image.LANCZOS), (max(0, ox), max(0, oy)))
        elif k == 5:  # a shade: alpha runs from rgba's to `stroke` down the rectangle
            r, g, b, a0 = rgba(d["rgba"])
            sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            pen = ImageDraw.Draw(sh)
            for y in range(int(d["y"]), min(H, int(d["y"] + d["h"]))):
                pen.line([(0, y), (W, y)], fill=(r, g, b, int(a0 + (d["stroke"] - a0) * (y - d["y"]) / d["h"])))
            layer = Image.alpha_composite(layer, sh)
        elif k in (0, 1):
            st = d["stroke"] if k else 0  # only the shape's own box, as for a line
            ox, oy = int(d["x"] - st) - 2, int(d["y"] - st) - 2
            bw, bh = int(d["w"] + 2 * st) + 5, int(d["h"] + 2 * st) + 5
            sh = Image.new("RGBA", (bw * S, bh * S), (0, 0, 0, 0))
            g = ImageDraw.Draw(sh)
            x, y, w, h, r = (d["x"] - ox) * S, (d["y"] - oy) * S, d["w"] * S, d["h"] * S, d["r"] * S
            if k == 0:
                g.rounded_rectangle([x, y, x + w, y + h], radius=r, fill=rgba(d["rgba"]))
            else:
                g.rounded_rectangle([x - st * S, y - st * S, x + w + st * S, y + h + st * S], radius=r + st * S, fill=rgba(d["rgba"]))
                g.rounded_rectangle([x, y, x + w, y + h], radius=r, fill=(0, 0, 0, 0))
            layer.alpha_composite(sh.resize((bw, bh), Image.LANCZOS), (max(0, ox), max(0, oy)), (max(0, -ox), max(0, -oy)))
        else:
            g = ImageDraw.Draw(layer)
            if k == 3:
                u, big = d["size"] * 1.2 / 24, 4
                box = int(24 * u) + 4
                sh = Image.new("RGBA", (box * big, box * big), (0, 0, 0, 0))
                pen = ImageDraw.Draw(sh)
                last, r = None, 0.75 * u * big
                for sx, sy, how in symbols()[d["text"]]:
                    at = ((sx * u + 2) * big, (sy * u + 2) * big)
                    if how >= 0:
                        c = rgba(0x6EA8F2FF if how & 1 and d["rgba"] == 0xFFFFFFFF else d["rgba"])
                        c = (*c[:3], c[3] // 2 if how & 2 else c[3])
                        pen.line([last, at], fill=c, width=max(1, round(2 * r)))
                        for ex, ey in (last, at):
                            pen.ellipse([ex - r, ey - r, ex + r, ey + r], fill=c)
                    last = at
                layer.alpha_composite(sh.resize((box, box), Image.LANCZOS),
                                      (max(0, round(d["x"] + d["w"] / 2 - box / 2)), max(0, round(d["y"] + d["h"] / 2 - box / 2))))
            else:
                arabic = any("\u0600" <= c <= "\u06ff" for c in d["text"])
                name = (SYM.replace("Sans.", "Sans-Bold.") if d["bold"] else SYM) if arabic else BOLD if d["bold"] else FONT
                f = ImageFont.truetype(name, max(1, int(d["size"] * (0.9 if arabic else 1))))
                anchor = {0: "la", 1: "ma", 2: "ra"}[d["align"]]
                g.text((d["x"], d["y"]), d["text"], font=f, fill=rgba(d["rgba"]), anchor=anchor,
                       **({"direction": "rtl"} if arabic else {}))
    Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB").save(out)
    return items


if __name__ == "__main__":
    a = sys.argv
    render(a[1], int(a[2]), int(a[3]), a[4], a[5] if len(a) > 5 and a[5] != "-" else None,
           int(a[6]) if len(a) > 6 else None, len(a) > 7 and a[7] == "1",
           *(int(x) for x in a[8:11]))
