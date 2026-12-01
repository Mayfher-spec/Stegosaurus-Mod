"""Genera los iconos de radar (formato de packs de iconos de Xaero's Minimap, que Diorama tambien lee):
  assets/xaerominimap/entity/icon/sprite/prodigycreatures/<id>.png   (64x64, cabeza sobre fondo transparente)
  assets/xaerominimap/entity/icon/definition/prodigycreatures/<entidad>.json
Uso: python3 tools/minimap/mkicons.py   (desde la raiz del repo). Determinista: se puede volver a ejecutar."""
import os, sys, json, math
import numpy as np
from PIL import Image
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'minimap'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'carnotaurus'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'dilophosaurus'))
import bbhead, rig, drig, preview

RES = os.path.join(ROOT, 'src', 'main', 'resources', 'assets')
TEX = os.path.join(RES, 'prodigycreatures', 'textures', 'entity')
OUT = os.path.join(RES, 'xaerominimap', 'entity', 'icon')
SPR = os.path.join(OUT, 'sprite', 'prodigycreatures')
DEF = os.path.join(OUT, 'definition', 'prodigycreatures')
os.makedirs(SPR, exist_ok=True); os.makedirs(DEF, exist_ok=True)

def fit(img, size=64, pad=3, bg=0.30):
    """Recorta al contenido, escala y lo centra en un CUADRADO OPACO size x size (como las caras de los mobs vanilla en el radar):
    el fondo es el color medio de la cabeza oscurecido. El alpha es siempre 255 para que Diorama/Xaero dibujen el marco cuadrado."""
    img = img.convert('RGBA'); a0 = np.array(img); a0[..., 3] = np.where(a0[..., 3] > 110, 255, 0); img = Image.fromarray(a0)
    bb = img.getbbox(); img = img.crop(bb); w, h = img.size
    px = np.array(img); m = px[..., 3] > 0; mean = px[m][:, :3].mean(axis=0)
    k = (size - 2 * pad) / max(w, h)
    img = img.resize((max(1, round(w * k)), max(1, round(h * k))), Image.LANCZOS)
    cv = Image.new('RGBA', (size, size), tuple(int(c * bg) for c in mean) + (255,))
    cv.alpha_composite(img, ((size - img.width) // 2, (size - img.height) // 2))
    return cv

def tex(name): return os.path.join(TEX, name + '.png')

def stego(variant):
    bbm = {'cybernetic': 'cibernetico', 'golden': 'dorado', 'magma': 'magma'}.get(variant, 'verde')
    return fit(bbhead.render(os.path.join(ROOT, 'custom_assets', 'estegosaurio_%s.bbmodel' % bbm), tex('stegosaurus_' + variant),
                             lambda g: 'head' in g, yaw=22, elev=18, size=320))

def compy(variant, closed=False):
    t = tex('compy_%s%s' % (variant, '_closed' if closed else ''))
    return fit(bbhead.render(os.path.join(ROOT, 'tools', 'compy', 'compy.bbmodel'), t, lambda g: 'head' in g or 'jaw' in g, yaw=22, elev=18, size=320))

def carno(variant):
    atl = np.array(Image.open(tex('carnotaurus_' + variant)).convert('RGBA'))
    im = preview.render(atl, 'adult', 15, 10, scale=3.3, size=(420, 420), ctr=(0, 122.0, 112.0), keep=('head',), transparent=True)
    return fit(Image.fromarray(im))

_drig = drig.get_all
def dilo(variant, closed=False):
    preview.rig.get_all = _drig; preview.rig.SADDLE_ROLES = ()
    atl = np.array(Image.open(tex('dilophosaurus_%s%s' % (variant, '_closed' if closed else ''))).convert('RGBA'))
    im = preview.render(atl, 'adult', 35, 12, scale=6.4, size=(420, 420), ctr=(0, 96.0, 84.0), keep=('head', 'crest'), transparent=True)
    return fit(Image.fromarray(im))

def cronista():
    t = Image.open(tex('cronista')).convert('RGBA')
    face = t.crop((8, 8, 16, 16)); hat = t.crop((40, 8, 48, 16))
    face.alpha_composite(hat)
    return fit(face.resize((64, 64), Image.NEAREST), pad=0)

def write_def(entity, mapping, default):
    """mapping: {id_variante: nombre_sprite}. Se escriben varias formas del id (textura con/sin extension) porque el id exacto
    depende del variantIdBuilderMethod de Xaero; las claves que no coincidan se ignoran y se usa 'default'."""
    variants = {'default': 'outlined_sprite:prodigycreatures/%s.png' % default}
    for vid, spr in mapping.items():
        for key in (vid, 'prodigycreatures:textures/entity/%s.png' % vid, 'prodigycreatures:textures/entity/%s' % vid, 'textures/entity/%s.png' % vid):
            variants[key] = 'outlined_sprite:prodigycreatures/%s.png' % spr
    with open(os.path.join(DEF, entity + '.json'), 'w') as f:
        json.dump({'variants': variants}, f, indent=2, sort_keys=False); f.write('\n')

def save(name, im): im.save(os.path.join(SPR, name + '.png'))

# ---- Estegosaurio
SV = ['natural', 'cybernetic', 'golden', 'magma', 'glacial']
m = {}
for v in SV:
    save('stegosaurus_' + v, stego(v)); m['stegosaurus_' + v] = 'stegosaurus_' + v
write_def('stegosaurus', m, 'stegosaurus_natural')
# ---- Carnotauro
m = {}
for v in ('green', 'scarlet', 'steel', 'arena'):
    save('carnotaurus_' + v, carno(v)); m['carnotaurus_' + v] = 'carnotaurus_' + v
write_def('carnotaurus', m, 'carnotaurus_green')
# ---- Dilofosaurio
m = {}
for v in ('natural', 'electric', 'magma', 'desert', 'spectral'):
    save('dilophosaurus_' + v, dilo(v)); m['dilophosaurus_' + v] = 'dilophosaurus_' + v
    m['dilophosaurus_%s_closed' % v] = 'dilophosaurus_' + v
write_def('dilophosaurus', m, 'dilophosaurus_natural')
# ---- Compy
m = {}
for v in ('verde', 'rojo', 'azul', 'gris', 'amarillo', 'rosa', 'albino', 'melanico'):
    save('compy_' + v, compy(v)); m['compy_' + v] = 'compy_' + v; m['compy_%s_closed' % v] = 'compy_' + v
write_def('compy', m, 'compy_verde')
# ---- Cronista
save('cronista', cronista()); write_def('cronista', {'cronista': 'cronista'}, 'cronista')
print('ok', len(os.listdir(SPR)), 'sprites')
# ---- Chibi (namespace heredado prodigychibi:stegosaurus_chibi) -> mismos sprites que el estegosaurio
cm = {'stegosaurus_chibi_natural': 'natural', 'stegosaurus_chibi_cibernetico': 'cybernetic', 'stegosaurus_chibi_dorado': 'golden',
      'stegosaurus_chibi_magma': 'magma', 'stegosaurus_chibi_glacial': 'glacial'}
cv = {'default': 'outlined_sprite:prodigycreatures/stegosaurus_natural.png'}
for vid, sv in cm.items():
    for key in (vid, 'prodigychibi:textures/entity/%s.png' % vid, 'prodigychibi:textures/entity/%s' % vid, 'textures/entity/%s.png' % vid):
        cv[key] = 'outlined_sprite:prodigycreatures/stegosaurus_%s.png' % sv
d2 = os.path.join(OUT, 'definition', 'prodigychibi'); os.makedirs(d2, exist_ok=True)
with open(os.path.join(d2, 'stegosaurus_chibi.json'), 'w') as f:
    json.dump({'variants': cv}, f, indent=2); f.write('\n')
