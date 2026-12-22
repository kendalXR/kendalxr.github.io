# Trae las portadas de los README de los proyectos y las deja listas para la página:
#   img/portadas/*.webp  la portada completa (1280x640), la que se abre al tocar una tarjeta
#   img/arte/*.webp      solo el dibujo (704x528, sin el texto de la izquierda), el que se ve en la tarjeta
#   img/galeria/*.webp   las otras imágenes del README de Walkback
# La de Ventana de desecación se arma acá con el render de ventana3d.py; su mapa de relieve va a la galería.
#
# Uso, desde la carpeta del repo y con Pillow:  python herramientas/portadas.py .
# Las fuentes son las de Windows (Bahnschrift). En otro sistema: FUENTES=carpeta con barlow-latin-{500,600,700}-normal.woff
import io, json, math, os, random, sys, urllib.request
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = sys.argv[1] if len(sys.argv) > 1 else '.'
AQUI = os.path.dirname(os.path.abspath(__file__))
RAW = 'https://raw.githubusercontent.com/kendalXR/'
W, H = 1280, 640
# El recorte de la tarjeta (4:3). Es el mismo para todas: las animaciones de index.html usan estas coordenadas (ART).
ARTE = (576, 60, 576 + 704, 60 + 528)

def bajar(ruta):
    with urllib.request.urlopen(RAW + ruta, timeout=60) as r: return r.read()

def imagen(ruta): return Image.open(io.BytesIO(bajar(ruta))).convert('RGB')

def guardar(im, *ruta, q=86):
    destino = os.path.join(OUT, 'img', *ruta); os.makedirs(os.path.dirname(destino), exist_ok=True)
    im.save(destino, quality=q, method=6); print(f'{os.path.getsize(destino) / 1024:6.0f} KB  {destino}')

def sin_texto(im, zonas):
    # Borra el texto de cada zona siguiendo el degradado del fondo: trabaja en celdas de 8 px y las suaviza
    # (ecuación de Laplace) a partir de las celdas vecinas. El borde izquierdo queda libre: ahí también hay texto.
    im = im.copy(); C = 8
    chica = im.filter(ImageFilter.MedianFilter(5)).reduce(C); px = chica.load()
    for x0, y0, x1, y1 in zonas:
        a, b, c, d = x0 // C, y0 // C, -(-x1 // C), min(chica.height - 1, -(-y1 // C))
        g = {(i, j): list(map(float, px[i, j])) for j in range(b - 1, d + 1) for i in range(a, c + 1)}
        for j in range(b, d):
            for i in range(a, c): g[i, j] = g[c, j][:]
        for _ in range(300):
            for j in range(b, d):
                for i in range(a, c):
                    v = [g[max(a, i - 1), j], g[i + 1, j], g[i, j - 1], g[i, j + 1]]
                    g[i, j] = [sum(t[k] for t in v) / 4 for k in range(3)]
        for (i, j), v in g.items(): px[i, j] = tuple(round(t) for t in v)
        tapa = Image.new('L', im.size, 0); ImageDraw.Draw(tapa).rectangle([x0, y0, x1, y1], fill=255)
        im = Image.composite(chica.resize(im.size, Image.BICUBIC), im, tapa.filter(ImageFilter.GaussianBlur(3)))
    return im

def fuente(px, peso):
    carpeta = os.environ.get('FUENTES')
    if carpeta: return ImageFont.truetype(os.path.join(carpeta, f'barlow-latin-{ {"Regular": 500, "SemiBold": 600, "Bold": 700}[peso] }-normal.woff'), px)
    f = ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf', px); f.set_variation_by_name(peso)
    return f

# ---------- Ventana de desecación: relieve real del Norte Integrado y las 13 horas de un día medido ----------
def datos(nombre):
    s = bajar(f'ventana-desecacion-pitch/main/pitch/data/{nombre}.js').decode('utf-8')
    return json.loads(s[s.index('{'):s.rindex('}') + 1])

def relieve():
    """El relieve real del Norte Integrado, con el río Piraí, la ruta F4 y la estación."""
    R, O = datos('relieve'), datos('osm')
    S = 2                                                    # se dibuja al doble y se achica: líneas suaves
    base = Image.new('RGB', (W, H), (5, 9, 11)); d = ImageDraw.Draw(base)
    for cx, cy, rx, ry, col in [(60, 40, 460, 320, (9, 78, 84)), (980, 330, 420, 330, (22, 88, 44)), (300, 640, 460, 220, (8, 50, 56))]:
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=col)
    base = Image.blend(Image.new('RGB', (W, H), (5, 9, 11)), base.filter(ImageFilter.GaussianBlur(130)), .8)
    random.seed(11); d = ImageDraw.Draw(base)
    for _ in range(120):
        x, y = random.randrange(W), random.randrange(H); a = random.uniform(.25, .9); s = 1 if random.random() < .8 else 2
        d.rectangle([x, y, x + s - 1, y + s - 1], fill=tuple(int(c * a) for c in random.choice([(255, 255, 255), (111, 226, 235)])))
    im = base.resize((W * S, H * S), Image.BICUBIC); d = ImageDraw.Draw(im)

    # Geografía a kilómetros y cámara desde el sur, en alto. La altura va exagerada x25: la zona es casi plana.
    latC, lonC = (R['lat_n'] + R['lat_s']) / 2, (R['lon_o'] + R['lon_e']) / 2
    KX, KZ = 111.32 * math.cos(math.radians(latC)), 110.57
    giro, baja = math.radians(-24), math.radians(38)
    def punto(lat, lon, m):
        x, z, y = (lon - lonC) * KX, (lat - latC) * KZ, (m - R['min']) / 1000 * 25
        x, z = x * math.cos(giro) - z * math.sin(giro), x * math.sin(giro) + z * math.cos(giro)
        prof = 92 + z * math.cos(baja) - y * math.sin(baja); alto = z * math.sin(baja) + y * math.cos(baja)
        return ((965 + x / prof * 1010) * S, (322 - alto / prof * 1010) * S)
    def altura(lat, lon):
        i = min(R['filas'] - 1, max(0, round((lat - R['lat_n']) / (R['lat_s'] - R['lat_n']) * (R['filas'] - 1))))
        j = min(R['cols'] - 1, max(0, round((lon - R['lon_o']) / (R['lon_e'] - R['lon_o']) * (R['cols'] - 1))))
        return R['z'][i * R['cols'] + j]
    for f in range(0, R['filas'], 3):
        fila = R['z'][f * R['cols']:(f + 1) * R['cols']]; media = sum(fila) / len(fila)
        lat = R['lat_n'] + (R['lat_s'] - R['lat_n']) * f / (R['filas'] - 1); cerca = .35 + .65 * f / R['filas']
        ps = [punto(lat, R['lon_o'] + (R['lon_e'] - R['lon_o']) * c / (R['cols'] - 1), m) for c, m in enumerate(fila)]
        for c in range(len(ps) - 1):
            k = max(0, min(1, (fila[c] - media + 12) / 40)); a = cerca * (.4 + .6 * k)
            d.line([ps[c], ps[c + 1]], fill=(int(24 + 150 * k * a), int(48 + 200 * a), int(34 + 60 * a)), width=S)
    dentro = lambda p: R['lat_s'] <= p[0] <= R['lat_n'] and R['lon_o'] <= p[1] <= R['lon_e']
    def camino(ps, col, ancho):
        tramo = []
        for p in list(ps) + [None]:
            if p and dentro(p): tramo.append(punto(p[0], p[1], altura(*p[:2]) + 4)); continue
            if len(tramo) > 1: d.line(tramo, fill=col, width=ancho, joint='curve')
            tramo = []
    for r in O['rios']:
        if 'pira' in (r.get('nombre') or '').lower(): camino(r['p'], (51, 204, 215), 3 * S)
    for r in O['rutas']:
        if r.get('ref') == 'F4': camino(r['p'], (214, 232, 226), int(1.5 * S))
    e = R['estacion']; ex, ey = punto(e['lat'], e['lon'], e['elev'])
    for r, col in [(30, (74, 120, 44)), (18, (122, 190, 60))]: d.ellipse([ex - r * S, ey - r * .62 * S, ex + r * S, ey + r * .62 * S], outline=col, width=2 * S)
    d.rectangle([ex - 5 * S, ey - 5 * S, ex + 5 * S, ey + 5 * S], fill=(184, 224, 90))
    return im.resize((W, H), Image.LANCZOS)

def fondo(luces, tam=(W, H), semilla=11, estrellas=120):
    base = Image.new('RGB', tam, (5, 9, 11)); d = ImageDraw.Draw(base)
    for cx, cy, rx, ry, col in luces: d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=col)
    base = Image.blend(Image.new('RGB', tam, (5, 9, 11)), base.filter(ImageFilter.GaussianBlur(130)), .8)
    random.seed(semilla); d = ImageDraw.Draw(base)
    for _ in range(estrellas):
        x, y = random.randrange(tam[0]), random.randrange(tam[1]); a = random.uniform(.25, .9); s = 1 if random.random() < .8 else 2
        d.rectangle([x, y, x + s - 1, y + s - 1], fill=tuple(int(c * a) for c in random.choice([(255, 255, 255), (111, 226, 235)])))
    return base

def panel_horas(im, x, y):
    """Las 13 horas de trabajo de un día real: en verde, las que la estación midió como aptas."""
    dia = datos('demo')['dias']['demo']; horas = dia['horas']; ok = [h['real'] for h in horas]; a, m, dd = dia['fecha'].split('-'); d = ImageDraw.Draw(im)
    d.rounded_rectangle([x, y, x + 322, y + 106], radius=14, fill=(5, 12, 11), outline=(74, 160, 84), width=2)
    d.text((x + 18, y + 22), f'VIRU VIRU · {dd}/{m}/{a}', font=fuente(17, 'SemiBold'), fill=(143, 185, 188), anchor='lm')
    for n, v in enumerate(ok): d.rectangle([x + 18 + n * 22, y + 38, x + 34 + n * 22, y + 54], fill=(92, 224, 120) if v else (34, 58, 54))
    d.text((x + 18, y + 80), f'{sum(ok)} de {len(ok)} horas aptas', font=fuente(21, 'SemiBold'), fill=(255, 255, 255), anchor='lm')
    print('horas aptas:', [h['h'] for h in horas if h['real']])

def render(nombre, tam): return Image.open(os.path.join(AQUI, 'render', nombre + '.webp')).convert('RGBA').resize(tam, Image.LANCZOS)

def ventana():
    """La parcela en 3D. Los renders salen de herramientas/ventana3d.py (Blender) y están en herramientas/render/."""
    cian, blanco, suave = (111, 226, 235), (255, 255, 255), (179, 205, 208)
    im = fondo([(60, 40, 460, 320, (9, 78, 84)), (900, 250, 460, 300, (22, 88, 44)), (300, 640, 460, 220, (8, 50, 56))])
    r = render('ventana-portada', (W, H)); im.paste(r, (34, 0), r.split()[3])                        # corrida, para que la manga no quede cortada en el borde
    velo = Image.linear_gradient('L').rotate(-90).resize((440, H)); capa = Image.new('L', (W, H), 0); capa.paste(248, (0, 0, 220, H)); capa.paste(velo.point(lambda v: v * 248 // 255), (220, 0))
    im.paste(Image.new('RGB', (W, H), (4, 16, 14)), mask=capa); panel_horas(im, 932, 510); d = ImageDraw.Draw(im)
    x = 72
    for c in 'NATIONAL TECH HACKATHON 2026': d.text((x, 98), c, font=fuente(26, 'SemiBold'), fill=cian); x += fuente(26, 'SemiBold').getlength(c) + 5
    d.text((72, 128), 'Ventana de', font=fuente(84, 'Bold'), fill=blanco); d.text((72, 208), 'desecación', font=fuente(84, 'Bold'), fill=blanco)
    d.text((72, 316), 'La hora justa para aplicar,', font=fuente(33, 'Regular'), fill=suave); d.text((72, 360), 'con datos reales de Viru Viru.', font=fuente(33, 'Regular'), fill=suave)
    x = 72
    for t, col in [('Python', (255, 211, 107)), ('LightGBM', (111, 224, 140)), ('NASA POWER', (240, 122, 74)), ('METAR', (71, 200, 245))]:
        f = fuente(23, 'SemiBold'); an = f.getlength(t) + 32
        d.rounded_rectangle([x, 430, x + an, 474], radius=22, fill=tuple(int(5 + c * .14) for c in col), outline=tuple(int(c * .62) for c in col), width=2)
        d.text((x + 16, 452), t, font=f, fill=col, anchor='lm'); x += an + 10
    d.text((72, 562), 'github.com/kendalxr/ventana-desecacion', font=fuente(26, 'SemiBold'), fill=cian)
    d.text((72, 604), 'Modelos en Blender · Clima: estación SLVR (IEM)', font=fuente(15, 'Regular'), fill=(130, 156, 159))
    AW, AH = ARTE[2] - ARTE[0], ARTE[3] - ARTE[1]; arte = fondo([(560, 150, 420, 300, (20, 80, 42)), (60, 60, 300, 260, (8, 56, 62))], (AW, AH), 5, 60)
    r = render('ventana-tarjeta', (AW, AH)); arte.paste(r, mask=r.split()[3]); panel_horas(arte, 328, 410)
    return im, arte

PORTADAS = {   # portada y zonas con texto que quedan adentro del recorte (izq, arriba, der, abajo)
    'loto': (lambda: imagen('LOTO/main/docs/img/portada.png'), [(560, 60, 696, 530)]),
    'walkback': (lambda: imagen('kendalXR/main/assets/walkback.png'), [(560, 60, 680, 600)]),
    'silo': (lambda: imagen('silo-seguro-ieee-upb/main/docs/img/portada.png'), [(560, 60, 616, 600)]),
    'ventana': (ventana, []),
}
for nombre, (hacer, zonas) in PORTADAS.items():
    im = hacer(); im, arte = im if isinstance(im, tuple) else (im, sin_texto(im, zonas)); assert im.size == (W, H), f'{nombre}: se esperaba {W}x{H} y es {im.size}'
    guardar(im, 'portadas', nombre + '.webp')
    guardar(arte if arte.size != (W, H) else arte.crop(ARTE), 'arte', nombre + '.webp')
for nombre in ['landing-hero', 'landing-live-map', 'landing-zoom-to-gale']:
    im = imagen(f'Walkback/main/walkback-web/readme/{nombre}.jpg')
    guardar(im.resize((1280, round(im.height * 1280 / im.width)), Image.LANCZOS), 'galeria', nombre.replace('landing', 'walkback') + '.webp', q=80)
guardar(relieve(), 'galeria', 'ventana-relieve.webp', q=84)
