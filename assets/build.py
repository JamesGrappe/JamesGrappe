#!/usr/bin/env python3
"""Build the profile README's animated SVGs in the style of jamesgrappe.me:
black shapes with light spilling out from behind them, mapped through the
"UVA night" palette (navy -> sky -> orange -> white) with scanlines on top.

Everything is SVG filters + SMIL, so it animates inside an <img> on GitHub.

  header.svg   the name
  divider.svg  a thin bar of the same light
  airfoil.svg  streamlines around a Joukowski airfoil (potential flow + Kutta condition)

usage: python build.py path/to/Unbounded[wght].ttf
"""
import cmath, math, os, sys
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

MONO = 'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"'
DIM = "#8e8e96"

def corner_marks(W, H, m=16, L=14, op=.35):
    p = (f"M{m} {m+L}V{m}H{m+L} M{W-m-L} {m}H{W-m}V{m+L} "
         f"M{W-m} {H-m-L}V{H-m}H{W-m-L} M{m+L} {H-m}H{m}V{H-m-L}")
    return f'<path d="{p}" fill="none" stroke="#fff" stroke-opacity="{op}" stroke-width="1.2"/>'

def ruler(x0, x1, y, step=10, major=50, h=(4, 9), op=.22):
    ticks = []
    for i, x in enumerate(range(x0, x1 + 1, step)):
        t = h[1] if (x - x0) % major == 0 else h[0]
        ticks.append(f"M{x} {y}v{-t}")
    return f'<path d="{"".join(ticks)}" stroke="#fff" stroke-opacity="{op}" stroke-width="1"/>'

def label(x, y, text, anchor="start", size=11, fill=DIM, spacing=1.5):
    return (f'<text x="{x}" y="{y}" {MONO} font-size="{size}" letter-spacing="{spacing}" '
            f'fill="{fill}" text-anchor="{anchor}">{text}</text>')

def build_header(font_file):
    W, H = 900, 300
    d, tw, cap = text_path(font_file, "JAMES GRAPPE", 72)
    tx, ty = (W - tw) / 2, 132 + cap / 2
    defs = halo_filter("h", W, H, near=5, far=26, freq=(0.006, 0.02), drift=60) + scanlines("s") + \
        f'<clipPath id="c"><rect width="{W}" height="{H}" rx="22"/></clipPath>'
    body = (f'<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="#000"/>'
            f'<g filter="url(#h)"><path transform="translate({tx:.1f} {ty:.1f})" d="{d}" fill="#fff"/></g>'
            f'<path transform="translate({tx:.1f} {ty:.1f})" d="{d}" fill="#000"/>'
            f'<rect width="{W}" height="{H}" fill="url(#s)"/>'
            + corner_marks(W, H)
            + label(42, 44, "JG / 01")
            + label(W - 42, 44, "38.0336°N  78.5080°W", "end")
            + label(W / 2, 236, "AEROSPACE &amp; MECHANICAL ENGINEERING  ·  UNIVERSITY OF VIRGINIA", "middle", 12.5, "#b4b4bc", 2.6)
            + ruler(60, W - 60, H - 30)
            + label(60, H - 42, "0", size=9) + label(W - 60, H - 42, "2028", "end", 9)
            + '</g>')
    return svg(W, H, defs, body, "James Grappe")

def build_divider():
    W, H = 900, 26
    defs = halo_filter("h", W, H, near=2, far=6, freq=(0.004, 0.2), drift=80, dur="10s", gain=(1.1, 0.9)) + scanlines("s", 2) + \
        f'<clipPath id="c"><rect width="{W}" height="{H}" rx="13"/></clipPath>'
    notches = "".join(f"M{x} 0v{H}" for x in range(48, W - 30, 24))
    body = (f'<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="#000"/>'
            f'<g filter="url(#h)"><rect x="18" y="{H/2-1.5}" width="{W-36}" height="3" rx="1.5" fill="#fff"/></g>'
            f'<rect x="18" y="{H/2-1}" width="{W-36}" height="2" rx="1" fill="#000"/>'
            f'<path d="{notches}" stroke="#000" stroke-width="2"/>'
            f'<rect width="{W}" height="{H}" fill="url(#s)"/></g>')
    return svg(W, H, defs, body, "")

# ---------- Joukowski airfoil in potential flow ----------
def joukowski(alpha_deg=6.0, mu=complex(-0.09, 0.11), U=1.0):
    """Flow past a cylinder with Kutta circulation, mapped to an airfoil by z = zeta + 1/zeta."""
    a = math.radians(alpha_deg)
    R = abs(1 - mu)
    beta = math.asin(mu.imag / R)
    G = 4 * math.pi * U * R * math.sin(a + beta)
    ea, eb = cmath.exp(1j * a), cmath.exp(-1j * a)
    dw = lambda zt: U * (eb - R * R * ea / (zt - mu) ** 2) + 1j * G / (2 * math.pi * (zt - mu))
    J = lambda zt: zt + 1 / zt
    def inv(z):
        r = cmath.sqrt(z * z - 4)
        c1, c2 = (z + r) / 2, (z - r) / 2
        return c1 if abs(c1 - mu) >= abs(c2 - mu) else c2
    rot = lambda z: z * eb                     # put the free stream along +x
    foil = [rot(J(mu + R * cmath.exp(1j * 2 * math.pi * k / 240))) for k in range(240)]
    xs = [p.real for p in foil]
    chord = max(xs) - min(xs)
    lines = []
    for k in range(-8, 9):
        off = k * 0.32 + 0.05
        z = (complex(-4.2, off)) * ea         # upstream, in the airfoil's frame
        zt = inv(z)
        pts = [rot(z)]
        for _ in range(3000):
            def vel(p):
                v = dw(p).conjugate()
                m = abs(v)
                return v / m if m > 1e-4 else 0
            h = 0.012 * max(1, abs(zt - mu))
            k1 = vel(zt); k2 = vel(zt + h / 2 * k1); k3 = vel(zt + h / 2 * k2); k4 = vel(zt + h * k3)
            step = h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
            if step == 0: break
            zt += step
            if abs(zt - mu) < R * 1.001: break
            p = rot(J(zt))
            if abs(p - pts[-1]) > 0.04: pts.append(p)
            if p.real > 4.2 or abs(p.imag) > 3: break
        if len(pts) > 5: lines.append(pts)
    cl = 2 * G / (U * chord)
    return foil, lines, cl, chord

def build_airfoil():
    W, H = 320, 240
    alpha = 6.0
    foil, lines, cl, chord = joukowski(alpha)
    s = 200 / chord
    cx = (max(p.real for p in foil) + min(p.real for p in foil)) / 2
    X = lambda p: W / 2 + (p.real - cx) * s
    Y = lambda p: H / 2 + 6 - p.imag * s
    path = lambda pts, close=False: "M" + " L".join(f"{X(p):.1f} {Y(p):.1f}" for p in pts) + (" Z" if close else "")
    fd = path(foil, True)
    grid = "".join(f"M{x} 0v{H}" for x in range(20, W, 20)) + "".join(f"M0 {y}h{W}" for y in range(20, H, 20))
    stream, dots = [], []
    for i, ln in enumerate(lines):
        d = path(ln)
        stream.append(f'<path d="{d}"/>')
        dots.append(f'<path d="{d}" stroke-dashoffset="0"><animate attributeName="stroke-dashoffset" '
                    f'values="{48 + i * 7};{i * 7}" dur="1.6s" repeatCount="indefinite"/></path>')
    defs = halo_filter("h", W, H, near=4, far=18, freq=(0.012, 0.03), drift=50, dur="12s") + scanlines("s") + \
        f'<clipPath id="c"><rect width="{W}" height="{H}" rx="22"/></clipPath>'
    body = (f'<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="#000"/>'
            f'<path d="{grid}" stroke="#fff" stroke-opacity=".045" stroke-width="1"/>'
            f'<g filter="url(#h)"><path d="{fd}" fill="#fff"/></g>'
            f'<g fill="none" stroke="#43c0ff" stroke-opacity=".32" stroke-width="1">{"".join(stream)}</g>'
            f'<g fill="none" stroke="#ffb066" stroke-width="1.6" stroke-linecap="round" stroke-dasharray="2 46">{"".join(dots)}</g>'
            f'<path d="{fd}" fill="#000" stroke="#fff" stroke-opacity=".25" stroke-width="1"/>'
            f'<rect width="{W}" height="{H}" fill="url(#s)"/>'
            + corner_marks(W, H, 12, 10, .3)
            + label(24, 32, "JOUKOWSKI AIRFOIL", size=9.5)
            + label(24, H - 22, f"α = {alpha:.0f}°", size=10, fill="#b4b4bc")
            + label(W - 24, H - 22, f"C<tspan font-size=\"7.5\" dy=\"2\">L</tspan><tspan dy=\"-2\"> = {cl:.2f}</tspan>", "end", 10, "#b4b4bc")
            + '</g>')
    return svg(W, H, defs, body, "Streamlines around a Joukowski airfoil")

if __name__ == "__main__":
    font = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "Unbounded.ttf")
    for name, s in [("header.svg", build_header(font)), ("divider.svg", build_divider()), ("airfoil.svg", build_airfoil())]:
        with open(os.path.join(HERE, name), "w", encoding="utf-8") as fh:
            fh.write(s)
        print(name, len(s) // 1024, "KB")
