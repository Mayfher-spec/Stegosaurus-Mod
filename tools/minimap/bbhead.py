"""Rasterizador minimo de cabezas a partir de un .bbmodel de Blockbench (formato "Modded Entity") + la textura del juego.
Sirve para el Estegosaurio y el Compy (el Carnotaurus y el Dilofosaurio usan su propio rig en tools/). Vista 3/4 delantera, fondo transparente.
Convencion de Blockbench: +x este, +y arriba, +z sur; el frente del modelo mira al norte (-z). u0 de cada cara segun el sentido de la mirada desde fuera."""
import json, math
import numpy as np
from PIL import Image

def _rot(rx, ry, rz):
    a, b, c = (math.radians(v) for v in (rx, ry, rz))
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Rz @ Ry @ Rx

def _chain(bb, group_pred):
    """Lista de (cubo, [(origen, rotacion) de cada grupo de dentro a fuera]) para los cubos cuyo camino de grupos cumple group_pred(nombres)."""
    els = {e['uuid']: e for e in bb['elements']}
    out = []
    def walk(nodes, path):
        for n in nodes:
            if isinstance(n, str):
                if group_pred([p[0] for p in path]): out.append((els[n], [(p[1], p[2]) for p in reversed(path)]))
            else:
                walk(n.get('children', []), path + [(n['name'], n.get('origin', [0, 0, 0]), n.get('rotation') or [0, 0, 0])])
    walk(bb['outliner'], [])
    return out

FACES = {  # cara: (origen en (from,to) -> funcion, eje u, eje v)
    'north': (lambda f, t: (t[0], t[1], f[2]), (-1, 0, 0), (0, -1, 0)),
    'south': (lambda f, t: (f[0], t[1], t[2]), (1, 0, 0), (0, -1, 0)),
    'east':  (lambda f, t: (t[0], t[1], t[2]), (0, 0, -1), (0, -1, 0)),
    'west':  (lambda f, t: (f[0], t[1], f[2]), (0, 0, 1), (0, -1, 0)),
    'up':    (lambda f, t: (f[0], t[1], f[2]), (1, 0, 0), (0, 0, 1)),
}

def render(bb_path, tex_path, group_pred, yaw=40.0, elev=14.0, size=256, margin=0.08, oversample=2.0):
    bb = json.load(open(bb_path, encoding='utf-8'))
    tex = np.array(Image.open(tex_path).convert('RGBA'))
    th, tw = tex.shape[:2]
    rw, rh = bb['resolution']['width'], bb['resolution']['height']
    sx, sy = tw / rw, th / rh
    pieces = _chain(bb, group_pred)
    if not pieces: raise SystemExit('ningun cubo cumple el filtro de grupos')
    ya, ea = math.radians(yaw), math.radians(elev)
    # camara delante-izquierda del modelo (el modelo mira a -z): la cabeza queda mirando a la izquierda de la imagen
    to_cam = np.array([-math.sin(ya) * math.cos(ea), math.sin(ea), -math.cos(ya) * math.cos(ea)])
    to_cam /= np.linalg.norm(to_cam)
    right = np.cross([0, 1, 0], to_cam); right /= np.linalg.norm(right)
    up = np.cross(to_cam, right)
    pts = []   # (P mundo, color, tamano de texel mundo)
    for e, groups in pieces:
        f, t = np.array(e['from'], float), np.array(e['to'], float)
        er = e.get('rotation'); eo = np.array(e.get('origin', [0, 0, 0]), float)
        for face, (orig, ua, va) in FACES.items():
            fd = e.get('faces', {}).get(face)
            if not fd or fd.get('uv') is None: continue
            u1, v1, u2, v2 = fd['uv']
            fw = abs(np.dot(t - f, np.abs(ua))); fh = abs(np.dot(t - f, np.abs(va)))
            nu = max(2, int(abs(u2 - u1) * sx * oversample)); nv = max(2, int(abs(v2 - v1) * sy * oversample))
            O = np.array(orig(f, t), float)
            gu, gv = np.meshgrid((np.arange(nu) + 0.5) / nu, (np.arange(nv) + 0.5) / nv)
            P = O + np.outer(gu.ravel() * fw, ua).reshape(-1, 3) + np.outer(gv.ravel() * fh, va).reshape(-1, 3)
            tx = np.clip(((u1 + (u2 - u1) * gu.ravel()) * sx).astype(int), 0, tw - 1)
            ty = np.clip(((v1 + (v2 - v1) * gv.ravel()) * sy).astype(int), 0, th - 1)
            col = tex[ty, tx]
            if er and any(er): P = (_rot(*er) @ (P - eo).T).T + eo
            for go, gr in groups:
                if gr and any(gr): P = (_rot(*gr) @ (P - np.array(go, float)).T).T + np.array(go, float)
            shade = {'up': 1.0, 'north': 0.92, 'south': 0.92, 'east': 0.80, 'west': 0.80}[face]
            col = col.copy(); col[:, :3] = np.clip(col[:, :3] * shade, 0, 255)
            pts.append((P, col, max(fw / nu, fh / nv)))
    allp = np.concatenate([p[0] for p in pts])
    sxs, sys_ = allp @ right, allp @ up
    span = max(sxs.max() - sxs.min(), sys_.max() - sys_.min())
    scale = size * (1 - 2 * margin) / span
    cx = size / 2 - (sxs.min() + sxs.max()) / 2 * scale
    cy = size / 2 + (sys_.min() + sys_.max()) / 2 * scale
    img = np.zeros((size, size, 4), np.uint8); zb = np.full((size, size), -1e9)
    for P, col, texel in pts:
        px = P @ right * scale + cx; py = cy - P @ up * scale; dp = P @ to_cam
        sp = int(math.ceil(texel * scale * 1.05)) + 1
        for k in np.argsort(dp):
            if col[k, 3] < 128: continue
            xa, ya_ = int(px[k] - sp / 2), int(py[k] - sp / 2)
            xs = slice(max(0, xa), min(size, xa + sp)); ys = slice(max(0, ya_), min(size, ya_ + sp))
            if xs.start >= xs.stop or ys.start >= ys.stop: continue
            m = zb[ys, xs] < dp[k]
            if m.any():
                zb[ys, xs] = np.where(m, dp[k], zb[ys, xs])
                sub = img[ys, xs]; sub[m] = [col[k, 0], col[k, 1], col[k, 2], 255]
    return Image.fromarray(img)
