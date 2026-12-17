#!/usr/bin/env python3
"""Build the profile README's animated SVGs in the style of jamesgrappe.me:
black shapes with light spilling out from behind them, mapped through the
"UVA night" palette (navy -> sky -> orange -> white) with scanlines on top.

Everything is SVG filters + SMIL, so it animates inside an <img> on GitHub.

  header.svg   the name
  divider.svg  a thin bar of the same light
  hull.svg     a concrete canoe, seen from above

usage: python build.py path/to/Unbounded[wght].ttf
"""
import math, os, sys
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------- palette: same stops as the site's shader ----------
STOPS = [(0.00, (0, 0, 0)), (0.20, (.024, .043, .118)), (0.40, (.075, .19, .44)),
         (0.58, (.12, .44, .88)), (0.72, (.26, .75, 1.0)), (0.84, (1.0, .69, .40)),
         (0.93, (1.0, .48, .10)), (1.00, (1.0, .96, .90))]

def smooth(a, b, x):
    t = min(1, max(0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)

def pal(t):
    c = STOPS[0][1]
    for (p0, _), (p1, c1) in zip(STOPS, STOPS[1:]):
        k = smooth(p0, p1, t)
        c = tuple(a + (b - a) * k for a, b in zip(c, c1))
    return c

def tables(gain, n=40):
    rows = [pal(min(1, gain * i / (n - 1))) for i in range(n)]
    return [" ".join(f"{r[ch]:.3f}" for r in rows) for ch in range(3)]

def palette_transfer(dur="9s"):
    # the light swells and settles by remapping the same grey through brighter/dimmer tables
    gains = [0.92, 1.0, 1.12, 1.0, 0.92]
    allt = [tables(g) for g in gains]
    out = []
    for ch, tag in enumerate("RGB"):
        vals = ";".join(t[ch] for t in allt)
        out.append(f'<feFunc{tag} type="table" tableValues="{allt[0][ch]}">'
                   f'<animate attributeName="tableValues" dur="{dur}" repeatCount="indefinite" values="{vals}"/></feFunc{tag}>')
    return "<feComponentTransfer>" + "".join(out) + "</feComponentTransfer>"

def halo_filter(fid, w, h, near, far, freq, drift, dur="14s", gain=(0.85, 0.75)):
    """Light from behind the source shape: two blurs of its alpha, modulated by drifting noise."""
    fx, fy = freq
    freqs = f"{fx} {fy};{fx*1.25:.4f} {fy*0.85:.4f};{fx*0.9:.4f} {fy*1.2:.4f};{fx} {fy}"
    return f'''
  <filter id="{fid}" filterUnits="userSpaceOnUse" x="-{drift}" y="-20" width="{w + 2*drift}" height="{h + 40}" color-interpolation-filters="sRGB">
    <feGaussianBlur in="SourceAlpha" stdDeviation="{near}" result="n"/>
    <feGaussianBlur in="SourceAlpha" stdDeviation="{far}" result="f"/>
    <feComposite in="n" in2="f" operator="arithmetic" k2="{gain[0]}" k3="{gain[1]}" result="g"/>
    <feColorMatrix in="g" type="matrix" values="0 0 0 1 0  0 0 0 1 0  0 0 0 1 0  0 0 0 0 1" result="gg"/>
    <feTurbulence type="fractalNoise" baseFrequency="{fx} {fy}" numOctaves="3" seed="11" result="t">
      <animate attributeName="baseFrequency" dur="{dur}" repeatCount="indefinite" values="{freqs}"/>
    </feTurbulence>
    <feOffset in="t" dx="0" result="to">
      <animate attributeName="dx" dur="{dur}" repeatCount="indefinite" values="0;-{drift};0" calcMode="spline" keySplines=".45 0 .55 1;.45 0 .55 1"/>
    </feOffset>
    <feColorMatrix in="to" type="matrix" values="1 0 0 0 0  1 0 0 0 0  1 0 0 0 0  0 0 0 0 1" result="tt"/>
    <feComposite in="gg" in2="tt" operator="arithmetic" k1="1.9" k2="0.3" result="v"/>
    {palette_transfer()}
  </filter>'''

def scanlines(pid, step=3):
    return (f'<pattern id="{pid}" width="4" height="{step}" patternUnits="userSpaceOnUse">'
            f'<rect width="4" height="1" fill="#000" opacity=".28"/></pattern>')

def svg(w, h, defs, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
            f'<title>{title}</title><defs>{defs}</defs>{body}</svg>\n')

# ---------- text to paths ----------
def text_path(font_file, text, size, tracking=-0.02):
    vf = TTFont(font_file)
    f = instancer.instantiateVariableFont(vf, {"wght": 800})
    gs, cmap, hmtx = f.getGlyphSet(), f.getBestCmap(), f["hmtx"]
    upm = f["head"].unitsPerEm
    s = size / upm
    pen = SVGPathPen(gs)
    x = 0
    for ch in text:
        g = cmap[ord(ch)]
        gs[g].draw(TransformPen(pen, (s, 0, 0, -s, x, 0)))
        x += hmtx[g][0] * s + tracking * size
    x -= tracking * size
    cap = f["OS/2"].sCapHeight * s
    return pen.getCommands(), x, cap

def build_header(font_file):
    W, H = 900, 280
    d, tw, cap = text_path(font_file, "JAMES GRAPPE", 72)
    tx, ty = (W - tw) / 2, H / 2 + cap / 2
    defs = halo_filter("h", W, H, near=5, far=26, freq=(0.006, 0.02), drift=60) + scanlines("s") + \
        f'<clipPath id="c"><rect width="{W}" height="{H}" rx="22"/></clipPath>'
    body = (f'<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="#000"/>'
            f'<g filter="url(#h)"><path transform="translate({tx:.1f} {ty:.1f})" d="{d}" fill="#fff"/></g>'
            f'<path transform="translate({tx:.1f} {ty:.1f})" d="{d}" fill="#000"/>'
            f'<rect width="{W}" height="{H}" fill="url(#s)"/></g>')
    return svg(W, H, defs, body, "James Grappe")

def build_divider():
    W, H = 900, 26
    defs = halo_filter("h", W, H, near=2, far=6, freq=(0.004, 0.2), drift=80, dur="10s", gain=(1.1, 0.9)) + scanlines("s", 2) + \
        f'<clipPath id="c"><rect width="{W}" height="{H}" rx="13"/></clipPath>'
    body = (f'<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="#000"/>'
            f'<g filter="url(#h)"><rect x="18" y="{H/2-1.5}" width="{W-36}" height="3" rx="1.5" fill="#fff"/></g>'
            f'<rect x="18" y="{H/2-1}" width="{W-36}" height="2" rx="1" fill="#000"/>'
            f'<rect width="{W}" height="{H}" fill="url(#s)"/></g>')
    return svg(W, H, defs, body, "")

def canoe_path(L=230, B=46, n=48):
    """Plan view of a canoe: pointed ends, fullest just aft of midships."""
    top, bot = [], []
    for i in range(n + 1):
        u = i / n                       # 0 bow .. 1 stern
        x = -L / 2 + L * u
        k = max(0.0, 1 - abs((2 * u - 1) / (1.0 + 0.08 * (1 if u > .5 else -1))) ** 2.1)
        y = (B / 2) * k ** 0.62
        top.append((x, -y)); bot.append((x, y))
    pts = top + bot[::-1]
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + " Z"

def build_hull():
    W = H = 260
    hull = canoe_path()
    tf = f"translate({W/2} {H/2}) rotate(-38)"
    thwarts = "".join(f'<line x1="{x}" y1="-20" x2="{x}" y2="20"/>' for x in (-50, 0, 52))
    defs = halo_filter("h", W, H, near=4, far=20, freq=(0.014, 0.014), drift=50, dur="12s") + scanlines("s") + \
        f'<clipPath id="c"><rect width="{W}" height="{H}" rx="28"/></clipPath>'
    body = (f'<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="#000"/>'
            f'<g filter="url(#h)"><path transform="{tf}" d="{hull}" fill="#fff"/></g>'
            f'<path transform="{tf}" d="{hull}" fill="#000"/>'
            f'<g transform="{tf}" stroke="#ffffff" stroke-opacity=".10" stroke-width="1.2">{thwarts}'
            f'<path d="{hull}" fill="none" transform="scale(.9)"/></g>'
            f'<rect width="{W}" height="{H}" fill="url(#s)"/></g>')
    return svg(W, H, defs, body, "Concrete canoe")

if __name__ == "__main__":
    font = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "Unbounded.ttf")
    for name, s in [("header.svg", build_header(font)), ("divider.svg", build_divider()), ("hull.svg", build_hull())]:
        with open(os.path.join(HERE, name), "w", encoding="utf-8") as fh:
            fh.write(s)
        print(name, len(s) // 1024, "KB")
