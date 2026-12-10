# Genera la imagen para compartir (1200x630) y los íconos de la página de links,
# con el mismo planeta en pixel art del index.html (algoritmo portado de JavaScript).
import math, random, sys, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = sys.argv[1]
M32 = 0xFFFFFFFF

def imul(a, b):
    return ((a & M32) * (b & M32)) & M32

def h3(x, y, z):
    h = imul(x, 374761393) ^ imul(y, 668265263) ^ imul(z, 1440662683)
    h = imul(h ^ (h >> 13), 1274126177)
    h ^= h >> 16
    return (h & M32) / 4294967296

def vn(x, y, z):
    X, Y, Z = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = x - X, y - Y, z - Z
    u, v, w = fx*fx*(3-2*fx), fy*fy*(3-2*fy), fz*fz*(3-2*fz)
    l = lambda a, b, t: a + (b - a) * t
    return l(l(l(h3(X, Y, Z), h3(X+1, Y, Z), u), l(h3(X, Y+1, Z), h3(X+1, Y+1, Z), u), v),
             l(l(h3(X, Y, Z+1), h3(X+1, Y, Z+1), u), l(h3(X, Y+1, Z+1), h3(X+1, Y+1, Z+1), u), v), w)

def fbm(x, y, z, o):
    a, m, f = 0, .5, 1
    for _ in range(o):
        a += m * vn(x*f, y*f, z*f); f *= 2.03; m *= .5
    return a

MW, MH = 192, 96
def mapa(sc, off, oct):
    A = [0.0] * (MW * MH)
    for j in range(MH):
        la = (j + .5) / MH * math.pi - math.pi / 2; cl, sl = math.cos(la), math.sin(la)
        for i in range(MW):
            lg = i / MW * math.pi * 2
            A[j*MW+i] = fbm(cl*math.cos(lg)*sc + off, sl*sc + off*.7, cl*math.sin(lg)*sc - off, oct)
    lo, hi = min(A), max(A)
    return [(a - lo) / (hi - lo) for a in A]

HM, VM, CM = mapa(1.9, 11.3, 5), mapa(3.4, 37.1, 3), mapa(2.4, 73.9, 4)
hx = lambda s: (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16))
MARS = [hx(c) for c in ['#4a1a12', '#7a2e1c', '#a8452a', '#cf6a3a', '#e9a066']]
SAND, GRASS, FOREST, ROCK, SNOW = map(hx, ['#d8c47e', '#5cb85a', '#2f8a4a', '#7f7c6a', '#eef6f7'])
DEEP, SHAL, COAST, ICE, CLOUDC, CITY = map(hx, ['#0c4573', '#1f8fc2', '#33ccd7', '#e9f4f6', '#f4fafb', '#ffd36b'])
ATM, MOON, ORB_B, ORB_F = hx('#6fe2eb'), hx('#b9c3c4'), hx('#17474c'), hx('#2c8a92')
BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5]
n = math.sqrt(.55**2 + .45**2 + .7**2); L = (-.55/n, .45/n, .7/n)
SHADE = [.17, .44, .72, 1]
ct, st = math.cos(.38), math.sin(.38)

def planeta(PW, PH, CX, CY, R, T=1.0, spin=2.2, luna=None, orbita=False):
    img = Image.new('RGBA', (PW, PH), (0, 0, 0, 0)); px = img.load()
    sea = .47; gT = 1; cA = .24; atm = 1
    def orb(front):
        a = 0.0
        while a < math.pi * 2:
            if (math.sin(a) > 0) == front:
                x = round(CX + math.cos(a) * R * 1.63 - .5); y = round(CY + math.sin(a) * R * .33 - R * .13)
                if 0 <= x < PW and 0 <= y < PH and (front or px[x, y][3] == 0):
                    px[x, y] = (*(ORB_F if front else ORB_B), 255)
            a += .11
    if orbita: orb(False)
    for py in range(PH):
        for pxx in range(PW):
            dx = (pxx + .5 - CX) / R; dy = (CY - (py + .5)) / R; d2 = dx*dx + dy*dy
            b = BAYER[(py & 3) * 4 + (pxx & 3)] / 16
            if d2 > 1:
                d = math.sqrt(d2); w = (d - 1) * R
                if w < 1.8:
                    lit = max(0, (dx*L[0] + dy*L[1]) / d)
                    if (lit > .05 or b < .5 * atm) if w < .9 else ((1 - w / 1.8) * lit * atm * 1.6 > b):
                        px[pxx, py] = (*ATM, 255)
                continue
            nz = math.sqrt(1 - d2); tx = dx*ct - dy*st; ty = dx*st + dy*ct
            lat = math.asin(max(-1, min(1, ty))); lon = math.atan2(tx, nz) + spin
            i = math.floor(lon / (math.pi*2) * MW) % MW
            j = min(MH - 1, math.floor((lat + math.pi/2) / math.pi * MH)); k = j*MW + i
            h, v = HM[k], VM[k]
            lam = dx*L[0] + dy*L[1] + nz*L[2]
            lev = 0 if lam <= 0 else min(3, math.floor(lam * 3.2 + b * .9))
            water = green = False
            if h < sea:
                water = True; c = COAST if h > sea - .035 else (DEEP if h < sea - .16 else SHAL)
            elif v < gT * 1.2 - .12:
                green = True; a = (h - sea) / (1 - sea + 1e-6)
                c = SAND if a < .05 else GRASS if a < .38 else (FOREST if v < .42 else GRASS) if a < .62 else ROCK if a < .84 else SNOW
            else:
                t = min(.999, h) * 4; q = math.floor(t); c = MARS[q + 1] if t - q > .5 else MARS[q]
            if abs(lat) > 1.36 - .06 * T + (h - .5) * .1: c = ICE
            ic = math.floor((lon + spin * .35) / (math.pi*2) * MW) % MW
            if CM[j*MW + ic] > 1 - cA: c = CLOUDC
            F = SHADE[lev]; r, g, bl = c[0]*F, c[1]*F, c[2]*F
            if lev == 0: r += 4; g += 9; bl += 20
            if lev == 0 and green and v > .76 and h3(i, j, 7) > .55: r, g, bl = CITY
            if water and lev == 3 and lam > .95: r = g = bl = 236
            px[pxx, py] = (int(r), int(g), int(bl), 255)
    if orbita: orb(True)
    if luna is not None:
        mx = CX + math.cos(luna) * R * 1.63; my = CY + math.sin(luna) * R * .33 - R * .11; front = math.sin(luna) > 0; mr = R * .133
        for py in range(int(my - mr - 2), int(my + mr + 2)):
            for pxx in range(int(mx - mr - 2), int(mx + mr + 2)):
                if not (0 <= pxx < PW and 0 <= py < PH): continue
                dx = (pxx + .5 - mx) / mr; dy = (my - (py + .5)) / mr; d2 = dx*dx + dy*dy
                if d2 > 1: continue
                if not front and px[pxx, py][3] and px[pxx, py][:3] != ORB_B: continue
                lam = dx*L[0] + dy*L[1] + math.sqrt(1 - d2)*L[2]; b = BAYER[(py & 3)*4 + (pxx & 3)] / 16
                lev = 0 if lam <= 0 else min(3, math.floor(lam * 3.2 + b * .9))
                px[pxx, py] = (*(int(x * SHADE[lev] + (0 if lev else 12)) for x in MOON), 255)
    return img

# ---------- Imagen para compartir: 1200x630 ----------
W, H = 1200, 630
og = Image.new('RGB', (W, H), (5, 9, 11))
neb = Image.new('RGB', (W, H), (5, 9, 11)); d = ImageDraw.Draw(neb)
for (cx, cy, rx, ry, col) in [(140, 40, 420, 260, (9, 97, 103)), (1130, 150, 420, 300, (20, 110, 118)), (820, 600, 520, 300, (9, 80, 86)), (260, 470, 300, 200, (16, 60, 66))]:
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=col)
neb = neb.filter(ImageFilter.GaussianBlur(120))
og = Image.blend(og, neb, .55)
random.seed(7); dd = ImageDraw.Draw(og)
for _ in range(170):
    x, y = random.randrange(W), random.randrange(H); s = 3 if random.random() < .1 else 2
    col = random.choice([(255, 255, 255), (204, 242, 245), (111, 226, 235)]); a = random.uniform(.35, 1)
    dd.rectangle([x, y, x + s - 1, y + s - 1], fill=tuple(int(c * a + 6 * (1 - a)) for c in col))
pl = planeta(100, 80, 50, 40, 27, luna=.9, orbita=True).resize((600, 480), Image.NEAREST)
glow = Image.new('RGBA', (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
gd.ellipse([925 - 190, 315 - 190, 925 + 190, 315 + 190], fill=(111, 226, 235, 70))
glow = glow.filter(ImageFilter.GaussianBlur(50))
og = og.convert('RGBA'); og.alpha_composite(glow); og.alpha_composite(pl, (625, 75))
dd = ImageDraw.Draw(og)
def fuente(px_, peso):
    f = ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf', px_)
    try: f.set_variation_by_name(peso)
    except Exception: pass
    return f
fx = 80
dd.text((fx, 150), 'K E N D A L X R', font=fuente(26, 'SemiBold'), fill=(111, 226, 235))
dd.text((fx, 196), 'Daniel Lozano', font=fuente(92, 'Bold'), fill=(255, 255, 255))
hf = fuente(38, 'SemiBold'); hb = dd.textbbox((0, 0), '@kendalxr.dev', font=hf)
dd.rounded_rectangle([fx, 322, fx + hb[2] + 40, 322 + 62], radius=31, fill=(10, 34, 38), outline=(31, 120, 128), width=2)
dd.text((fx + 20, 330), '@kendalxr.dev', font=hf, fill=(111, 226, 235))
dd.text((fx, 418), 'IA en AWS · XR en Meta Quest 3', font=fuente(34, 'Regular'), fill=(179, 205, 208))
dd.text((fx, 470), 'Santa Cruz, Bolivia', font=fuente(30, 'Regular'), fill=(138, 166, 169))
dd.text((fx, 548), 'kendal-dev.github.io', font=fuente(28, 'SemiBold'), fill=(111, 226, 235))
og.convert('RGB').save(os.path.join(OUT, 'img', 'og.png'), optimize=True)

# ---------- Íconos: el planeta solo, dibujado a cada tamaño (no reescalado) ----------
def icono(n_, R_):
    return planeta(n_, n_, n_ / 2, n_ / 2, R_, spin=2.2)
ico = [icono(16, 7.2), icono(32, 14.5), icono(48, 22)]
ico[2].save(os.path.join(OUT, 'favicon.ico'), sizes=[(16, 16), (32, 32), (48, 48)], append_images=ico[:2])
ico[1].save(os.path.join(OUT, 'img', 'favicon-32.png'))
at = Image.new('RGBA', (180, 180), (5, 9, 11, 255)); p36 = icono(36, 15.5).resize((144, 144), Image.NEAREST)
at.alpha_composite(p36, (18, 18)); at.convert('RGB').save(os.path.join(OUT, 'img', 'apple-touch-icon.png'), optimize=True)
print('listo')
