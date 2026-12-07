#!/usr/bin/env python3
"""ASTRAL AGE — pilot for an 80s New Age space-magic fantasy series.

Everything is original and generated here: nebula skies, chrome geometry,
glowing sigils, the hooded traveller Aurel, the astral moth, and a synth-pad
score. Frames are painted with numpy + Pillow and encoded with ffmpeg
(H.264 + AAC, 1080x1920, 48 s). Run:  python3 generate.py
"""
import math, os, random, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 24, 48.0
SCENE = DUR / 8
rng = random.Random(1986)
HERE = os.path.dirname(os.path.abspath(__file__))
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# ---------- colour helpers ----------
def lerp(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
def grad(stops, n=512):
    out = []
    for i in range(n):
        t = i / (n - 1) * (len(stops) - 1); j = min(int(t), len(stops) - 2)
        out.append(lerp(stops[j], stops[j + 1], t - j))
    return out

# ---------- backgrounds: airbrushed nebula ----------
def nebula(top, mid, bot, blobs, seed):
    r = random.Random(seed)
    small = np.zeros((120, 68, 3), np.float32)
    pal = grad([top, mid, bot])
    for y in range(120): small[y, :, :] = pal[int(y / 119 * 511)]
    yy, xx = np.mgrid[0:120, 0:68]
    for col, cx, cy, rad, amp in blobs:
        d2 = ((xx - cx * 68) / (rad * 68)) ** 2 + ((yy - cy * 120) / (rad * 120)) ** 2
        g = np.exp(-d2 * 2.2) * amp
        for c in range(3): small[:, :, c] += g * col[c] * 0.0042
    img = Image.fromarray(np.clip(small, 0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
    img = img.filter(ImageFilter.GaussianBlur(6))
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(420):  # stars
        x, y = r.uniform(0, W), r.uniform(0, H * 0.92); s = r.choice([1, 1, 2, 2, 3])
        a = r.randint(90, 255); tint = r.choice([(255,255,255),(190,230,255),(255,225,190),(255,200,240)])
        d.ellipse([x-s, y-s, x+s, y+s], fill=tint + (a,))
        if s == 3:
            d.line([x-9, y, x+9, y], fill=tint + (110,), width=2)
            d.line([x, y-9, x, y+9], fill=tint + (110,), width=2)
    return img.convert("RGBA")

_GLOW_CACHE = {}
def glow_sprite(size, color, power=2.0):
    size = max(16, int(round(size/16)*16))
    key = (size, color, power)
    if key in _GLOW_CACHE: return _GLOW_CACHE[key].copy()
    y, x = np.mgrid[0:size, 0:size]
    d = np.sqrt((x - size/2)**2 + (y - size/2)**2) / (size/2)
    a = np.clip(1 - d, 0, 1) ** power
    arr = np.zeros((size, size, 4), np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = color
    arr[..., 3] = (a * 255).astype(np.uint8)
    img = Image.fromarray(arr); _GLOW_CACHE[key] = img
    return img.copy()

def paste_glow(img, cx, cy, size, color, alpha=170, power=2.0):
    g = glow_sprite(size, color, power)
    if alpha < 255:
        g.putalpha(g.split()[3].point(lambda v: v * alpha // 255))
    img.alpha_composite(g, (int(cx - size/2), int(cy - size/2)))

# ---------- chrome geometry ----------
CHROME = grad([(38,44,92),(150,190,240),(240,250,255),(86,110,190),(30,34,80),(190,225,255),(70,60,140)])
def chrome_poly(img, pts, light=0.35, outline=(230,245,255,220)):
    mask = Image.new("L", (W, H), 0); ImageDraw.Draw(mask).polygon(pts, fill=255)
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    x0, x1, y0, y1 = int(min(xs)), int(max(xs)), int(min(ys)), int(max(ys))
    strip = Image.new("RGB", (max(1, x1-x0), max(1, y1-y0)))
    sd = ImageDraw.Draw(strip)
    for y in range(strip.height):
        t = (y / max(1, strip.height-1) * 0.75 + light) % 1.0
        sd.line([(0, y), (strip.width, y)], fill=CHROME[int(t*511)])
    img.paste(strip, (x0, y0), mask.crop((x0, y0, x1, y1)))
    ImageDraw.Draw(img, "RGBA").line(pts + [pts[0]], fill=outline, width=3)

def crystal(img, cx, base, h, wdt, color, glow=True):
    pts = [(cx, base-h), (cx+wdt, base-h*0.35), (cx+wdt*0.55, base), (cx-wdt*0.55, base), (cx-wdt, base-h*0.35)]
    if glow: paste_glow(img, cx, base-h*0.45, int(h*1.5), color, 90)
    d = ImageDraw.Draw(img, "RGBA")
    d.polygon(pts, fill=color + (150,))
    d.polygon([(cx, base-h), (cx+wdt, base-h*0.35), (cx, base)], fill=(255,255,255,90))
    d.line(pts + [pts[0]], fill=(255,255,255,230), width=3)
    d.line([(cx, base-h), (cx, base)], fill=(255,255,255,160), width=2)

# ---------- glowing sigil ring (sprite, rotatable) ----------
def sigil_sprite(size, color=(120,240,255), glyphs=18, seed=7):
    r = random.Random(seed)
    img = Image.new("RGBA", (size, size), (0,0,0,0))
    d = ImageDraw.Draw(img); c = size/2
    for rad, wd in [(0.485, 7), (0.44, 3), (0.335, 5), (0.30, 2)]:
        rr = size*rad; d.ellipse([c-rr, c-rr, c+rr, c+rr], outline=color+(255,), width=wd)
    for i in range(glyphs):  # rune ticks + dots between the rings
        a = i/glyphs*2*math.pi; ca, sa = math.cos(a), math.sin(a)
        r1, r2 = size*0.355, size*0.425
        if i % 3 == 0:
            d.ellipse([c+ca*size*0.39-7, c+sa*size*0.39-7, c+ca*size*0.39+7, c+sa*size*0.39+7], fill=color+(255,))
        else:
            d.line([c+ca*r1, c+sa*r1, c+ca*r2, c+sa*r2], fill=color+(255,), width=6)
            a2 = a + 0.10
            d.line([c+ca*r2, c+sa*r2, c+math.cos(a2)*r1, c+math.sin(a2)*r1], fill=color+(220,), width=4)
    pts = [(c+math.cos(-math.pi/2+i*2*math.pi/7)*size*0.29,
            c+math.sin(-math.pi/2+i*2*math.pi/7)*size*0.29) for i in range(7)]
    star = [pts[(i*3) % 7] for i in range(8)]
    d.line(star, fill=color+(235,), width=5)
    hexp = [(c+math.cos(i*math.pi/3)*size*0.16, c+math.sin(i*math.pi/3)*size*0.16) for i in range(6)]
    d.line(hexp+[hexp[0]], fill=color+(210,), width=4)
    d.ellipse([c-size*0.035, c-size*0.035, c+size*0.035, c+size*0.035], outline=color+(255,), width=5)
    glow = img.filter(ImageFilter.GaussianBlur(size*0.012))
    out = Image.new("RGBA", (size, size), (0,0,0,0))
    out.alpha_composite(glow); out.alpha_composite(glow); out.alpha_composite(img)
    return out

SIGIL_CYAN = sigil_sprite(1024, (110,235,255), 18, 7)
SIGIL_GOLD = sigil_sprite(1024, (255,205,110), 24, 11)
SIGIL_PINK = sigil_sprite(1024, (255,140,225), 15, 23)

_SIGIL_CACHE = {}
def paste_sigil(img, sprite, cx, cy, size, angle, alpha=255):
    key = (id(sprite), size, round(angle % 360), alpha)
    s = _SIGIL_CACHE.get(key)
    if s is None:
        s = sprite.resize((size, size), Image.BICUBIC).rotate(round(angle % 360), resample=Image.BICUBIC, expand=False)
        if alpha < 255: s.putalpha(s.split()[3].point(lambda v: v*alpha//255))
        if len(_SIGIL_CACHE) > 900: _SIGIL_CACHE.clear()
        _SIGIL_CACHE[key] = s
    img.alpha_composite(s, (int(cx-size/2), int(cy-size/2)))

# ---------- the traveller: Aurel, hooded, crescent clasp, orb staff ----------
def traveller(img, cx, ground, height, t=0.0, flip=1, orb=(140,245,255), cloak=(26,22,74), rim=(110,235,255)):
    """Silhouette figure `height` px tall standing with feet at `ground`."""
    h = height; bob = math.sin(t*2.2)*h*0.006
    top = ground - h + bob
    paste_glow(img, cx, ground-h*0.45, int(h*1.25), (70,60,180), 80)
    d = ImageDraw.Draw(img, "RGBA")
    sway = math.sin(t*1.7)*h*0.02
    # flowing cloak (layered, rim-lit)
    cloak_pts = [(cx-h*0.055, top+h*0.16), (cx+h*0.10*flip, top+h*0.30),
                 (cx+h*0.17*flip+sway, ground-h*0.02), (cx+h*0.05*flip, ground),
                 (cx-h*0.20*flip+sway*1.6, ground), (cx-h*0.15*flip, top+h*0.42),
                 (cx-h*0.11, top+h*0.22)]
    d.polygon([(x+5*flip, y) for x, y in cloak_pts], fill=rim+(160,))
    d.polygon(cloak_pts, fill=cloak+(255,))
    d.polygon([(cx-h*0.02, top+h*0.30), (cx+h*0.08*flip, top+h*0.34),
               (cx+h*0.10*flip+sway, ground), (cx-h*0.06*flip, ground)],
              fill=(lerp(cloak, (120,80,220), 0.45))+(255,))
    for fx in (-0.10, -0.03, 0.05):
        d.line([(cx+flip*h*fx, top+h*0.40), (cx+flip*h*(fx*1.7)+sway, ground-h*0.015)],
               fill=(150,120,255,110), width=max(2,int(h*0.009)))
    d.line([(cx-h*0.19*flip+sway*1.6, ground-h*0.012), (cx+h*0.16*flip+sway, ground-h*0.012)],
           fill=(255,205,110,190), width=max(2,int(h*0.010)))
    # magenta scarf streaming behind
    upper, lower = [], []
    for i in range(9):
        xx = cx - flip*h*(0.02+0.045*i)
        yy = top + h*0.255 + math.sin(t*3.0 - i*0.85)*h*0.030 + i*h*0.016
        wdt = h*0.052*(1-i/11)
        upper.append((xx, yy-wdt/2)); lower.append((xx, yy+wdt/2))
    d.polygon(upper+lower[::-1], fill=(232,60,170,242))
    d.line(upper, fill=(255,170,230,220), width=max(2,int(h*0.008)))
    # hood + shadowed face with two star eyes
    hr = h*0.115; hx, hy = cx, top+hr
    hood = [(hx-hr*1.05, hy+hr*1.25), (hx-hr*0.95, hy-hr*0.25), (hx-hr*0.35, hy-hr*1.05),
            (hx+hr*0.55, hy-hr*1.35), (hx+hr*0.95, hy-hr*0.45), (hx+hr*1.05, hy+hr*1.25),
            (hx+hr*0.4, hy+hr*0.95), (hx-hr*0.4, hy+hr*0.95)]
    d.polygon([(x+5*flip, y) for x, y in hood], fill=rim+(170,))
    d.polygon(hood, fill=lerp(cloak,(150,105,255),0.55)+(255,))
    d.line(hood+[hood[0]], fill=(255,205,110,200), width=max(2,int(h*0.007)))
    d.ellipse([hx-hr*0.42, hy-hr*0.18, hx+hr*0.42, hy+hr*0.88], fill=(12,10,38,255))
    for sgn in (-1, 1):
        ex = hx + sgn*hr*0.24 + flip*hr*0.06; ey = hy + hr*0.16
        paste_glow(img, ex, ey, int(hr*0.42), orb, 190)
        d.ellipse([ex-hr*0.055, ey-hr*0.055, ex+hr*0.055, ey+hr*0.055], fill=(235,255,255,255))
    # gold crescent clasp
    gx, gy, gr = cx+flip*h*0.015, top+h*0.30, h*0.045
    d.ellipse([gx-gr, gy-gr, gx+gr, gy+gr], fill=(255,205,110,255))
    d.ellipse([gx-gr*0.25, gy-gr*1.05, gx+gr*1.15, gy+gr*0.95], fill=cloak+(255,))
    paste_glow(img, gx, gy, int(gr*5), (255,190,90), 120)
    # arm + tall staff with glowing orb and crescent
    sx = cx + flip*h*0.24; stop, sbot = top-h*0.06, ground-h*0.01
    d.line([(cx+flip*h*0.05, top+h*0.36), (sx, top+h*0.44)], fill=cloak+(255,), width=max(4,int(h*0.045)))
    d.line([(sx, stop+h*0.10), (sx, sbot)], fill=(210,170,110,255), width=max(3,int(h*0.016)))
    d.line([(sx, stop+h*0.10), (sx, sbot)], fill=(255,235,190,255), width=max(2,int(h*0.006)))
    pulse = 1 + 0.10*math.sin(t*3.4)
    paste_glow(img, sx, stop+h*0.045, int(h*0.42*pulse), orb, 215)
    orr = h*0.052*pulse
    d.ellipse([sx-orr, stop+h*0.045-orr, sx+orr, stop+h*0.045+orr], fill=(255,255,255,255))
    d.ellipse([sx-orr, stop+h*0.045-orr, sx+orr, stop+h*0.045+orr], outline=orb+(255,), width=max(2,int(h*0.008)))
    cr = h*0.085
    d.arc([sx-cr, stop+h*0.045-cr, sx+cr, stop+h*0.045+cr], start=115, end=425,
          fill=(255,215,130,255), width=max(3,int(h*0.014)))
    # ground shadow / light pool
    d.ellipse([cx-h*0.30, ground-h*0.022, cx+h*0.30, ground+h*0.022], fill=(0,0,10,110))
    paste_glow(img, cx, ground, int(h*0.85), orb, 55)

def particles(img, t, n=46, color=(180,240,255), seed=5, rise=60):
    r = random.Random(seed); d = ImageDraw.Draw(img, "RGBA")
    for _ in range(n):
        x0, y0, sp, ph = r.uniform(0, W), r.uniform(0, H), r.uniform(0.5, 1.4), r.uniform(0, 6.28)
        y = (y0 - t*rise*sp) % H; x = x0 + math.sin(t*1.3+ph)*26
        a = int(120 + 110*math.sin(t*2.4+ph)**2); s = r.choice([2,3,3,4])
        d.ellipse([x-s, y-s, x+s, y+s], fill=color+(a,))

_TITLE_CACHE = {}
def chrome_text(img, text, cy, size, spacing=14, sub=None, sub_size=44):
    key = (text, cy, size, sub)
    if key not in _TITLE_CACHE:
        ov = Image.new("RGBA", (W, H), (0,0,0,0))
        font = ImageFont.truetype(SANS, size)
        widths = [font.getlength(ch) for ch in text]
        total = sum(widths) + spacing*(len(text)-1); x = (W-total)/2
        mask = Image.new("L", (W, H), 0); md = ImageDraw.Draw(mask)
        for ch, wdt in zip(text, widths):
            md.text((x, cy), ch, font=font, fill=255); x += wdt + spacing
        strip = Image.new("RGB", (W, H)); sd = ImageDraw.Draw(strip)
        for y in range(cy-10, cy+size+30):
            tt = (y-cy)/max(1, size)
            sd.line([(0, y), (W, y)], fill=CHROME[int((0.16+tt*0.34) % 1.0*511)])
        shadow = Image.new("RGBA", (W, H), (0,0,0,0)); shadow.paste((10,4,40), (0, 7), mask)
        ov.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(5)))
        glowm = Image.new("RGBA", (W, H), (0,0,0,0)); glowm.paste((120,200,255), (0,0), mask)
        ov.alpha_composite(glowm.filter(ImageFilter.GaussianBlur(16)))
        ov.paste(strip, (0, 0), mask)
        d = ImageDraw.Draw(ov, "RGBA")
        d.line([(W/2-total/2, cy+size+26), (W/2+total/2, cy+size+26)], fill=(255,205,110,230), width=3)
        for sx in (W/2-total/2, W/2+total/2):
            d.polygon([(sx, cy+size+14), (sx+11, cy+size+26), (sx, cy+size+38), (sx-11, cy+size+26)],
                      fill=(255,205,110,255))
        if sub:
            sf = ImageFont.truetype(SANS, sub_size)
            sw = sf.getlength(sub) + 10*(len(sub)-1); x = (W-sw)/2
            for ch in sub:
                d.text((x, cy+size+52), ch, font=sf, fill=(225,240,255,255)); x += sf.getlength(ch)+10
        _TITLE_CACHE[key] = ov
    img.alpha_composite(_TITLE_CACHE[key])

def planet(img, cx, cy, r, c1, c2, ring=True):
    paste_glow(img, cx, cy, int(r*3.4), c1, 110)
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([cx-r, cy-r, cx+r, cy+r], fill=c2+(255,))
    for i in range(28):
        tt = i/27; rr = r*(1-tt*0.72)
        ox, oy = cx-r*0.34*tt, cy-r*0.34*tt
        d.ellipse([ox-rr, oy-rr, ox+rr, oy+rr], fill=lerp(c2, c1, tt)+(255,))
    for k in range(4):  # soft bands
        yy = cy - r*0.55 + k*r*0.36
        d.arc([cx-r*0.96, yy-r*0.30, cx+r*0.96, yy+r*0.30], start=12, end=168,
              fill=(255,255,255,30), width=max(3,int(r*0.09)))
    d.ellipse([cx-r, cy-r, cx+r, cy+r], outline=(255,255,255,120), width=3)
    if ring:
        for k, a in enumerate([200, 150, 100]):
            rw, rh = r*(1.9+0.22*k), r*(0.42+0.06*k)
            d.arc([cx-rw, cy-rh, cx+rw, cy+rh], start=8, end=172, fill=(255,220,170,a), width=7-k*2)
            d.arc([cx-rw, cy-rh, cx+rw, cy+rh], start=188, end=352, fill=(255,235,200,a), width=7-k*2)

# ---------- eight shots ----------
BGS = [
 nebula((16,8,54),(88,20,110),(8,30,70),
        [((255,70,190),.25,.30,.42,120),((40,220,255),.80,.22,.38,110),((140,70,255),.55,.62,.5,90)], 1),
 nebula((10,16,64),(30,90,140),(60,16,90),
        [((50,230,255),.78,.26,.4,115),((255,120,210),.16,.5,.4,85),((90,90,255),.5,.78,.5,80)], 2),
 nebula((26,6,60),(120,24,120),(10,40,80),
        [((255,150,80),.5,.34,.36,105),((255,70,190),.14,.66,.42,95),((60,220,255),.88,.6,.4,95)], 3),
 nebula((8,26,58),(16,110,130),(70,20,100),
        [((70,255,220),.3,.24,.42,105),((150,90,255),.82,.44,.44,100),((255,110,200),.55,.8,.45,75)], 4),
 nebula((18,8,66),(96,30,150),(12,60,90),
        [((255,190,90),.72,.2,.34,110),((255,80,200),.2,.42,.46,105),((70,200,255),.6,.72,.5,85)], 5),
 nebula((12,10,58),(60,20,130),(90,30,60),
        [((255,220,140),.5,.42,.4,120),((255,90,190),.12,.18,.4,90),((80,230,255),.9,.7,.42,90)], 6),
 nebula((6,18,54),(14,84,96),(34,14,84),
        [((90,255,190),.26,.3,.44,100),((255,140,220),.8,.3,.4,90),((120,120,255),.5,.75,.5,85)], 7),
 nebula((20,8,62),(110,26,130),(10,36,84),
        [((255,80,200),.22,.26,.44,120),((60,230,255),.82,.3,.4,110),((255,200,110),.5,.66,.42,90)], 8),
]

def ground_reflect(img, y, color=(30,20,80)):
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, y, W, H], fill=color+(235,))
    for i in range(9):
        yy = y + (H-y)*(i/8)**1.6
        d.line([(0, yy), (W, yy)], fill=(140,220,255,70), width=2)
    for i in range(-6, 7):
        d.line([(W/2+i*46, y), (W/2+i*260, H)], fill=(140,220,255,55), width=2)

def scene(i, lt):
    """lt: local time 0..SCENE inside shot i."""
    img = BGS[i].copy(); t = i*SCENE + lt; p = lt/SCENE
    zoom = 1 + 0.045*math.sin(p*math.pi)  # gentle push-in, never a held still
    if i == 0:  # OPENING GRAB: traveller + huge sigil + chrome pyramid + title
        paste_glow(img, W/2, 760, 1150, (150,60,230), 120)
        paste_sigil(img, SIGIL_CYAN, W/2, 740, 980, t*9)
        paste_sigil(img, SIGIL_GOLD, W/2, 740, 700, -t*13, 210)
        chrome_poly(img, [(W/2, 1080), (W/2+430, 1560), (W/2-430, 1560)], 0.15)
        chrome_poly(img, [(W/2, 1080), (W/2+430, 1560), (W/2, 1560)], 0.55)
        ground_reflect(img, 1560, (24,14,66))
        traveller(img, W/2-60, 1640, 780, t)
        crystal(img, 150, 1660, 330, 62, (90,230,255)); crystal(img, 940, 1680, 270, 52, (255,130,225))
        particles(img, t, 50)
        chrome_text(img, "ASTRAL AGE", 172, 118, sub="EPISODE ONE · STAR MAGIC")
    elif i == 1:  # crystal causeway to chrome monoliths, ringed planet
        planet(img, 770, 430, 215, (255,170,220), (90,60,200))
        paste_sigil(img, SIGIL_PINK, 250, 380, 380, t*11, 200)
        ground_reflect(img, 1420, (16,26,74))
        for k, (x, hgt, wd) in enumerate([(120,760,120),(300,560,92),(820,640,104),(985,860,128)]):
            chrome_poly(img, [(x-wd,1420),(x-wd,1420-hgt),(x,1420-hgt-90),(x+wd,1420-hgt),(x+wd,1420)], 0.12+0.14*k)
        d = ImageDraw.Draw(img, "RGBA")
        d.polygon([(430,1920),(650,1920),(575,1420),(505,1420)], fill=(52,40,130,255))
        d.line([(540,1920),(540,1420)], fill=(150,240,255,200), width=5)
        for k in range(7):
            yy = 1460 + k*k*11; ww = 26+k*16
            d.line([(540-ww,yy),(540+ww,yy)], fill=(255,205,110,190), width=4)
        walk = math.sin(t*2.6)*8
        traveller(img, 540+walk, 1560, 470, t*1.6)
        crystal(img, 210, 1600, 300, 56, (90,230,255)); crystal(img, 880, 1620, 340, 60, (150,255,210))
        particles(img, t, 42, (170,230,255), 9)
    elif i == 2:  # spellcasting close-up: rotating sigils, levitating crystals
        paste_glow(img, W/2, 820, 1200, (255,120,60), 80)
        paste_sigil(img, SIGIL_GOLD, W/2, 800, 1010, t*14)
        paste_sigil(img, SIGIL_CYAN, W/2, 800, 760, -t*19, 225)
        paste_sigil(img, SIGIL_PINK, W/2, 800, 500, t*26, 200)
        ground_reflect(img, 1600, (34,12,66))
        traveller(img, W/2, 1690, 860, t, orb=(255,205,110))
        for k in range(6):
            a = t*0.9 + k*math.pi/3
            cx, cy = W/2+math.cos(a)*430, 900+math.sin(a)*330
            crystal(img, cx, cy+90, 170, 34, [(90,230,255),(255,130,225),(255,205,110)][k%3])
        particles(img, t, 64, (255,220,170), 13, 90)
    elif i == 3:  # chrome geometry city, floating tetrahedra, light waterfall
        paste_sigil(img, SIGIL_CYAN, 830, 330, 420, t*10, 190)
        planet(img, 240, 360, 130, (150,240,255), (60,80,220), ring=False)
        for k, (x, hgt, wd) in enumerate([(90,980,105),(270,720,84),(450,1080,118),(640,800,90),(820,1020,112),(990,760,88)]):
            chrome_poly(img, [(x-wd,1620),(x-wd,1620-hgt),(x+wd,1620-hgt),(x+wd,1620)], 0.1+0.13*k)
            d = ImageDraw.Draw(img, "RGBA")
            for wy in range(int(1620-hgt)+70, 1560, 92):
                for wx in range(int(x-wd)+26, int(x+wd)-10, 44):
                    if (wx*7+wy) % 3: d.rectangle([wx,wy,wx+18,wy+26], fill=(255,225,150,215))
        for k in range(5):  # floating chrome tetrahedra
            cx = 170+k*195; cy = 560+math.sin(t*1.4+k*1.7)*46 - (k%2)*130; s = 74-(k%3)*12
            chrome_poly(img, [(cx,cy-s),(cx+s,cy+s*0.75),(cx-s,cy+s*0.75)], 0.2+0.15*k)
            chrome_poly(img, [(cx,cy-s),(cx+s,cy+s*0.75),(cx,cy+s*0.75)], 0.62)
        d = ImageDraw.Draw(img, "RGBA")
        for k in range(26):  # waterfall of light
            x = 500 + (k*37) % 90; off = (t*420 + k*83) % 620
            d.line([(x, 980+off), (x, 1030+off)], fill=(170,245,255,170), width=4)
        ground_reflect(img, 1620, (14,30,72))
        d.polygon([(0,1620),(W,1620),(W,1685),(0,1685)], fill=(40,34,110,255))
        traveller(img, 540, 1690, 560, t, flip=-1)
        particles(img, t, 40, (160,255,230), 17)
    elif i == 4:  # the astral moth: giant glowing wings, traveller rides
        paste_glow(img, 760, 420, 760, (255,190,90), 105)
        planet(img, 780, 420, 165, (255,215,150), (200,90,160))
        paste_sigil(img, SIGIL_PINK, 230, 300, 360, -t*12, 180)
        cx, cy = W/2, 1010 + math.sin(t*1.5)*36
        flap = math.sin(t*2.6)*0.16
        for sgn in (-1, 1):  # vast translucent wings with eye-spots
            for layer, (sc, col, al) in enumerate([(1.0,(150,80,255),125),(0.74,(255,110,220),135),(0.48,(110,235,255),145)]):
                pts = []
                for k in range(13):
                    a = -0.35 + k/12*2.5
                    rx = 505*sc*(0.55+0.45*math.sin(a*0.9))
                    pts.append((cx+sgn*math.sin(a)*rx, cy-60-math.cos(a)*(400+flap*480)*sc+ (k/12)**2*330*sc))
                ImageDraw.Draw(img, "RGBA").polygon(pts, fill=col+(al,))
                ImageDraw.Draw(img, "RGBA").line(pts+[pts[0]], fill=(255,255,255,190), width=4)
            ex, ey = cx+sgn*330, cy-190-flap*330
            paste_glow(img, ex, ey, 240, (255,205,110), 190)
            d = ImageDraw.Draw(img, "RGBA")
            d.ellipse([ex-52,ey-52,ex+52,ey+52], fill=(255,205,110,235))
            d.ellipse([ex-26,ey-26,ex+26,ey+26], fill=(60,20,110,255))
            d.ellipse([ex-9,ey-9,ex+9,ey+9], fill=(255,255,255,255))
        d = ImageDraw.Draw(img, "RGBA")  # moth body + antennae
        d.ellipse([cx-8, cy-190, cx+116, cy+260], fill=(44,30,110,255))
        d.ellipse([cx-8, cy-190, cx+116, cy+260], outline=(160,240,255,220), width=4)
        for sgn in (-1, 1):
            pts = [(cx+54+sgn*26, cy-180)] + [(cx+54+sgn*(26+38*k), cy-180-52*k+math.sin(t*3+k)*10) for k in range(1,5)]
            d.line(pts, fill=(255,215,150,255), width=7)
            paste_glow(img, pts[-1][0], pts[-1][1], 90, (255,215,150), 200)
        for k in range(5):
            yy = cy-90+k*72
            d.arc([cx-4,yy-30,cx+112,yy+30], start=15, end=165, fill=(255,170,230,200), width=6)
        traveller(img, cx+96, cy-120, 440, t)
        for k in range(7):  # cloud sea below
            paste_glow(img, 90+k*155, 1760+((k*53) % 90), 430, (120,90,230), 95, 1.4)
        particles(img, t, 56, (255,230,190), 21, 40)
    elif i == 5:  # the portal gate: concentric sigils, traveller steps through
        paste_glow(img, W/2, 900, 1250, (255,210,130), 130)
        paste_sigil(img, SIGIL_GOLD, W/2, 900, 1040, t*8)
        paste_sigil(img, SIGIL_CYAN, W/2, 900, 830, -t*12, 230)
        paste_sigil(img, SIGIL_PINK, W/2, 900, 620, t*17, 215)
        paste_glow(img, W/2, 900, 560, (255,255,240), 215, 1.6)
        for k, x in enumerate([120, 960]):  # chrome gate pillars
            chrome_poly(img, [(x-78,1660),(x-78,560),(x,470),(x+78,560),(x+78,1660)], 0.18+0.3*k)
            crystal(img, x, 520, 190, 42, (255,205,110))
        ground_reflect(img, 1660, (30,18,70))
        traveller(img, W/2, 1700, 700, t, orb=(255,225,160))
        d = ImageDraw.Draw(img, "RGBA")
        for k in range(18):  # starburst rays
            a = k/18*2*math.pi + t*0.25; r1, r2 = 300, 470+60*math.sin(t*3+k)
            d.line([W/2+math.cos(a)*r1, 900+math.sin(a)*r1, W/2+math.cos(a)*r2, 900+math.sin(a)*r2],
                   fill=(255,240,200,150), width=5)
        particles(img, t, 60, (255,240,210), 27, 110)
    elif i == 6:  # crystal forest under aurora, companion orb-fox
        for k in range(4):  # aurora ribbons
            pts = [(x, 240+k*95+math.sin(x/210+t*0.9+k)*70) for x in range(0, W+60, 60)]
            col = [(90,255,190),(110,235,255),(255,140,225),(170,140,255)][k]
            ImageDraw.Draw(img, "RGBA").line(pts, fill=col+(120,), width=44-k*7)
        img2 = img.filter(ImageFilter.GaussianBlur(9)); img.paste(img2, (0,0))
        planet(img, 225, 330, 105, (210,255,235), (70,160,170), ring=False)
        paste_sigil(img, SIGIL_CYAN, 850, 640, 400, t*10, 175)
        ground_reflect(img, 1580, (12,44,62))
        for k, (x, hgt, wd, col) in enumerate([(90,760,74,(90,255,210)),(235,520,56,(110,235,255)),
                (860,640,66,(255,140,225)),(985,900,84,(150,170,255)),(700,420,48,(90,255,210)),(390,380,44,(255,205,110))]):
            crystal(img, x, 1640, hgt, wd, col)
        traveller(img, 470, 1660, 620, t)
        fx, fy = 730, 1610 + abs(math.sin(t*4.2))*-26  # little orb-fox companion
        paste_glow(img, fx, fy-60, 300, (255,170,90), 150)
        d = ImageDraw.Draw(img, "RGBA")
        d.ellipse([fx-72, fy-92, fx+78, fy+6], fill=(255,150,80,255))
        d.polygon([(fx+52,fy-84),(fx+66,fy-150),(fx+92,fy-80)], fill=(255,150,80,255))
        d.polygon([(fx+8,fy-92),(fx+16,fy-158),(fx+44,fy-90)], fill=(255,120,90,255))
        d.polygon([(fx-66,fy-70),(fx-150,fy-130+math.sin(t*5)*16),(fx-120,fy-16)], fill=(255,205,140,255))
        d.ellipse([fx+52,fy-66,fx+68,fy-50], fill=(30,16,60,255))
        d.ellipse([fx+84,fy-48,fx+98,fy-34], fill=(30,16,60,255))
        for lx in (-44, 40): d.line([(fx+lx,fy-4),(fx+lx,fy+34)], fill=(230,120,70,255), width=15)
        particles(img, t, 52, (190,255,225), 31, 70)
    else:  # FINALE: traveller remembered — same hero shot, dawn nebula, title
        paste_glow(img, W/2, 720, 1200, (255,110,200), 115)
        paste_sigil(img, SIGIL_GOLD, W/2, 720, 1000, -t*8)
        paste_sigil(img, SIGIL_CYAN, W/2, 720, 720, t*12, 220)
        planet(img, 190, 1180, 120, (255,190,230), (110,70,220))
        chrome_poly(img, [(W/2,1060),(W/2+450,1560),(W/2-450,1560)], 0.3)
        chrome_poly(img, [(W/2,1060),(W/2+450,1560),(W/2,1560)], 0.68)
        ground_reflect(img, 1560, (28,16,72))
        traveller(img, W/2-60, 1650, 800, t, orb=(255,215,150))
        crystal(img, 140, 1670, 360, 66, (255,140,225)); crystal(img, 950, 1690, 300, 56, (90,230,255))
        particles(img, t, 58, (255,225,200), 37)
        chrome_text(img, "ASTRAL AGE", 150, 118, sub="THE JOURNEY BEGINS")
    if zoom != 1.0:
        nw, nh = int(W*zoom), int(H*zoom)
        img = img.resize((nw, nh), Image.BICUBIC).crop(((nw-W)//2, (nh-H)//2, (nw-W)//2+W, (nh-H)//2+H))
    # soft vignette for a finished, postable frame
    vig = glow_sprite(1080, (0,0,0), 1.0)
    return img.convert("RGB")

# ---------- original synth-pad score ----------
def score(path):
    sr = 44100; n = int(sr*DUR); t = np.arange(n)/sr
    audio = np.zeros((n, 2))
    chords = [  # Am9  Fmaj9  Cmaj9  G6  Am9  Fmaj9  Dm9  E7sus->Am
        [110.0, 164.81, 261.63, 329.63, 493.88], [87.31, 174.61, 261.63, 329.63, 392.0],
        [130.81, 196.0, 329.63, 493.88, 587.33], [98.0, 196.0, 293.66, 329.63, 493.88],
        [110.0, 164.81, 261.63, 392.0, 493.88], [87.31, 174.61, 220.0, 329.63, 392.0],
        [146.83, 220.0, 349.23, 440.0, 523.25], [110.0, 164.81, 261.63, 329.63, 659.25]]
    for ci, chord in enumerate(chords):
        s0, s1 = int(ci*SCENE*sr), int((ci+1)*SCENE*sr)
        seg_t = t[s0:s1] - ci*SCENE
        env = np.minimum(1, seg_t/1.6) * np.minimum(1, (SCENE-seg_t)/1.6)
        for fi, f in enumerate(chord):
            for det, amp in [(0.0, 0.16), (0.35, 0.07), (-0.35, 0.07)]:
                ph = 2*np.pi*(f+det)*seg_t + fi
                wave_ = np.sin(ph) + 0.35*np.sin(2*ph) + 0.12*np.sin(3*ph)
                pan = 0.5 + (fi/(len(chord)-1)-0.5)*0.7
                audio[s0:s1, 0] += wave_*env*amp*(1-pan)
                audio[s0:s1, 1] += wave_*env*amp*pan
        for k in range(8):  # bell arpeggio
            f = chord[(k*2) % len(chord)]*4; st = int((ci*SCENE + k*SCENE/8)*sr)
            ln = int(sr*1.4); tt = np.arange(ln)/sr
            bell = np.sin(2*np.pi*f*tt)*np.exp(-tt*3.2)*0.10 + np.sin(2*np.pi*f*2.76*tt)*np.exp(-tt*5)*0.04
            end = min(n, st+ln); pan = 0.3+0.4*((k % 2))
            audio[st:end, 0] += bell[:end-st]*(1-pan); audio[st:end, 1] += bell[:end-st]*pan
    fade = np.minimum(1, np.minimum(t/1.2, (DUR-t)/2.0))
    audio *= fade[:, None]
    audio /= max(1e-9, np.abs(audio).max()); audio *= 0.82
    pcm = (audio*32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())

def main():
    frames = int(FPS*DUR)
    wav = os.path.join(HERE, ".score.wav"); score(wav)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "21", "-preset", "veryfast",
           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart",
           os.path.join(HERE, "video.mp4")]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    prev = None
    for f in range(frames):
        tt = f/FPS; i = min(7, int(tt//SCENE)); lt = tt - i*SCENE
        img = scene(i, lt)
        if lt < 0.6 and i > 0:  # crossfade from previous shot's tail
            prev_img = scene(i-1, SCENE-0.6+lt)
            img = Image.blend(prev_img, img, lt/0.6)
        proc.stdin.write(np.asarray(img, np.uint8).tobytes())
        if f % 120 == 0: print(f"frame {f}/{frames}", flush=True)
    proc.stdin.close(); proc.wait(); os.remove(wav)
    print(os.path.join(HERE, "video.mp4"))

if __name__ == "__main__":
    main()
