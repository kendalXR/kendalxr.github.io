# Los modelos 3D de «Ventana de desecación»: pulverizadora, torre meteorológica, manga de viento,
# palmeras totaí y la parcela. Todo se modela acá, en metros, y sale como 3d/ventana.glb.
#
#   python -m venv bl && bl/bin/pip install bpy==4.5.18 numpy pillow     (Python 3.11)
#   bl/bin/python herramientas/ventana3d.py --glb salida.glb             modela, hornea sombras y exporta
#   bl/bin/python herramientas/ventana3d.py --render salida.png --cam todo --tam 1600x1200 --muestras 96
#
# Después, para la web:  npx @gltf-transform/cli webp salida.glb t.glb --quality 60 --slots "*"
#                        npx @gltf-transform/cli meshopt t.glb 3d/ventana.glb
#
# Ejes de Blender: +X es el sur (hacia donde avanza la máquina), +Y el este (el fondo), Z arriba.
# Con el norte a la izquierda, el viento sur de ese día cruza la escena de derecha a izquierda.
import argparse, base64, json, math, os, random, sys, tempfile
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw

pi = math.pi
AQUI = os.path.dirname(os.path.abspath(__file__))
X0, X1, Y0, Y1 = -13.0, 13.0, -8.8, 13.2     # la parcela
CAMPO = 7.7                                   # el lote llega hasta |y| = 7.7; atrás van el camino y la estación
TORRE, MANGA = (4.6, 10.9), (9.6, 11.2)
PALMAS = [(-9.9, 11.3, 6.6, 1), (-7.1, 12.0, 5.0, 2), (-11.6, 9.9, 4.2, 3)]

# ---------------------------------------------------------------- materiales
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c]

#            color      metal rugos. extra
MAT = {
    'pintura':  ('#e9eef0', .0, .28, dict(barniz=.6)),
    'acento':   ('#27b6c2', .0, .30, dict(barniz=.6)),
    'grafito':  ('#23282b', .35, .48, {}),
    'negro':    ('#0d0f10', .0, .62, {}),
    'goma':     ('#17181a', .0, .88, {}),
    'acero':    ('#aab3b7', .9, .34, {}),
    'galva':    ('#b9c0c3', .75, .46, {}),
    'cromo':    ('#e6eaec', 1., .10, {}),
    'tanque':   ('#dfe6e2', .0, .42, {}),
    'liquido':  ('#8fbf6a', .0, .30, {}),
    'vidrio':   ('#0c1a1e', .0, .05, dict(alfa=.34)),
    'boquilla': ('#6fce4e', .0, .45, {}),
    'ambar':    ('#ffb030', .0, .30, dict(luz=('#ffa21f', 2.))),
    'faro':     ('#ffffff', .0, .20, dict(luz=('#fff1d6', 3.))),
    'pantalla': ('#0a2a30', .0, .20, dict(luz=('#5fe0ee', 1.6))),
    'rojo':     ('#d23b2c', .0, .40, dict(luz=('#ff2a18', .8))),
    'celda':    ('#0b1c3a', .3, .16, dict(barniz=1.)),
    'plastico': ('#f3f5f4', .0, .50, {}),
    'concreto': ('#8d8f8c', .0, .92, {}),
    'manga_n':  ('#f0641e', .0, .80, dict(doble=1)),
    'manga_b':  ('#f4f1ea', .0, .80, dict(doble=1)),
    'tronco':   ('#7b6a55', .0, .94, {}),
    'palma':    ('#4d7a35', .0, .62, dict(doble=1)),
    'palma_s':  ('#8a6b3e', .0, .85, dict(doble=1)),
    'hoja':     ('#5d9a3c', .0, .66, dict(doble=1)),
    'pasto':    ('#7dab45', .0, .70, dict(doble=1)),
    'rastrojo': ('#b89a68', .0, .92, dict(doble=1)),
    'corte':    ('#ffffff', .0, .95, {}),
    'zocalo':   ('#0b0d0e', .2, .38, {}),
}

def material(n):
    if n in bpy.data.materials: return bpy.data.materials[n]
    col, metal, rug, ex = MAT[n]
    m = bpy.data.materials.new(n); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']; e = b.inputs
    e['Base Color'].default_value = (*lin(col), 1)
    e['Metallic'].default_value = metal; e['Roughness'].default_value = rug
    if 'barniz' in ex: e['Coat Weight'].default_value = ex['barniz']; e['Coat Roughness'].default_value = .08
    if 'alfa' in ex: e['Alpha'].default_value = ex['alfa']; m.surface_render_method = 'BLENDED'
    if 'luz' in ex: e['Emission Color'].default_value = (*lin(ex['luz'][0]), 1); e['Emission Strength'].default_value = ex['luz'][1]
    m.use_backface_culling = 'doble' not in ex
    return m

# ---------------------------------------------------------------- formas
def R(x=0, y=0, z=0):
    return Matrix.Rotation(math.radians(z), 4, 'Z') @ Matrix.Rotation(math.radians(y), 4, 'Y') @ Matrix.Rotation(math.radians(x), 4, 'X')
EJE = {'X': R(y=90), 'Y': R(x=-90), 'Z': Matrix()}

class Pieza:
    """Una malla con nombre. Las formas se dan en coordenadas del conjunto; `origen` es su punto de giro."""
    todas = []
    def __init__(s, nombre, origen=(0, 0, 0), padre=None, angulo=38):
        s.nombre, s.origen, s.padre, s.angulo = nombre, Vector(origen), padre, angulo
        s.bm, s.mats, s.obj = bmesh.new(), [], None
    def mete(s, bm, mat, M=None):
        if mat not in s.mats: s.mats.append(mat)
        i = s.mats.index(mat)
        for f in bm.faces: f.material_index = i
        if M is not None: bm.transform(M)
        me = bpy.data.meshes.new('t'); bm.to_mesh(me); bm.free(); s.bm.from_mesh(me); bpy.data.meshes.remove(me)
        return s
    def caja(s, mat, c, t, bisel=.02, seg=2, rot=None):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bm.transform(Matrix.Diagonal((*t, 1)))
        if bisel: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bisel, min(t) * .45), segments=seg, profile=.5, affect='EDGES', clamp_overlap=True)
        return s.mete(bm, mat, Matrix.Translation(c) @ (rot or Matrix()))
    def barra(s, mat, a, b, r, lados=8, r2=None):
        a, b = Vector(a), Vector(b); d = b - a
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=lados, radius1=r, radius2=r if r2 is None else r2, depth=d.length)
        return s.mete(bm, mat, Matrix.Translation((a + b) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4())
    def torno(s, mat, perfil, c=(0, 0, 0), eje='Z', seg=32, cerrado=False, rot=None):
        """Revoluciona un perfil [(radio, altura)…] alrededor de un eje."""
        bm = bmesh.new(); an = []
        for r, z in perfil:
            if r < 1e-5: an.append([bm.verts.new((0, 0, z))])
            else: an.append([bm.verts.new((r * math.cos(2 * pi * i / seg), r * math.sin(2 * pi * i / seg), z)) for i in range(seg)])
        for A, B in zip(an, an[1:] + (an[:1] if cerrado else [])):
            for i in range(seg):
                j = (i + 1) % seg
                v = [A[i % len(A)], A[j % len(A)], B[j % len(B)], B[i % len(B)]]
                v = [q for k, q in enumerate(v) if q not in v[:k]]
                if len(v) > 2: bm.faces.new(v)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        return s.mete(bm, mat, Matrix.Translation(c) @ (rot or Matrix()) @ EJE[eje])
    def tubo(s, mat, pts, r, lados=8, curva=.0, pasos=5):
        """Un caño por varios puntos; `curva` redondea los codos. r puede ser una función de 0 a 1."""
        P = [Vector(p) for p in pts]
        if curva:
            Q = [P[0]]
            for a, b, c in zip(P, P[1:], P[2:]):
                d = min(curva, (a - b).length * .48, (c - b).length * .48); u, v = b + (a - b).normalized() * d, b + (c - b).normalized() * d
                Q += [u.lerp(b, t).lerp(b.lerp(v, t), t) for t in (k / pasos for k in range(pasos + 1))]
            P = Q + [P[-1]]
        T = [((P[min(i + 1, len(P) - 1)]) - P[max(i - 1, 0)]).normalized() for i in range(len(P))]
        n = T[0].orthogonal().normalized(); bm = bmesh.new(); an = []
        for i, (p, t) in enumerate(zip(P, T)):
            n = (n - t * n.dot(t)).normalized(); b = t.cross(n); q = r(i / (len(P) - 1)) if callable(r) else r
            an.append([bm.verts.new(p + (n * math.cos(2 * pi * k / lados) + b * math.sin(2 * pi * k / lados)) * q) for k in range(lados)])
        for A, B in zip(an, an[1:]):
            for k in range(lados): bm.faces.new((A[k], A[(k + 1) % lados], B[(k + 1) % lados], B[k]))
        bm.faces.new(an[0][::-1]); bm.faces.new(an[-1])
        return s.mete(bm, mat)
    def casco(s, mat, secs, lados=36):
        """Carrocería: secciones (x, medio_ancho, z_bajo, z_alto, exponente) unidas; exponente 2 = elipse, 8 = casi caja."""
        bm = bmesh.new(); an = []
        for x, w, a, b, n in secs:
            f = lambda c: math.copysign(abs(c) ** (2 / n), c)
            an.append([bm.verts.new((x, w * f(math.cos(2 * pi * k / lados)), (a + b) / 2 + (b - a) / 2 * f(math.sin(2 * pi * k / lados)))) for k in range(lados)])
        for A, B in zip(an, an[1:]):
            for k in range(lados): bm.faces.new((A[k], A[(k + 1) % lados], B[(k + 1) % lados], B[k]))
        bm.faces.new(an[0]); bm.faces.new(an[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        return s.mete(bm, mat)
    def lamina(s, mat, poli, y0, y1, bisel=0.):
        """Un perfil [(x, z)…] extruido a lo ancho, de y0 a y1."""
        bm = bmesh.new(); A = [bm.verts.new((x, y0, z)) for x, z in poli]; B = [bm.verts.new((x, y1, z)) for x, z in poli]; n = len(poli)
        bm.faces.new(A); bm.faces.new(B[::-1])
        for i in range(n): bm.faces.new((A[i], B[i], B[(i + 1) % n], A[(i + 1) % n]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        if bisel: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bisel, segments=2, profile=.5, affect='EDGES', clamp_overlap=True)
        return s.mete(bm, mat)
    def texto(s, mat, t, alto, M, grosor=.002):
        c = bpy.data.curves.new('t', 'FONT'); c.body = t; c.size = alto; c.align_x = 'CENTER'; c.align_y = 'CENTER'; c.resolution_u = 2; c.extrude = grosor
        o = bpy.data.objects.new('t', c); bpy.context.collection.objects.link(o); bpy.context.view_layer.update()
        me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); bm = bmesh.new(); bm.from_mesh(me)
        bpy.data.objects.remove(o); return s.mete(bm, mat, M)
    def fin(s, malla=None):
        if malla is None:
            s.bm.transform(Matrix.Translation(-s.origen))
            me = bpy.data.meshes.new(s.nombre); s.bm.to_mesh(me); s.bm.free()
            for m in s.mats: me.materials.append(material(m))
            me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
            me.set_sharp_from_angle(angle=math.radians(s.angulo))
        else: me = malla
        o = s.obj = bpy.data.objects.new(s.nombre, me); bpy.context.collection.objects.link(o)
        o.location = s.origen - (s.padre.origen if s.padre else Vector())
        if s.padre: o.parent = s.padre.obj
        if malla is None and len(me.polygons):
            w = o.modifiers.new('n', 'WEIGHTED_NORMAL'); w.keep_sharp = True; w.weight = 60
        Pieza.todas.append(s); return s

# ---------------------------------------------------------------- la pulverizadora
def rueda():
    p = Pieza('rueda_1')
    p.torno('goma', [(.50, -.165), (.56, -.20), (.70, -.225), (.82, -.215), (.885, -.19), (.905, -.10), (.91, 0), (.905, .10), (.885, .19), (.82, .215), (.70, .225), (.56, .20), (.50, .165), (.485, 0)], eje='Y', seg=56, cerrado=True)
    for lado in (-1, 1):                                     # los tacos en V
        for i in range(24):
            a = 2 * pi * (i + (.5 if lado > 0 else 0)) / 24
            M = Matrix.Rotation(a, 4, 'Y') @ Matrix.Translation((0, lado * .108, .918)) @ R(z=lado * 36)
            bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bm.transform(Matrix.Diagonal((.062, .262, .085, 1)))
            for v in bm.verts:
                if v.co.z > 0: v.co.x *= .72
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.009, segments=1, affect='EDGES')
            p.mete(bm, 'goma', M)
        for i in range(48):                                  # nervios del flanco
            a = 2 * pi * i / 48; p.barra('goma', (.60 * math.sin(a), lado * .213, .60 * math.cos(a)), (.63 * math.sin(a), lado * .220, .63 * math.cos(a)), .006, 4)
        p.torno('pintura', [(.505, lado * .168), (.515, lado * .185), (.49, lado * .188), (.465, lado * .15), (.45, lado * .06), (.40, lado * .045), (.22, lado * .075), (.19, lado * .11), (.17, lado * .115), (.0, lado * .115)], eje='Y', seg=48)
        p.torno('acento', [(.452, lado * .066), (.44, lado * .058), (.425, lado * .054)], eje='Y', seg=48)
        p.torno('grafito', [(.095, lado * .11), (.09, lado * .19), (.075, lado * .205), (0, lado * .205)], eje='Y', seg=24)
        for i in range(10):
            a = 2 * pi * i / 10; q = Vector((.142 * math.sin(a), 0, .142 * math.cos(a)))
            p.barra('acero', q + Vector((0, lado * .10, 0)), q + Vector((0, lado * .135, 0)), .015, 6)
        for i in range(8):
            a = 2 * pi * (i + .5) / 8; q = Vector((.315 * math.sin(a), 0, .315 * math.cos(a)))
            p.barra('negro', q + Vector((0, lado * .04, 0)), q + Vector((0, lado * .067, 0)), .042, 14)
    return p.fin()

def ala(nombre, padre, lado, y0, largo, ultima):
    """Un tramo del botalón: tres largueros, reticulado, caño de pulverización y picos cada 50 cm."""
    x, z = -3.72, 1.0
    p = Pieza(nombre, (x, lado * y0, z), padre)
    Y = lambda t: lado * (y0 + t)
    h0, h1 = (.52, .30) if ultima else (.62, .52)            # se afina hacia la punta
    al = lambda t: h0 + (h1 - h0) * t / largo
    n = 6; dy = largo / n
    for sx in (-.15, .15): p.barra('acento', (x + sx, Y(0), z), (x + sx * (.7 if ultima else 1), Y(largo), z), .026, 8)
    p.barra('acento', (x, Y(0), z + h0), (x, Y(largo), z + h1), .03, 8)
    for i in range(n + 1):
        t = i * dy; k = 1 - (.3 * t / largo if ultima else 0)
        p.barra('acento', (x - .15 * k, Y(t), z), (x + .15 * k, Y(t), z), .014, 6)
        for sx in (-.15, .15):
            p.barra('acento', (x + sx * k, Y(t), z), (x, Y(t), z + al(t)), .015, 6)
            if i < n: p.barra('acento', (x + sx * k, Y(t), z), (x, Y(t + dy), z + al(t + dy)), .013, 6)
    p.barra('acero', (x + .2, Y(.05), z - .06), (x + .2, Y(largo - .05), z - .06), .018, 8)
    k = 0; t = .25
    while t < largo:
        p.barra('negro', (x + .2, Y(t), z - .03), (x + .2, Y(t), z - .17), .024, 8)
        p.barra('boquilla', (x + .2, Y(t), z - .17), (x + .2, Y(t), z - .215), .03, 10, .022)
        p.caja('acero', (x + .2, Y(t), z - .05), (.06, .03, .06), .006, 1)
        t += .5
    p.caja('grafito', (x, Y(.03), z + .28), (.2, .07, .66), .012)     # la bisagra
    p.barra('acero', (x + .1, Y(0), z - .04), (x + .1, Y(0), z + .64), .03, 12)
    if ultima:
        p.tubo('goma', [(x + .02, Y(largo), z + .3), (x + .02, Y(largo + .13), z + .2), (x + .02, Y(largo + .13), z), (x + .02, Y(largo), z - .06)], .018, 6, .08)
        p.caja('rojo', (x, Y(largo + .02), z + .16), (.07, .02, .09), .006, 1)
    else:
        p.barra('grafito', (x - .12, Y(.35), z + .3), (x - .12, Y(1.35), z + .36), .034, 10)
        p.barra('cromo', (x - .12, Y(1.35), z + .36), (x - .12, Y(1.85), z + .39), .018, 10)
    return p.fin()

def maquina():
    p = Pieza('maquina')
    # chasis, puentes y patas con suspensión
    for l in (-1, 1):
        p.caja('grafito', (.05, l * .46, 1.56), (6.0, .11, .2), .02)
        for i in range(9): p.barra('acero', (-2.6 + i * .66, l * .51, 1.56), (-2.6 + i * .66, l * .53, 1.56), .02, 6)
    for x in (-2.8, -1.75, -.6, .55, 1.75, 2.85): p.caja('grafito', (x, 0, 1.54), (.14, .94, .15), .02)
    for x in (-1.75, 1.75):
        p.caja('grafito', (x, 0, 1.66), (.26, 2.04, .17), .035)
        for l in (-1, 1):
            p.caja('grafito', (x, l * .99, 1.38), (.21, .15, .72), .035)
            p.torno('grafito', [(0, -.1), (.17, -.1), (.19, -.06), (.19, .08), (.14, .12), (0, .12)], (x, l * .99, .95), 'Y', 28)
            p.torno('acero', [(.1, 0), (.1, .1)], (x, l * 1.11 if l > 0 else -1.21, .95), 'Y', 20)
            for sx in (-1, 1):
                p.barra('negro', (x + sx * .2, l * .93, 1.72), (x + sx * .2, l * .96, 1.4), .05, 14)
                p.barra('cromo', (x + sx * .2, l * .96, 1.4), (x + sx * .14, l * .99, 1.08), .028, 12)
            p.tubo('goma', [(x + .05, l * .5, 1.5), (x + .16, l * .75, 1.42), (x + .13, l * .92, 1.2), (x + .08, l * .97, 1.0)], .016, 6, .12)
            # guardabarros
            n = 12; poli = [(x + 1.06 * math.cos(a), .95 + 1.06 * math.sin(a)) for a in (math.radians(38 + 104 * i / n) for i in range(n + 1))]
            poli += [(x + 1.03 * math.cos(a), .95 + 1.03 * math.sin(a)) for a in (math.radians(142 - 104 * i / n) for i in range(n + 1))]
            p.lamina('grafito', poli, l * 1.35 - .24, l * 1.35 + .24)
            p.barra('acero', (x, l * 1.0, 1.74), (x, l * 1.3, 1.99), .02, 8)
    # tanque
    p.casco('tanque', [(-1.56, .60, 1.92, 2.78, 3), (-1.50, .80, 1.80, 2.92, 3.4), (-1.36, .92, 1.73, 3.0, 3.8), (-.4, .97, 1.70, 3.05, 4), (.50, .92, 1.73, 3.0, 3.8), (.64, .80, 1.80, 2.92, 3.4), (.70, .60, 1.92, 2.78, 3)], 48)
    for x in (-1.12, .26):                                    # flejes
        f = lambda c, n: math.copysign(abs(c) ** (2 / n), c)
        p.tubo('acero', [(x, .965 * f(math.cos(a), 4), 2.375 + .685 * f(math.sin(a), 4)) for a in (2 * pi * i / 48 for i in range(49))], .022, 6)
    p.torno('negro', [(0, .16), (.10, .16), (.21, .13), (.235, .10), (.235, .02), (.25, 0), (.25, -.05)], (-.42, 0, 3.05), 'Z', 32)
    p.barra('acero', (-.52, 0, 3.2), (-.32, 0, 3.2), .018, 8)
    p.barra('cromo', (.735, .33, 1.95), (.735, .33, 2.8), .012, 8)      # visor de nivel
    for l in (-1, 1):
        p.texto('grafito', 'KENDALXR', .225, Matrix.Translation((-.43, l * .962, 2.42)) @ R(x=90, z=0 if l < 0 else 180), .014)
        p.caja('acento', (-.43, l * .965, 2.19), (1.28, .018, .035), .004, 1)
        for i in range(6): p.caja('grafito', (.44, l * .945, 1.98 + i * .15), (.09 if i % 2 else .15, .012, .012), 0)
    # motor
    p.casco('pintura', [(-2.98, .66, 1.72, 2.52, 6), (-2.94, .70, 1.69, 2.60, 6.5), (-2.4, .74, 1.68, 2.74, 7), (-1.72, .76, 1.68, 2.80, 7), (-1.64, .74, 1.70, 2.78, 7)], 40)
    p.caja('acento', (-2.32, 0, 2.755), (1.0, .34, .03), .01, rot=R(y=-5))
    for l in (-1, 1):
        p.caja('negro', (-2.32, l * .738, 2.24), (.94, .03, .56), .012)
        for i in range(9): p.caja('grafito', (-2.32, l * .752, 2.02 + i * .056), (.88, .035, .02), .004, 1, R(x=l * 28))
    p.caja('negro', (-2.985, 0, 2.12), (.03, 1.08, .62), .012)
    for i in range(17): p.caja('grafito', (-3.0, -.48 + i * .06, 2.12), (.03, .012, .56), 0)
    p.torno('grafito', [(.0, 0), (.09, 0), (.095, .02), (.095, .62), (.075, .66), (.05, .68)], (-1.88, -.46, 2.76), 'Z', 24)
    p.tubo('cromo', [(-1.88, -.46, 3.42), (-1.88, -.46, 3.66), (-1.97, -.46, 3.80)], .045, 16, .07)
    for i in range(6): p.torno('negro', [(.098, 0), (.098, .02)], (-1.88, -.46, 2.86 + i * .08), 'Z', 24)
    p.torno('negro', [(0, 0), (.055, 0), (.055, .25), (.10, .27), (.115, .31), (.115, .37), (.09, .41), (0, .42)], (-1.9, .44, 2.76), 'Z', 24)
    # cabina
    vid = [(1.0, 1.98), (2.60, 1.98), (2.86, 2.34), (2.62, 3.27), (1.05, 3.27)]
    p.lamina('vidrio', vid, -.775, .775, .02)
    p.casco('pintura', [(.94, .74, 1.66, 2.02, 7), (1.0, .80, 1.62, 2.06, 8), (2.4, .80, 1.62, 2.06, 8), (2.72, .76, 1.56, 2.04, 6), (3.0, .66, 1.52, 1.98, 5), (3.12, .52, 1.56, 1.90, 4)], 40)
    for l in (-1, 1):
        y = l * .785
        for a, b in (((1.0, 2.0), (1.05, 3.28)), ((2.60, 2.0), (2.86, 2.34)), ((2.86, 2.34), (2.62, 3.28)), ((1.78, 2.02), (1.86, 3.28))): p.barra('grafito', (a[0], y, a[1]), (b[0], y, b[1]), .034, 10)
        p.barra('grafito', (1.0, y, 2.04), (2.6, y, 2.04), .03, 10)
        p.caja('acero', (1.94, l * .825, 2.36), (.17, .03, .035), .01)
        # espejos
        p.tubo('negro', [(2.62, l * .78, 3.12), (2.86, l * 1.05, 3.12), (2.86, l * 1.1, 2.98)], .016, 8, .08)
        p.caja('negro', (2.86, l * 1.12, 2.78), (.05, .2, .38), .024, 3); p.caja('cromo', (2.832, l * 1.12, 2.78), (.006, .165, .34), .003, 1)
        # faros y parrilla
        p.caja('grafito', (3.03, l * .43, 1.79), (.12, .26, .15), .03, 3, R(z=l * 20)); p.caja('faro', (3.085, l * .445, 1.79), (.03, .2, .085), .012, 2, R(z=l * 20))
        # baranda y plataforma
        if l < 0:
            p.caja('grafito', (.86, -1.0, 1.7), (.62, .5, .04), .01)
            for i in range(7): p.caja('acero', (.6 + i * .085, -1.0, 1.725), (.03, .46, .012), 0)
            for x in (.62, 1.1): p.barra('acero', (x, -1.22, 1.7), (x + .1, -1.36, .5), .022, 8)
            for i in range(5): p.caja('acero', (.875 + i * .015, -1.24 - i * .025, 1.52 - i * .235), (.48, .09, .025), .006, 1)
            p.tubo('acero', [(.58, -1.22, 1.7), (.58, -1.22, 2.62), (.58, -.96, 2.62)], .018, 8, .12)
            p.tubo('acero', [(1.14, -1.22, 1.7), (1.14, -1.22, 2.62), (1.14, -.9, 2.62)], .018, 8, .12)
            p.barra('acero', (.58, -1.22, 2.2), (.58, -.98, 2.2), .014, 8)
    p.barra('grafito', (2.62, -.785, 3.27), (2.62, .785, 3.27), .034, 10); p.barra('grafito', (1.05, -.785, 3.27), (1.05, .785, 3.27), .034, 10)
    for i in range(5): p.caja('negro', (3.095, 0, 1.63 + i * .055), (.05, .56 - i * .03, .022), .005, 1)
    p.tubo('negro', [(2.74, .1, 2.12), (2.83, .02, 2.42), (2.74, -.2, 2.86)], .01, 6, .1)          # limpiaparabrisas
    p.casco('pintura', [(.90, .70, 3.30, 3.42, 5), (.98, .84, 3.27, 3.46, 6), (2.55, .86, 3.27, 3.48, 6), (2.86, .80, 3.28, 3.45, 5), (2.94, .68, 3.31, 3.41, 4)], 40)
    p.caja('acento', (1.9, 0, 3.482), (1.5, .3, .02), .008)
    for y in (-.56, -.2, .2, .56): p.caja('negro', (2.93, y, 3.41), (.07, .2, .1), .02); p.caja('faro', (2.965, y, 3.41), (.02, .155, .062), .008, 1)
    p.torno('pintura', [(.13, 0), (.14, .02), (.13, .07), (.08, .115), (0, .13)], (1.55, .45, 3.47), 'Z', 28)     # antena GPS
    p.barra('negro', (1.2, -.6, 3.46), (1.12, -.6, 4.25), .009, 6, .004)
    p.torno('negro', [(.06, 0), (.065, .05), (.05, .055)], (1.25, .55, 3.46), 'Z', 20)
    # adentro
    p.caja('grafito', (1.55, 0, 2.2), (.5, .5, .14), .05, 3); p.caja('grafito', (1.32, 0, 2.58), (.14, .48, .72), .055, 3, R(y=-9)); p.caja('grafito', (1.3, 0, 3.0), (.1, .26, .2), .04, 3)
    p.barra('negro', (2.42, 0, 2.08), (2.2, 0, 2.55), .03, 10)
    p.torno('negro', [(.185 + .017 * math.cos(a), .017 * math.sin(a)) for a in (2 * pi * i / 8 for i in range(8))], (2.19, 0, 2.57), 'Z', 28, True, R(y=-28))
    p.caja('negro', (2.36, -.42, 2.62), (.04, .34, .24), .015, 2, R(z=-24, y=-10)); p.caja('pantalla', (2.337, -.413, 2.62), (.01, .3, .2), .004, 1, R(z=-24, y=-10))
    # bomba, filtros y mangueras del lado visible
    p.torno('acero', [(0, 0), (.1, 0), (.1, .22), (.07, .25), (.07, .34), (0, .34)], (-.2, -.78, 1.5), 'X', 20)
    for i in range(3):
        p.torno('acento' if i == 1 else 'negro', [(0, 0), (.055, 0), (.06, .02), (.06, .22), (.075, .235), (.075, .29), (0, .3)], (-.72 + i * .2, -.72, 1.4), 'Z', 18)
    p.tubo('goma', [(.16, -.78, 1.5), (.36, -.8, 1.48), (.42, -.6, 1.72)], .026, 8, .12)
    p.tubo('goma', [(-.9, -.6, 1.42), (-1.9, -.62, 1.4), (-2.9, -.4, 1.46), (-3.3, -.3, 1.3)], .026, 8, .2)
    p.tubo('goma', [(-.9, -.54, 1.38), (-1.9, -.56, 1.34), (-2.9, -.32, 1.4), (-3.3, -.2, 1.2)], .02, 8, .2)
    p.caja('rojo', (-2.99, -.52, 1.78), (.03, .16, .07), .008, 1); p.caja('rojo', (-2.99, .52, 1.78), (.03, .16, .07), .008, 1)
    for l in (-1, 1): p.caja('grafito', (-3.12, l * .55, 1.75), (.3, .09, 1.7), .02)     # guías del levante
    p.fin()
    w = rueda(); me = w.obj.data
    w.origen = Vector((1.75, -1.35, .955)); w.padre = p; w.obj.parent = p.obj; w.obj.location = w.origen
    for n, x, y in ((2, 1.75, 1.35), (3, -1.75, -1.35), (4, -1.75, 1.35)): Pieza(f'rueda_{n}', (x, y, .955), p).fin(me)
    b = Pieza('baliza', (1.25, .55, 3.52), p); b.torno('ambar', [(.05, 0), (.055, .02), (.05, .10), (.03, .13), (0, .135)], (1.25, .55, 3.52), 'Z', 20); b.fin()
    # levante y botalón
    v = Pieza('levante', (-3.3, 0, 1.0), p)
    x = -3.72
    for l in (-1, 1):
        v.caja('grafito', (-3.28, l * .55, 1.35), (.12, .14, .62), .02)
        for z in (1.12, 1.52): v.barra('grafito', (-3.28, l * .55, z), (x + .1, l * .55, z + .02), .038, 10)
        v.barra('negro', (-3.26, l * .3, 1.1), (-3.42, l * .3, 1.38), .04, 12); v.barra('cromo', (-3.42, l * .3, 1.38), (-3.6, l * .3, 1.6), .022, 10)
        v.caja('grafito', (x, l * .55, 1.32), (.1, .08, .72), .015)
    for z in (1.0, 1.64): v.barra('acento', (x, -1.4, z), (x, 1.4, z), .042, 10)
    for i in range(8): v.barra('acento', (x, -1.4 + i * .35, 1.0 if i % 2 else 1.64), (x, -1.05 + i * .35, 1.64 if i % 2 else 1.0), .018, 6)
    v.barra('acero', (x + .2, -1.36, .94), (x + .2, 1.36, .94), .018, 8)
    for i in range(6):
        y = -1.25 + i * .5; v.barra('negro', (x + .2, y, .97), (x + .2, y, .83), .024, 8); v.barra('boquilla', (x + .2, y, .83), (x + .2, y, .785), .03, 10, .022)
    v.fin()
    for l, c in ((-1, 'd'), (1, 'i')):
        a = ala(f'ala_{c}1', v, l, 1.4, 3.2, False); ala(f'ala_{c}2', a, l, 4.6, 2.8, True)
    return p

# ---------------------------------------------------------------- la torre
def torre():
    cx, cy = TORRE; p = Pieza('torre', (cx, cy, 0)); H = 9.6; lado = .27
    c = [Vector((cx + lado * math.cos(a), cy + lado * math.sin(a), 0)) for a in (math.radians(g) for g in (90, 210, 330))]
    z = lambda h: Vector((0, 0, h))
    p.caja('concreto', (cx, cy, .06), (1.15, 1.15, .3), .05, 3)
    for q in c:
        p.barra('galva', q + z(.2), q + z(H), .036, 10); p.torno('acero', [(.09, 0), (.09, .025), (.04, .03)], q + z(.2), 'Z', 12)
        for h in (3.3, 6.4): p.torno('acero', [(.05, -.05), (.06, -.045), (.06, .045), (.05, .05)], q + z(h), 'Z', 12)     # uniones de tramo
    n = 20; dz = (H - .35) / n
    for i in range(n + 1):
        h = .35 + i * dz
        for a, b in ((0, 1), (1, 2), (2, 0)):
            p.barra('galva', c[a] + z(h), c[b] + z(h), .014, 6)
            if i < n: p.barra('galva', c[a if i % 2 else b] + z(h), c[b if i % 2 else a] + z(h + dz), .013, 6)
    for g in (90, 210, 330):                                 # vientos (riendas) con tensor y anclaje
        a = math.radians(g + 30); d = Vector((math.cos(a), math.sin(a), 0)); an = Vector((cx, cy, 0)) + d * 1.95
        for h in (4.9, 8.6):
            t0 = Vector((cx, cy, h)) + d * .2; p.barra('acero', t0, an + z(.16), .0095, 5); u = (t0 - an).normalized()
            p.barra('acero', an + z(.16) + u * .28, an + z(.16) + u * .52, .024, 8)
        p.caja('concreto', an + z(.03), (.34, .34, .2), .03); p.torno('acero', [(.05 + .014 * math.cos(b), .014 * math.sin(b)) for b in (2 * pi * i / 6 for i in range(6))], an + z(.17), 'Y', 14, True)
    # travesaño de arriba y pararrayos
    p.barra('galva', (cx - 1.0, cy, H - .12), (cx + 1.0, cy, H - .12), .032, 10)
    p.barra('acero', (cx, cy, H - .2), (cx, cy, H + .95), .016, 8, .004)
    for l in (-1, 1): p.barra('galva', (cx + l * .2, cy, H - .55), (cx + l * .8, cy, H - .13), .014, 6); p.barra('negro', (cx + l * .98, cy, H - .12), (cx + l * .98, cy, H + .13), .032, 12)
    p.torno('rojo', [(.055, 0), (.06, .02), (.05, .11), (0, .14)], (cx, cy + .0, H + .02), 'Z', 18)
    # abrigo de temperatura y humedad a 2 m
    ax = cx - 1.05; p.barra('galva', (cx - .2, cy - .1, 2.2), (ax, cy - .1, 2.2), .024, 8); p.barra('galva', (cx - .2, cy - .1, 1.85), (ax + .3, cy - .1, 2.18), .013, 6)
    for i in range(9): p.torno('plastico', [(.0, .035), (.10, .035), (.175, .0), (.18, -.006), (.10, .022), (0, .022)], (ax, cy - .1, 2.24 + i * .058), 'Z', 28)
    p.torno('plastico', [(0, .06), (.08, .055), (.18, .01), (.185, -.005), (0, 0)], (ax, cy - .1, 2.24 + 9 * .058), 'Z', 28); p.barra('negro', (ax, cy - .1, 2.12), (ax, cy - .1, 2.72), .05, 12)
    # gabinete del registrador
    gx, gy = cx - .0, cy - .38
    p.caja('plastico', (gx, gy, 1.28), (.52, .24, .66), .03, 3); p.caja('galva', (gx, gy - .125, 1.28), (.46, .015, .6), .006, 1)
    p.caja('negro', (gx + .19, gy - .14, 1.28), (.035, .025, .1), .008); p.caja('pantalla', (gx - .06, gy - .136, 1.42), (.2, .008, .1), .003, 1)
    p.texto('grafito', 'SLVR', .12, Matrix.Translation((gx - .06, gy - .134, 1.2)) @ R(x=90))
    for i in range(3): p.tubo('goma', [(gx - .14 + i * .14, gy + .02, .97), (gx - .14 + i * .14, gy + .02, .82), (gx, cy - .12, .6), (gx, cy, .22)], .012, 6, .1)
    p.tubo('goma', [(cx + .06, cy - .16, 1.5), (cx + .08, cy - .14, 5), (cx + .08, cy - .13, H - .2)], .012, 5)
    # panel solar
    M = Matrix.Translation((cx + .62, cy - .22, 3.0)) @ R(z=-18) @ R(x=38)
    q = Pieza('_', (0, 0, 0)); q.caja('acero', (0, 0, 0), (.98, .66, .04), .008, 1); q.caja('celda', (0, 0, .018), (.92, .60, .014), .002, 1)
    for i in range(1, 6): q.caja('acero', (-.46 + i * .1533, 0, .0262), (.006, .6, .003), 0)
    for i in range(1, 4): q.caja('acero', (0, -.3 + i * .15, .0262), (.92, .004, .003), 0)
    base = len(p.mats)
    for m in q.mats:
        if m not in p.mats: p.mats.append(m)
    for f in q.bm.faces: f.material_index = p.mats.index(q.mats[f.material_index])
    q.bm.transform(M); me = bpy.data.meshes.new('t'); q.bm.to_mesh(me); p.bm.from_mesh(me); q.bm.free()
    p.barra('galva', (cx + .15, cy - .05, 2.85), (cx + .6, cy - .2, 2.97), .024, 8); p.barra('galva', (cx + .15, cy - .05, 2.5), (cx + .6, cy - .18, 2.93), .014, 6)
    # pluviómetro en su poste
    rx, ry = cx - 1.9, cy - .5
    p.barra('galva', (rx, ry, 0), (rx, ry, 1.0), .032, 12)
    p.torno('plastico', [(.03, 0), (.115, .02), (.12, .05), (.12, .36), (.128, .37), (.128, .40), (.112, .40), (.105, .36), (.02, .27), (0, .27)], (rx, ry, 1.0), 'Z', 32)
    p.fin()
    a = Pieza('anemometro', (cx - .98, cy, H + .13), p); o = a.origen
    a.torno('negro', [(.03, 0), (.045, .02), (.045, .07), (.025, .11), (0, .115)], o, 'Z', 18)
    for i in range(3):
        g = 2 * pi * i / 3; d = Vector((math.cos(g), math.sin(g), 0)); a.barra('acero', o + z(.06), o + z(.06) + d * .27, .010, 8)
        t = Vector((-math.sin(g), math.cos(g), 0)); M = Matrix.Translation(o + z(.06) + d * .34) @ t.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        bm = bmesh.new(); r = .095; an = []
        for e, rr in ((1, r), (-1, r * .9)):                  # la copita: media esfera con espesor
            for k in range(6): b = (k if e > 0 else 5 - k) / 5 * pi / 2; an.append((rr * math.cos(b) if (k < 5 if e > 0 else k > 0) else 0, rr * math.sin(b)))
        bm.free(); q = Pieza('_'); q.torno('negro', an, seg=20); q.bm.transform(M)
        me = bpy.data.meshes.new('t'); q.bm.to_mesh(me); q.bm.free(); bm = bmesh.new(); bm.from_mesh(me); a.mete(bm, 'negro')
    a.fin()
    w = Pieza('veleta', (cx + .98, cy, H + .13), p); o = w.origen          # sin girar, la flecha mira a +X (el sur)
    w.torno('negro', [(.03, 0), (.045, .02), (.045, .09), (.02, .13), (0, .135)], o, 'Z', 18)
    w.barra('negro', o + Vector((-.42, 0, .08)), o + Vector((.36, 0, .08)), .014, 8); w.barra('acento', o + Vector((.34, 0, .08)), o + Vector((.52, 0, .08)), .045, 14, .004)
    w.lamina('acento', [(o.x - .30, o.z + .08), (o.x - .40, o.z + .27), (o.x - .62, o.z + .27), (o.x - .56, o.z + .08), (o.x - .62, o.z - .08), (o.x - .40, o.z - .08)], o.y - .007, o.y + .007)
    w.fin()

def manga():
    cx, cy = MANGA; p = Pieza('mastil', (cx, cy, 0)); H = 5.4
    p.torno('concreto', [(0, 0), (.26, 0), (.26, .14), (.22, .18), (0, .18)], (cx, cy, 0), 'Z', 24)
    p.barra('galva', (cx, cy, .1), (cx, cy, H), .06, 14, .038); p.torno('acero', [(.05, 0), (.06, .04), (0, .1)], (cx, cy, H), 'Z', 14); p.fin()
    g = Pieza('giro', (cx, cy, H - .22), p); a = g.origen; r0 = .36   # sin girar, la manga sale hacia -X (el norte)
    aro = lambda x, r: [(x, a.y + r * math.cos(b), a.z + r * math.sin(b)) for b in (2 * pi * i / 28 for i in range(29))]
    g.tubo('acero', aro(a.x - .16, r0), .015, 6); g.tubo('acero', aro(a.x - .42, r0 * .97), .012, 6); g.torno('acero', [(.07, -.12), (.07, .12)], a, 'Z', 14)
    for b in (0, pi / 2, pi, 3 * pi / 2): g.barra('acero', a, (a.x - .16, a.y + r0 * math.cos(b), a.z + r0 * math.sin(b)), .01, 6)
    g.fin(); padre = g; L = .52; n = 5
    for k in range(n):                                        # cinco paños; cada uno se levanta con 3 nudos más de viento
        o = Vector((a.x - .16 - k * L, a.y, a.z)); s = Pieza(f'manga_{k + 1}', o, padre); m = 'manga_b' if k % 2 else 'manga_n'
        r = lambda t: r0 - .19 * t / (n * L)
        filas = 5; s.torno(m, [(r(k * L + L * i / filas) * (1 + .012 * math.sin(i * 2.4)), L * 1.04 * i / filas) for i in range(filas + 1)], o, 'X', 28, rot=R(z=180))
        s.fin(); padre = s

# ---------------------------------------------------------------- plantas
def hojita(bm, base, rumbo, largo, ancho, sube, cae, seg=4, pliegue=.25):
    """Una hoja curva con la nervadura hundida."""
    d = Vector((math.cos(rumbo), math.sin(rumbo), 0)); l = Vector((-d.y, d.x, 0)); fila = []
    for i in range(seg + 1):
        t = i / seg; c = Vector(base) + d * largo * t * (1 - .15 * t) + Vector((0, 0, sube * t - cae * t * t)); w = ancho * math.sin(pi * min(1, .12 + .88 * t)) ** .8 * .5 if t < 1 else 0
        z = Vector((0, 0, w * pliegue * 2))
        fila.append((bm.verts.new(c - l * w + z), bm.verts.new(c), bm.verts.new(c + l * w + z)) if w > 1e-4 else (bm.verts.new(c),) * 3)
    for A, B in zip(fila, fila[1:]):
        for k in (0, 1):
            v = [A[k], A[k + 1], B[k + 1], B[k]]; v = [q for i, q in enumerate(v) if q not in v[:i]]
            if len(v) > 2: bm.faces.new(v)

def plantas():
    rnd = random.Random(5)
    p = Pieza('planta_1', angulo=80); bm = bmesh.new()       # hoja ancha en roseta
    for i in range(10):
        a = i * 2.4 + rnd.uniform(-.2, .2); f = 1 - i * .05; hojita(bm, (0, 0, .02 + i * .012), a, .30 * f, .13 * f, .16 + i * .025, .12 * f)
    p.mete(bm, 'hoja').fin()
    p = Pieza('planta_2', angulo=80); bm = bmesh.new()       # mata de pasto
    for i in range(16):
        a = rnd.uniform(0, 2 * pi); L = rnd.uniform(.16, .34); hojita(bm, (.03 * math.cos(a), .03 * math.sin(a), 0), a, L * .7, .024, L * 1.5, L * .75, 3, .1)
    p.mete(bm, 'pasto').fin()
    p = Pieza('planta_3', angulo=80); p.barra('hoja', (0, 0, 0), (.02, .01, .46), .012, 5, .006); bm = bmesh.new()   # yuyo alto
    for i in range(11): h = .09 + i * .036; hojita(bm, (.02 * h / .46, 0, h), i * 2.4, .20 - i * .009, .085 - i * .003, .10, .10, 3)
    p.mete(bm, 'hoja').fin()
    p = Pieza('planta_4', angulo=60)                          # rastrojo de la cosecha anterior
    for i in range(5): a = rnd.uniform(0, 6.3); d = rnd.uniform(.0, .1); q = Vector((d * math.cos(a), d * math.sin(a), 0)); p.barra('rastrojo', q, q + Vector((rnd.uniform(-.07, .07), rnd.uniform(-.07, .07), rnd.uniform(.1, .24))), .011, 5, .009)
    for i in range(4): a = rnd.uniform(0, 6.3); q = Vector((rnd.uniform(-.2, .2), rnd.uniform(-.2, .2), .02)); d = Vector((math.cos(a), math.sin(a), rnd.uniform(0, .12))) * rnd.uniform(.14, .26); p.barra('rastrojo', q, q + d, .009, 4)
    p.fin()

def palma(n, x, y, alto, semilla):
    """Totaí (Acrocomia aculeata): la palmera que queda en pie en los lotes del norte cruceño."""
    rnd = random.Random(semilla); p = Pieza(f'palma_{n}', (x, y, 0), angulo=60); lx, ly = rnd.uniform(-.5, .5), rnd.uniform(-.3, .3)
    eje = lambda t: Vector((x + lx * t * t, y + ly * t * t, alto * t)); N = int(alto * 9)
    p.tubo('tronco', [eje(i / N) for i in range(N + 1)], lambda t: (.17 + .055 * math.sin(pi * min(1, t * 1.25)) - .07 * t) * (1.07 if round(t * N) % 2 else .97) + .10 * max(0, .06 - t) / .06, 12)
    c = eje(1); hoja, seca = bmesh.new(), bmesh.new()
    for i in range(27):
        viva = i < 21; a = i * 2.39996 + rnd.uniform(-.15, .15); k = i / 20 if viva else 1; L = rnd.uniform(1.75, 2.1) * (1 if viva else .8)
        el = math.radians(76 - 78 * k) if viva else math.radians(-52); d = Vector((math.cos(a), math.sin(a), 0)); lat = Vector((-d.y, d.x, 0)); ejeh = []
        for j in range(12): t = j / 11; ang = el - (1.15 if viva else .5) * t * t; ejeh.append((ejeh[-1] + (d * math.cos(ang) + Vector((0, 0, math.sin(ang)))) * L / 11) if j else Vector(c))
        p.tubo('palma' if viva else 'palma_s', ejeh, lambda t: .026 * (1 - .8 * t), 5)
        bm = hoja if viva else seca; m = 30
        for j in range(3, m):
            t = j / m; q = t * 11; b = ejeh[int(q)].lerp(ejeh[min(11, int(q) + 1)], q % 1); tg = (ejeh[min(11, int(q) + 1)] - ejeh[int(q)]).normalized(); lh = .60 * math.sin(pi * (.12 + .82 * t)) ** .7 * (1 if viva else .7)
            for l in (-1, 1):
                up = lat.cross(tg) * -1; di = (lat * l * .82 + tg * .55 + up * rnd.uniform(-.05, .3)).normalized(); w = tg * .024; m1 = b + di * lh * .55; fin = b + di * lh - Vector((0, 0, .20 * lh * (1.4 if viva else 2)))
                v = [bm.verts.new(z) for z in (b - w * .5, b + w * .5, m1 + w, m1 - w, fin)]; bm.faces.new((v[0], v[1], v[2], v[3])); bm.faces.new((v[3], v[2], v[4]))
    p.mete(hoja, 'palma'); p.mete(seca, 'palma_s')
    for i in range(3):                                        # racimos
        a = rnd.uniform(0, 6.3); b = c + Vector((math.cos(a) * .3, math.sin(a) * .3, -.32))
        for j in range(14): q = b + Vector((rnd.gauss(0, .08), rnd.gauss(0, .08), rnd.gauss(0, .13))); p.torno('palma_s', [(0, -.035), (.03, -.015), (.03, .015), (0, .035)], q, 'Z', 6)
    p.fin()

# ---------------------------------------------------------------- el suelo
def ruido(n, potencia, sem, ex=1., ey=1.):
    """Ruido fractal que se repite sin costura."""
    g = np.random.default_rng(sem); f = np.fft.fftfreq(n) * n; fx, fy = np.meshgrid(f * ex, f * ey); k = np.hypot(fx, fy); k[0, 0] = 1
    a = np.fft.ifft2(np.fft.fft2(g.standard_normal((n, n))) * k ** -potencia).real; a -= a.mean(); return a / a.std()

def texturas(dir_, n=1024):
    """Tierra con rastrojo en surcos: 4 m de lado, sin costura. Color y relieve."""
    g = random.Random(3); y = np.arange(n) / n
    alto = ruido(n, 1.5, 1) * .5 + ruido(n, .9, 2) * .35 + np.cos(2 * pi * y * 8)[:, None] * .9
    terr = ruido(n, .55, 4); alto += np.clip(terr, .2, 2.4) * .45
    t = np.clip(.5 + alto * .14 + ruido(n, 1.9, 7) * .10, 0, 1)[..., None]
    col = np.array([92, 66, 48]) * (1 - t) + np.array([176, 138, 104]) * t
    paja, hp = Image.new('RGBA', (n, n)), Image.new('L', (n, n)); dp, dh = ImageDraw.Draw(paja), ImageDraw.Draw(hp)
    for _ in range(1500):
        x0, y0, a, L = g.random() * n, g.random() * n, g.gauss(0, .9), g.uniform(12, 64); c = g.choice([(214, 186, 132), (190, 160, 108), (226, 204, 156), (160, 128, 84)]); w = g.choice([2, 2, 3, 4])
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                q = (x0 + ox, y0 + oy, x0 + ox + L * math.cos(a), y0 + oy + L * math.sin(a)); dp.line(q, (*c, 235), w); dh.line(q, 255, w)
    pj = np.asarray(paja).astype(float); m = pj[..., 3:] / 255; col = col * (1 - m) + pj[..., :3] * m; alto += np.asarray(hp) / 255 * .8
    Image.fromarray(np.clip(col, 0, 255).astype('uint8')).save(f'{dir_}/suelo.png')
    dx, dy = (np.roll(alto, -1, 1) - np.roll(alto, 1, 1)), (np.roll(alto, -1, 0) - np.roll(alto, 1, 0)); v = np.dstack([-dx * .55, dy * .55, np.ones_like(dx)]); v /= np.linalg.norm(v, axis=2, keepdims=True)
    Image.fromarray(((v * .5 + .5) * 255).round().astype('uint8')).save(f'{dir_}/relieve.png')

def altura(x, y):
    """Relieve suave; el camino hundido y la estación pareja."""
    h = .10 * math.sin(x * .33 + 1) * math.cos(y * .29) + .05 * math.sin(x * .9 + y * .6)
    s = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(min(1, max(0, (v - a) / (b - a))))
    cam = s(7.7, 8.0, y) * (1 - s(9.3, 9.6, y)); huella = sum(math.exp(-((y - c) / .16) ** 2) for c in (8.25, 9.05))
    return h * (1 - .75 * s(6.8, 8.2, y)) - .05 * cam - .055 * huella * cam

def suelo(dir_):
    texturas(dir_)
    m = bpy.data.materials.new('suelo'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = .94
    im, nm = (nt.nodes.new('ShaderNodeTexImage') for _ in range(2)); im.image = bpy.data.images.load(f'{dir_}/suelo.png'); nm.image = bpy.data.images.load(f'{dir_}/relieve.png'); nm.image.colorspace_settings.name = 'Non-Color'
    na = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(nm.outputs[0], na.inputs['Color']); nt.links.new(na.outputs[0], b.inputs['Normal'])
    vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'ao'; mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1
    nt.links.new(im.outputs[0], mx.inputs[6]); nt.links.new(vc.outputs[0], mx.inputs[7]); nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    nx, ny = 104, 100; bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap'); ch = .5
    def borde(x, y):                                          # esquinas redondeadas
        r = 1.1; cx, cy = min(max(x, X0 + r), X1 - r), min(max(y, Y0 + r), Y1 - r); d = math.hypot(x - cx, y - cy)
        return (x, y) if d <= r else (cx + (x - cx) * r / d, cy + (y - cy) * r / d)
    G = [[None] * (ny + 1) for _ in range(nx + 1)]
    for i in range(nx + 1):
        for j in range(ny + 1): x, y = borde(X0 + (X1 - X0) * i / nx, Y0 + (Y1 - Y0) * j / ny); G[i][j] = bm.verts.new((x, y, altura(x, y)))
    for i in range(nx):
        for j in range(ny):
            f = bm.faces.new((G[i][j], G[i + 1][j], G[i + 1][j + 1], G[i][j + 1])); f.smooth = True
            for l in f.loops: l[uv].uv = (l.vert.co.x / 4, l.vert.co.y / 4)
    me = bpy.data.meshes.new('suelo'); bm.to_mesh(me); bm.free(); me.materials.append(m)
    o = bpy.data.objects.new('suelo', me); bpy.context.collection.objects.link(o)
    ca = me.color_attributes.new('ao', 'BYTE_COLOR', 'POINT'); me.color_attributes.active_color = ca; r = random.Random(9)
    for v in me.vertices:
        x, y, _ = v.co; w = .5 + .5 * math.sin(x * .55 + 1.7 * math.sin(y * .4)) * math.sin(y * .47 + x * .13)
        c = Vector((.62, .56, .50)) * (.78 + .3 * w)
        if 7.85 < y < 9.45: c = Vector((1.0, .90, .78)) * (.80 + .14 * r.random()) * (.86 if min(abs(y - 8.25), abs(y - 9.05)) < .2 else 1)
        if y > 9.45: c = Vector((.66, .68, .52)) * (.8 + .25 * w)
        d = math.hypot(x - TORRE[0], y - TORRE[1])
        if d < 1.5: c = c.lerp(Vector((.92, .9, .86)), min(1, (1.5 - d) * 2.2))
        ca.data[v.index].color_srgb = (*[min(1, q) for q in c], 1)
    # el corte: capas del suelo con piedras, y el zócalo
    per = []
    n = 300; bordes = [(X0 + (X1 - X0) * i / 104, Y0) for i in range(104)] + [(X1, Y0 + (Y1 - Y0) * j / 100) for j in range(100)] + [(X1 - (X1 - X0) * i / 104, Y1) for i in range(104)] + [(X0, Y1 - (Y1 - Y0) * j / 100) for j in range(100)]
    per = [borde(*b_) for b_ in bordes]; N = len(per); bm = bmesh.new(); capas = [0, .10, .27, .30, .52, .55, .84, .87, 1.14, 1.17, 1.5]; W = []
    k1 = ruido(256, 1.2, 12); fil = []
    for k, dz in enumerate(capas):                            # los dos bordes de cada junta ondulan juntos
        fil.append([]); g_ = k // 2
        for i, (x, y) in enumerate(per):
            onda = 0 if k in (0, len(capas) - 1) else min(1, dz * 3) * (.07 * math.sin(i * .11 + g_) + .035 * math.sin(i * .31 + 2 * g_)); hun = .0 if k in (0, len(capas) - 1) else .035 * k1[(g_ * 23) % 256][(i * 2) % 256]
            c = Vector((x, y, 0)); d = (c - Vector((0, 2.2, 0))).normalized(); q = c - d * max(0, hun); fil[-1].append(bm.verts.new((q.x, q.y, altura(x, y) * (1 - dz / 1.5) - dz + onda)))
    for A, B in zip(fil, fil[1:]):
        for i in range(N): bm.faces.new((A[i], B[i], B[(i + 1) % N], A[(i + 1) % N]))
    me = bpy.data.meshes.new('corte'); bm.to_mesh(me); bm.free(); me.materials.append(material('corte')); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    o2 = bpy.data.objects.new('corte', me); bpy.context.collection.objects.link(o2); ca = me.color_attributes.new('ao', 'BYTE_COLOR', 'POINT'); me.color_attributes.active_color = ca
    TC = ['#4a3829', '#35271c', '#3b2b1f', '#5d412c', '#654731', '#7a5238', '#80583d', '#8f6f50', '#94775a', '#6f5c48', '#54473a']
    for v in me.vertices: k, i = divmod(v.index, N); c = Vector(lin(TC[k])) * (.86 + .22 * float(np.clip(k1[(k * 41 + 7) % 256][i * 3 % 256] * .5 + .5, 0, 1))); ca.data[v.index].color = (*c, 1)
    mt = material('corte'); nt = mt.node_tree; vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'ao'; nt.links.new(vc.outputs[0], nt.nodes['Principled BSDF'].inputs['Base Color'])
    z = Pieza('zocalo'); bm = bmesh.new(); vs = [bm.verts.new((x * 1.012, 2.2 + (y - 2.2) * 1.012, -1.49)) for x, y in per]; f = bm.faces.new(vs); e = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in e['geom']:
        if isinstance(v, bmesh.types.BMVert): v.co.z -= .42
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); z.mete(bm, 'zocalo')
    z.texto('acero', 'VIRU VIRU  ·  15/06/2026', .24, Matrix.Translation((-8.9, 2.2 - 11 * 1.012 - .004, -1.70)) @ R(x=90)); z.fin()
    rp = Pieza('piedras', angulo=50); g = random.Random(21)
    for _ in range(70):
        x, y = per[g.randrange(N)]; d = Vector((x, y - 2.2, 0)).normalized(); s = g.uniform(.04, .13); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=s)
        for v in bm.verts: v.co *= g.uniform(.75, 1.2)
        rp.mete(bm, 'concreto', Matrix.Translation((x - d.x * s * .5, y - d.y * s * .5, -g.uniform(.45, 1.35))) @ R(g.uniform(0, 90), g.uniform(0, 90), 0))
    rp.fin(); return o

def siembra():
    """Dónde va cada planta: (tipo, x, y, giro, tamaño). La web usa la misma lista, guardada en el .glb."""
    r = random.Random(17); L = []
    def libre(x, y): return X0 + .3 < x < X1 - .3 and Y0 + .3 < y < Y1 - .3 and not (abs(x - X0) + abs(y - Y0) < 1 or abs(x - X1) + abs(y - Y0) < 1)
    while len(L) < 2700:                                      # el lote: malezas en manchones, entre el rastrojo en hilera
        x, y = r.uniform(X0, X1), r.uniform(Y0, CAMPO); d = .5 + .5 * math.sin(x * .7 + 2 * math.sin(y * .5)) * math.cos(y * .8 + x * .2)
        if not libre(x, y): continue
        if r.random() < .27: L.append((4, x, round(y * 2) / 2 + r.gauss(0, .05), r.uniform(0, 6.283), r.uniform(.8, 1.35)))
        elif r.random() < .25 + .75 * d: L.append((r.choice([1, 1, 2, 2, 2, 3]), x, y, r.uniform(0, 6.283), r.uniform(.7, 1.35)))
    m = 0
    while m < 620:                                            # el borde de la estación: pasto bajo
        x, y = r.uniform(X0, X1), r.uniform(9.5, Y1)
        if not libre(x, y) or math.hypot(x - TORRE[0], y - TORRE[1]) < .95: continue
        L.append((2, x, y, r.uniform(0, 6.283), r.uniform(.55, 1.05))); m += 1
    return L

# ---------------------------------------------------------------- armar, hornear, exportar, renderizar
def aplicar():
    """Deja las mallas con sus modificadores ya aplicados."""
    dg = bpy.context.evaluated_depsgraph_get(); hechas = {}
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.modifiers:
            if o.data.name not in hechas: hechas[o.data.name] = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.data.name in hechas: n = o.data.name; o.modifiers.clear(); o.data = hechas[n]

def hornear(muestras=24):
    """Sombras de contacto en los vértices (oclusión ambiental), pieza por pieza."""
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = muestras; sc.cycles.use_denoising = False; sc.world.light_settings.distance = .9
    vistos = set(); quietas = ('suelo', 'corte', 'zocalo', 'piedras')
    for o in bpy.data.objects:
        if o.type != 'MESH' or o.name in quietas or o.data.name in vistos: continue
        vistos.add(o.data.name); me = o.data; a = me.color_attributes.new('ao', 'BYTE_COLOR', 'POINT'); me.color_attributes.active_color = a
        solo = o.name.startswith(('rueda', 'planta', 'anemo', 'veleta', 'manga', 'baliza'))
        for q in bpy.data.objects: q.hide_render = (q is not o) if solo else q.name in quietas or q.name.startswith('planta')
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.object.bake(type='AO', target='VERTEX_COLORS')
        n = len(me.vertices); v = np.empty(n * 4, 'f'); a.data.foreach_get('color', v); v = v.reshape(-1, 4); g = np.clip(v[:, :1], 0, 1); piso = .34 if not solo else .5
        v[:, :3] = piso + (1 - piso) * g ** 1.15; v[:, 3] = 1; a.data.foreach_set('color', v.ravel())
    for q in bpy.data.objects: q.hide_render = False

def sembrar(L, seco=None):
    """Para el render: copias enlazadas de cada planta. `seco` = x hasta donde ya pasó la máquina."""
    base = {k: bpy.data.objects[f'planta_{k}'] for k in (1, 2, 3, 4)}; secas = {}
    for k, o in base.items():
        me = o.data.copy(); secas[k] = me
        for i, m in enumerate(me.materials):
            if m.name != 'rastrojo': q = m.copy(); q.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*lin('#b58f3f'), 1); me.materials[i] = q
    for t, x, y, g, s in L:
        o = bpy.data.objects.new('mata', secas[t] if seco is not None and x < seco and abs(y) < 7.4 else base[t].data); bpy.context.collection.objects.link(o)
        o.location = (x, y, altura(x, y) - .01); o.rotation_euler[2] = g; o.scale = (s, s, s)
    for o in base.values(): o.hide_render = True

def abanicos(xm):
    """Los chorros, para el render: un abanico translúcido debajo de cada pico."""
    m = bpy.data.materials.new('chorro'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new
    s, tr, em, mx, uv, sp, no, ma = N('ShaderNodeOutputMaterial'), N('ShaderNodeBsdfTransparent'), N('ShaderNodeBsdfTranslucent'), N('ShaderNodeMixShader'), N('ShaderNodeUVMap'), N('ShaderNodeSeparateXYZ'), N('ShaderNodeTexNoise'), N('ShaderNodeMath')
    em.inputs[0].default_value = (.85, .97, 1, 1); no.inputs['Scale'].default_value = 26; ma.operation = 'MULTIPLY'; ma2 = N('ShaderNodeMath'); ma2.operation = 'MULTIPLY'; ma2.inputs[1].default_value = .85
    nt.links.new(uv.outputs[0], sp.inputs[0]); nt.links.new(uv.outputs[0], no.inputs['Vector']); nt.links.new(sp.outputs[1], ma.inputs[0]); nt.links.new(no.outputs[0], ma.inputs[1]); nt.links.new(ma.outputs[0], ma2.inputs[0]); nt.links.new(ma2.outputs[0], mx.inputs[0]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], s.inputs[0])
    bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap'); y = -7.15
    while y < 7.3:
        for k in range(3):
            x = xm - 3.52 - .05 * k; v = [bm.verts.new(q) for q in ((x, y, .785), (x - .32 - .1 * k, y - .42, .04), (x - .32 - .1 * k, y + .42, .04))]; f = bm.faces.new(v)
            for l, q in zip(f.loops, ((.5 + y, 1), (y, .12), (1 + y, .12))): l[uv].uv = q
        y += .5
    me = bpy.data.meshes.new('chorro'); bm.to_mesh(me); bm.free(); me.materials.append(m); bpy.context.collection.objects.link(bpy.data.objects.new('chorro', me))

CAMARAS = {  # posición, hacia dónde mira, lente
    'todo':    ((-17, -31, 15.5), (.2, 1.6, 1.9), 50),
    'maquina': ((8.5, -9.5, 4.4), (-.6, -.2, 1.6), 42),
    'cabina':  ((6.2, -5.4, 3.5), (1.3, -.2, 2.0), 45),
    'atras':   ((-10.5, -7.5, 4.2), (-2.6, -.4, 1.4), 45),
    'torre':   ((-1.2, 3.2, 5.6), (4.6, 10.9, 4.7), 32),
    'arriba':  ((1.9, 7.6, 10.6), (4.6, 10.9, 9.5), 60),
    'palmas':  ((-4, 1, 5), (-9.4, 11.2, 4), 40),
}

def renderizar(a):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = a.muestras; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6; sc.cycles.transparent_max_bounces = 24
    sc.render.threads_mode = 'AUTO'; w, h = map(int, a.tam.split('x')); sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = a.expo; sc.render.film_transparent = True
    p, t, lente = CAMARAS[a.cam]; xm = bpy.data.objects['maquina'].location.x
    if a.cam in ('maquina', 'cabina', 'atras'): p, t = (p[0] + xm, *p[1:]), (t[0] + xm, *t[1:])
    if a.desde: p = tuple(map(float, a.desde.split(',')))
    if a.hacia: t = tuple(map(float, a.hacia.split(',')))
    c = bpy.data.cameras.new('c'); c.lens = a.lente or lente; c.shift_x, c.shift_y = map(float, a.corre.split(',')); c.clip_end = 300; o = bpy.data.objects.new('c', c); bpy.context.collection.objects.link(o); o.location = p; o.rotation_euler = (Vector(t) - Vector(p)).to_track_quat('-Z', 'Y').to_euler(); sc.camera = o
    def luz(tipo, pos, a_, pot, col, tam):
        l = bpy.data.lights.new('l', tipo); l.energy = pot; l.color = lin(col); q = bpy.data.objects.new('l', l); bpy.context.collection.objects.link(q); q.location = pos; q.rotation_euler = (Vector(a_) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        if tipo == 'SUN': l.angle = tam
        else: l.size = tam
    luz('SUN', (-20, -16, 13), (0, 0, 0), 4.6, '#ffdcae', .03)               # el sol de las 16, al noroeste
    luz('AREA', (6, 34, 17), (0, 3, 1), 9000, '#7fdcea', 18)                 # contraluz celeste
    luz('AREA', (26, -14, 10), (0, 1, 1), 1700, '#bfe9f2', 14)
    sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.20, .27, .32, 1); sc.world.node_tree.nodes['Background'].inputs[1].default_value = .42
    sc.render.filepath = os.path.abspath(a.render); sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'; bpy.ops.render.render(write_still=True)

def main():
    a = argparse.ArgumentParser(); a.add_argument('--glb'); a.add_argument('--render'); a.add_argument('--cam', default='todo'); a.add_argument('--tam', default='1200x900'); a.add_argument('--muestras', type=int, default=24)
    a.add_argument('--expo', type=float, default=.0); a.add_argument('--desde'); a.add_argument('--hacia'); a.add_argument('--lente', type=float); a.add_argument('--corre', default='0,0', help='desplaza el encuadre sin deformar'); a.add_argument('--x', type=float, default=1.5, help='por dónde va la máquina'); a.add_argument('--sin-campo', action='store_true')
    a = a.parse_args(); bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True
    tmp = tempfile.mkdtemp(); suelo(tmp); m = maquina(); torre(); manga(); plantas()
    for i, q in enumerate(PALMAS): palma(i + 1, *q)
    aplicar(); L = siembra()
    tri = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == 'MESH'}; print('triángulos', sum(tri.values()), tri)
    if a.glb:
        hornear(); q = np.array([(t * 1000, x * 1000, y * 1000, g * 1000, s * 1000) for t, x, y, g, s in L]).round().astype('<i2'); sc['siembra'] = base64.b64encode(q.tobytes()).decode()
        sc['giros'] = json.dumps({p.nombre: [round(v, 4) for v in (p.obj.location.x, p.obj.location.z, -p.obj.location.y)] for p in Pieza.todas if p.padre})   # puntos de giro, ya con Y arriba
        bpy.ops.export_scene.gltf(filepath=os.path.abspath(a.glb), export_format='GLB', export_image_format='WEBP', export_image_quality=82, export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_extras=True, export_animations=False, export_yup=True, export_tangents=False)
    if a.render:
        bpy.data.objects['maquina'].location.x = a.x
        for k in ('manga_1', 'manga_2', 'manga_3', 'manga_4', 'manga_5'): bpy.data.objects[k].rotation_euler[1] = math.radians({'manga_1': -5, 'manga_2': -6, 'manga_3': -16, 'manga_4': -20, 'manga_5': -14}[k])
        if not a.sin_campo: sembrar(L, a.x - 3.4)
        else: [setattr(bpy.data.objects[f'planta_{k}'], 'hide_render', True) for k in (1, 2, 3, 4)]
        abanicos(a.x); renderizar(a)

if __name__ == '__main__': main()
