"""
script_gui.renderer
===================
Motor de renderizado 2D completo con:
- Backend de rasterización RGBA con Pillow (anti-aliasing, alpha real,
  gradientes lineales/radiales, fuentes TrueType, filtros, sombras).
- Exportación vectorial SVG (SVGCanvas).
- Pila de transformaciones 2D (save, restore, translate, rotate, scale).
- Pila de recorte (push_clip, pop_clip).
- Primitivas: líneas, flechas, rectángulos, redondeados, círculos, elipses,
  arcos, sectores/anillos, polígonos, estrellas, polilíneas, curvas Bézier
  cuadráticas y cúbicas, texto alineado y multilínea, imágenes/sprites.
- Sistema de partículas 2D y cámara 2D.
"""

import html
import math
import os
import random
from .core import Color, Rect, Vec2, blend_over

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


# =====================================================================
# 1. CACHÉ Y RESOLUCIÓN DE FUENTES TRUETYPE
# =====================================================================

_FONT_SEARCH_PATHS = {
    ("sans", False): [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ],
    ("sans", True): [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ],
    ("mono", False): [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeMono.ttf",
        "C:/Windows/Fonts/consola.ttf",
    ],
    ("mono", True): [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
        "C:/Windows/Fonts/consolab.ttf",
    ],
    ("serif", False): [
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
        "C:/Windows/Fonts/georgia.ttf",
    ],
    ("serif", True): [
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        "C:/Windows/Fonts/georgiab.ttf",
    ],
}

_FONT_CACHE = {}


def _load_font(family="sans", size=13, bold=False):
    if not HAS_PIL:
        return None
    size = max(6, int(round(size)))
    fam = str(family).lower()
    if "mono" in fam or "courier" in fam or "consola" in fam:
        bucket = "mono"
    elif "serif" in fam or "georgia" in fam or "times" in fam:
        bucket = "serif"
    else:
        bucket = "sans"

    key = (fam, bucket, size, bool(bold))
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]

    # Si pasaron una ruta directa a un archivo .ttf/.otf
    if os.path.isfile(family):
        try:
            f = ImageFont.truetype(family, size)
            _FONT_CACHE[key] = f
            return f
        except Exception:
            pass

    for candidate in _FONT_SEARCH_PATHS.get((bucket, bool(bold)), []):
        if os.path.isfile(candidate):
            try:
                f = ImageFont.truetype(candidate, size)
                _FONT_CACHE[key] = f
                return f
            except Exception:
                continue

    if bold:
        # Intento sin bold
        for candidate in _FONT_SEARCH_PATHS.get((bucket, False), []):
            if os.path.isfile(candidate):
                try:
                    f = ImageFont.truetype(candidate, size)
                    _FONT_CACHE[key] = f
                    return f
                except Exception:
                    continue

    f = ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


# =====================================================================
# 2. MATRIZ AFÍN 2D PARA PILA DE TRANSFORMACIONES
# =====================================================================

class _Transform2D:
    """Matriz afín 2D: [a, c, e; b, d, f; 0, 0, 1]."""
    __slots__ = ("a", "b", "c", "d", "e", "f")

    def __init__(self, a=1.0, b=0.0, c=0.0, d=1.0, e=0.0, f=0.0):
        self.a, self.b, self.c, self.d, self.e, self.f = a, b, c, d, e, f

    def copy(self):
        return _Transform2D(self.a, self.b, self.c, self.d, self.e, self.f)

    def mul(self, m):
        return _Transform2D(
            self.a * m.a + self.c * m.b,
            self.b * m.a + self.d * m.b,
            self.a * m.c + self.c * m.d,
            self.b * m.c + self.d * m.d,
            self.a * m.e + self.c * m.f + self.e,
            self.b * m.e + self.d * m.f + self.f,
        )

    def apply(self, x, y):
        return (self.a * x + self.c * y + self.e, self.b * x + self.d * y + self.f)

    def is_identity(self):
        return (
            abs(self.a - 1.0) < 1e-6
            and abs(self.d - 1.0) < 1e-6
            and abs(self.b) < 1e-6
            and abs(self.c) < 1e-6
            and abs(self.e) < 1e-6
            and abs(self.f) < 1e-6
        )

    def is_translate_only(self):
        return (
            abs(self.a - 1.0) < 1e-6
            and abs(self.d - 1.0) < 1e-6
            and abs(self.b) < 1e-6
            and abs(self.c) < 1e-6
        )

    def approx_scale(self):
        sx = math.hypot(self.a, self.b)
        sy = math.hypot(self.c, self.d)
        return (sx + sy) * 0.5


# =====================================================================
# 3. SUPERFICIE / IMAGEN OFF-SCREEN
# =====================================================================

class Surface:
    """Superficie de píxeles RGBA para texturas, sprites, capas y post-procesado."""

    def __init__(self, width, height, bg=None, pil_image=None):
        self.width = max(1, int(width))
        self.height = max(1, int(height))
        if pil_image is not None:
            self.image = pil_image.convert("RGBA")
            self.width, self.height = self.image.size
        elif HAS_PIL:
            c = Color.parse(bg).to_rgba() if bg is not None else (0, 0, 0, 0)
            self.image = Image.new("RGBA", (self.width, self.height), c)
        else:
            self.image = None

    @staticmethod
    def load(path):
        if not HAS_PIL:
            raise RuntimeError("Se requiere Pillow para cargar imágenes.")
        img = Image.open(path).convert("RGBA")
        return Surface(img.width, img.height, pil_image=img)

    def copy(self):
        if not HAS_PIL:
            return Surface(self.width, self.height)
        return Surface(self.width, self.height, pil_image=self.image.copy())

    def canvas(self):
        return Canvas2D(self.width, self.height, surface=self)

    def resize(self, new_w, new_h, smooth=True):
        if not HAS_PIL:
            return Surface(new_w, new_h)
        mode = Image.Resampling.LANCZOS if smooth else Image.Resampling.NEAREST
        img = self.image.resize((max(1, int(new_w)), max(1, int(new_h))), mode)
        return Surface(img.width, img.height, pil_image=img)

    def rotate(self, degrees, expand=True):
        if not HAS_PIL:
            return self.copy()
        img = self.image.rotate(float(degrees), resample=Image.Resampling.BICUBIC, expand=bool(expand))
        return Surface(img.width, img.height, pil_image=img)

    def flip_h(self):
        return Surface(self.width, self.height, pil_image=ImageOps.mirror(self.image)) if HAS_PIL else self.copy()

    def flip_v(self):
        return Surface(self.width, self.height, pil_image=ImageOps.flip(self.image)) if HAS_PIL else self.copy()

    def crop(self, x, y, w, h):
        if not HAS_PIL:
            return Surface(w, h)
        img = self.image.crop((int(x), int(y), int(x + w), int(y + h)))
        return Surface(img.width, img.height, pil_image=img)

    def blur(self, radius=3.0):
        if not HAS_PIL:
            return self.copy()
        return Surface(self.width, self.height, pil_image=self.image.filter(ImageFilter.GaussianBlur(float(radius))))

    def sharpen(self):
        if not HAS_PIL:
            return self.copy()
        return Surface(self.width, self.height, pil_image=self.image.filter(ImageFilter.SHARPEN))

    def grayscale(self):
        if not HAS_PIL:
            return self.copy()
        g = ImageOps.grayscale(self.image.convert("RGB")).convert("RGBA")
        g.putalpha(self.image.split()[3])
        return Surface(self.width, self.height, pil_image=g)

    def invert(self):
        if not HAS_PIL:
            return self.copy()
        inv = ImageOps.invert(self.image.convert("RGB")).convert("RGBA")
        inv.putalpha(self.image.split()[3])
        return Surface(self.width, self.height, pil_image=inv)

    def set_pixel(self, x, y, color):
        if not HAS_PIL:
            return
        ix, iy = int(x), int(y)
        if 0 <= ix < self.width and 0 <= iy < self.height:
            c = Color.parse(color)
            if c is not None:
                self.image.putpixel((ix, iy), c.to_rgba())

    def get_pixel(self, x, y):
        if not HAS_PIL:
            return Color(0, 0, 0, 0)
        ix, iy = max(0, min(self.width - 1, int(x))), max(0, min(self.height - 1, int(y)))
        return Color(*self.image.getpixel((ix, iy)))

    def save(self, path):
        if not HAS_PIL:
            raise RuntimeError("Se requiere Pillow para guardar imágenes.")
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        out = self.image
        ext = os.path.splitext(path)[1].lower()
        if ext in (".jpg", ".jpeg", ".bmp"):
            out = self.image.convert("RGB")
        out.save(path)
        return os.path.abspath(path)


# =====================================================================
# 4. CANVAS 2D (RASTERIZADOR PRINCIPAL + COMPOSICIÓN ALPHA)
# =====================================================================

class Canvas2D:
    """
    Lienzo 2D completo con soporte para:
    - Composición alpha por primitiva (sin perder antialiasing).
    - Pila de estado gráfico: transformaciones y recorte.
    - Registro opcional de comandos SVG si `record_svg=True`.
    """

    def __init__(self, width=800, height=600, bg="#0f172a", surface=None, record_svg=False):
        self.width = max(1, int(width))
        self.height = max(1, int(height))
        if surface is not None:
            self.surface = surface
        else:
            self.surface = Surface(self.width, self.height, bg=bg)
        self._draw = ImageDraw.Draw(self.surface.image, "RGBA") if HAS_PIL else None
        self._transform = _Transform2D()
        self._state_stack = []
        self._clip = None  # Rect | None (en coordenadas de pantalla)
        self._opacity = 1.0
        self.record_svg = bool(record_svg)
        self._svg_elems = []
        self._bg = bg
        if self.record_svg and bg is not None:
            c = Color.parse(bg)
            if c is not None and c.a > 0:
                self._svg_elems.append(
                    f'<rect x="0" y="0" width="{self.width}" height="{self.height}" fill="{c.to_hex()}" />'
                )

    def _color(self, value, alpha_mul=1.0):
        c = Color.parse(value)
        if c is None:
            return None
        eff_a = c.a * self._opacity * alpha_mul
        if eff_a <= 0:
            return None
        return Color(c.r, c.g, c.b, eff_a)

    # ----- Gestión de estado y transformaciones -----

    def save(self):
        self._state_stack.append((
            self._transform.copy(),
            self._clip.copy() if self._clip else None,
            self._opacity,
        ))

    def restore(self):
        if self._state_stack:
            self._transform, self._clip, self._opacity = self._state_stack.pop()

    def reset_transform(self):
        self._transform = _Transform2D()

    def translate(self, tx, ty):
        self._transform = self._transform.mul(_Transform2D(1, 0, 0, 1, float(tx), float(ty)))

    def rotate(self, radians):
        c, s = math.cos(radians), math.sin(radians)
        self._transform = self._transform.mul(_Transform2D(c, s, -s, c, 0, 0))

    def rotate_deg(self, degrees):
        self.rotate(math.radians(degrees))

    def scale(self, sx, sy=None):
        if sy is None:
            sy = sx
        self._transform = self._transform.mul(_Transform2D(float(sx), 0, 0, float(sy), 0, 0))

    def set_opacity(self, alpha):
        self._opacity = max(0.0, min(1.0, float(alpha)))

    def push_clip(self, x, y, w, h):
        self.save()
        x1, y1 = self._transform.apply(x, y)
        x2, y2 = self._transform.apply(x + w, y + h)
        nr = Rect(min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1))
        if self._clip is not None:
            self._clip = self._clip.intersection(nr)
        else:
            self._clip = nr

    def pop_clip(self):
        self.restore()

    def _clip_bounds(self):
        if self._clip is None:
            return (0, 0, self.width, self.height)
        x1 = max(0, int(math.floor(self._clip.x)))
        y1 = max(0, int(math.floor(self._clip.y)))
        x2 = min(self.width, int(math.ceil(self._clip.x + self._clip.w)))
        y2 = min(self.height, int(math.ceil(self._clip.y + self._clip.h)))
        return (x1, y1, x2, y2)

    def _draw_with_clip(self, bbox, draw_fn, needs_blend=False):
        """Aplica recorte y alpha-compositing real en Pillow."""
        if not HAS_PIL:
            return
        if self._clip is None and not needs_blend:
            draw_fn(self._draw, 0, 0)
            return
        cx1, cy1, cx2, cy2 = self._clip_bounds()
        if cx2 <= cx1 or cy2 <= cy1:
            return
        # Intersectar con bbox para máximo rendimiento y mínimo uso de memoria
        if bbox is not None:
            bx1, by1, bx2, by2 = bbox
            x1 = max(cx1, int(math.floor(bx1)) - 2)
            y1 = max(cy1, int(math.floor(by1)) - 2)
            x2 = min(cx2, int(math.ceil(bx2)) + 2)
            y2 = min(cy2, int(math.ceil(by2)) + 2)
        else:
            x1, y1, x2, y2 = cx1, cy1, cx2, cy2
        if x2 <= x1 or y2 <= y1:
            return
        sub = Image.new("RGBA", (x2 - x1, y2 - y1), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(sub, "RGBA")
        draw_fn(sdraw, x1, y1)
        self.surface.image.alpha_composite(sub, (x1, y1))

    # ----- Limpieza y fondo -----

    def clear(self, color="#0f172a"):
        c = Color.parse(color)
        if c is None:
            c = Color(0, 0, 0, 0)
        if HAS_PIL:
            self.surface.image.paste(c.to_rgba(), (0, 0, self.width, self.height))
            self._draw = ImageDraw.Draw(self.surface.image, "RGBA")
        if self.record_svg:
            self._svg_elems.clear()
            if c.a > 0:
                self._svg_elems.append(
                    f'<rect x="0" y="0" width="{self.width}" height="{self.height}" fill="{c.to_hex()}" />'
                )

    # ----- Líneas y flechas -----

    def line(self, x1, y1, x2, y2, color="#ffffff", width=1.5):
        c = self._color(color)
        if c is None or not HAS_PIL:
            return
        p1 = self._transform.apply(x1, y1)
        p2 = self._transform.apply(x2, y2)
        lw = max(1, int(round(width * self._transform.approx_scale())))
        bbox = (min(p1[0], p2[0]) - lw, min(p1[1], p2[1]) - lw, max(p1[0], p2[0]) + lw, max(p1[1], p2[1]) + lw)
        self._draw_with_clip(bbox, lambda d, ox, oy: d.line(
            [(p1[0] - ox, p1[1] - oy), (p2[0] - ox, p2[1] - oy)],
            fill=c.to_rgba(),
            width=lw,
        ), needs_blend=(c.a < 255))
        if self.record_svg:
            self._svg_elems.append(
                f'<line x1="{p1[0]:.2f}" y1="{p1[1]:.2f}" x2="{p2[0]:.2f}" y2="{p2[1]:.2f}" '
                f'stroke="{c.to_hex()}" stroke-opacity="{c.a/255:.3f}" stroke-width="{lw}" stroke-linecap="round" />'
            )

    def dashed_line(self, x1, y1, x2, y2, color="#ffffff", width=1.5, dash=8, gap=6):
        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            return
        ux, uy = dx / dist, dy / dist
        pos = 0.0
        while pos < dist:
            end = min(dist, pos + dash)
            self.line(x1 + ux * pos, y1 + uy * pos, x1 + ux * end, y1 + uy * end, color, width)
            pos += dash + gap

    def arrow(self, x1, y1, x2, y2, color="#ffffff", width=2.0, head_size=10.0):
        self.line(x1, y1, x2, y2, color, width)
        ang = math.atan2(y2 - y1, x2 - x1)
        a1 = ang + math.pi * 0.82
        a2 = ang - math.pi * 0.82
        pts = [
            [x2, y2],
            [x2 + math.cos(a1) * head_size, y2 + math.sin(a1) * head_size],
            [x2 + math.cos(a2) * head_size, y2 + math.sin(a2) * head_size],
        ]
        self.polygon(pts, fill=color, stroke=None)

    def polyline(self, points, color="#ffffff", width=2.0, closed=False):
        if len(points) < 2:
            return
        pts = [self._transform.apply(p[0], p[1]) for p in points]
        if closed:
            pts.append(pts[0])
        c = self._color(color)
        if c is None or not HAS_PIL:
            return
        lw = max(1, int(round(width * self._transform.approx_scale())))
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        bbox = (min(xs) - lw, min(ys) - lw, max(xs) + lw, max(ys) + lw)
        self._draw_with_clip(bbox, lambda d, ox, oy: d.line(
            [(p[0] - ox, p[1] - oy) for p in pts],
            fill=c.to_rgba(),
            width=lw,
            joint="curve",
        ), needs_blend=(c.a < 255))
        if self.record_svg:
            pstr = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in pts)
            tag = "polygon" if closed else "polyline"
            self._svg_elems.append(
                f'<{tag} points="{pstr}" fill="none" stroke="{c.to_hex()}" '
                f'stroke-opacity="{c.a/255:.3f}" stroke-width="{lw}" stroke-linejoin="round" stroke-linecap="round" />'
            )

    # ----- Rectángulos y sombras -----

    def rect(self, x, y, w, h, fill=None, stroke=None, stroke_width=1.0, radius=0.0):
        if w <= 0 or h <= 0 or not HAS_PIL:
            return
        fc = self._color(fill) if fill is not None else None
        sc = self._color(stroke) if stroke is not None else None
        if fc is None and sc is None:
            return
        lw = max(1, int(round(stroke_width * self._transform.approx_scale()))) if sc else 0

        if self._transform.is_translate_only():
            x1 = x + self._transform.e
            y1 = y + self._transform.f
            x2 = x1 + w
            y2 = y1 + h
            rad = max(0.0, min(radius, min(w, h) * 0.5))
            bbox = (x1 - lw, y1 - lw, x2 + lw, y2 + lw)
            fill_rgba = fc.to_rgba() if fc else None
            stroke_rgba = sc.to_rgba() if sc else None
            blend = (fc is not None and fc.a < 255) or (sc is not None and sc.a < 255)
            if rad > 0.5:
                self._draw_with_clip(bbox, lambda d, ox, oy: d.rounded_rectangle(
                    [x1 - ox, y1 - oy, x2 - ox, y2 - oy],
                    radius=rad,
                    fill=fill_rgba,
                    outline=stroke_rgba,
                    width=lw,
                ), needs_blend=blend)
            else:
                self._draw_with_clip(bbox, lambda d, ox, oy: d.rectangle(
                    [x1 - ox, y1 - oy, x2 - ox, y2 - oy],
                    fill=fill_rgba,
                    outline=stroke_rgba,
                    width=lw,
                ), needs_blend=blend)
            if self.record_svg:
                f_attr = f'fill="{fc.to_hex()}" fill-opacity="{fc.a/255:.3f}"' if fc else 'fill="none"'
                s_attr = (
                    f'stroke="{sc.to_hex()}" stroke-opacity="{sc.a/255:.3f}" stroke-width="{lw}"'
                    if sc else 'stroke="none"'
                )
                r_attr = f' rx="{rad:.2f}" ry="{rad:.2f}"' if rad > 0.5 else ""
                self._svg_elems.append(
                    f'<rect x="{x1:.2f}" y="{y1:.2f}" width="{w:.2f}" height="{h:.2f}"{r_attr} {f_attr} {s_attr} />'
                )
        else:
            # Rectángulo rotado/escalado como polígono
            if radius > 0.5:
                rad = min(radius, min(w, h) * 0.5)
                pts = []
                corners = [
                    (x + w - rad, y + rad, -math.pi / 2, 0),
                    (x + w - rad, y + h - rad, 0, math.pi / 2),
                    (x + rad, y + h - rad, math.pi / 2, math.pi),
                    (x + rad, y + rad, math.pi, 1.5 * math.pi),
                ]
                for cx, cy, a0, a1 in corners:
                    for i in range(6):
                        a = a0 + (a1 - a0) * (i / 5.0)
                        pts.append([cx + math.cos(a) * rad, cy + math.sin(a) * rad])
                self.polygon(pts, fill=fill, stroke=stroke, stroke_width=stroke_width)
            else:
                self.polygon(
                    [[x, y], [x + w, y], [x + w, y + h], [x, y + h]],
                    fill=fill, stroke=stroke, stroke_width=stroke_width,
                )

    def shadow(self, x, y, w, h, radius=10, blur=12, offset_x=0, offset_y=6, color="rgba(0,0,0,0.35)"):
        if not HAS_PIL or w <= 0 or h <= 0:
            return
        c = self._color(color)
        if c is None:
            return
        pad = int(math.ceil(blur * 2))
        sw = max(1, int(w) + pad * 2)
        sh = max(1, int(h) + pad * 2)
        layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer, "RGBA")
        ld.rounded_rectangle([pad, pad, pad + w, pad + h], radius=radius, fill=c.to_rgba())
        layer = layer.filter(ImageFilter.GaussianBlur(float(blur) * 0.55))
        tx, ty = self._transform.apply(x + offset_x, y + offset_y)
        self.blit_pil(layer, tx - pad, ty - pad)

    # ----- Gradientes -----

    def _grad_color(self, value):
        c = Color.parse(value)
        if c is None:
            return Color(0, 0, 0, 0)
        return Color(c.r, c.g, c.b, c.a * self._opacity)

    def linear_gradient(self, x, y, w, h, c1, c2, vertical=True, radius=0.0):
        if not HAS_PIL or w <= 0 or h <= 0:
            return
        col1 = self._grad_color(c1)
        col2 = self._grad_color(c2)
        if col1.a == 0 and col2.a == 0:
            return
        iw, ih = max(1, int(round(w))), max(1, int(round(h)))
        # Tira 1px estirada con Pillow: ~100x más rápido que rellenar píxel a píxel
        if vertical:
            strip = Image.new("RGBA", (1, ih))
            denom = max(1, ih - 1)
            strip.putdata([col1.mix(col2, j / denom).to_rgba() for j in range(ih)])
        else:
            strip = Image.new("RGBA", (iw, 1))
            denom = max(1, iw - 1)
            strip.putdata([col1.mix(col2, i / denom).to_rgba() for i in range(iw)])
        grad = strip.resize((iw, ih), Image.Resampling.NEAREST)

        if radius > 0.5:
            from PIL import ImageChops
            mask = Image.new("L", (iw, ih), 0)
            md = ImageDraw.Draw(mask)
            md.rounded_rectangle([0, 0, iw - 1, ih - 1], radius=radius, fill=255)
            alpha = grad.split()[3]
            grad.putalpha(ImageChops.multiply(alpha, mask))

        tx, ty = self._transform.apply(x, y)
        self.blit_pil(grad, tx, ty)

        if self.record_svg:
            gid = f"lg{len(self._svg_elems)}"
            x2_attr, y2_attr = ("0%", "100%") if vertical else ("100%", "0%")
            self._svg_elems.append(
                f'<defs><linearGradient id="{gid}" x1="0%" y1="0%" x2="{x2_attr}" y2="{y2_attr}">'
                f'<stop offset="0%" stop-color="{col1.to_hex()}" stop-opacity="{col1.a/255:.3f}" />'
                f'<stop offset="100%" stop-color="{col2.to_hex()}" stop-opacity="{col2.a/255:.3f}" />'
                f'</linearGradient></defs>'
                f'<rect x="{tx:.2f}" y="{ty:.2f}" width="{iw}" height="{ih}" rx="{radius:.2f}" fill="url(#{gid})" />'
            )

    def radial_gradient(self, cx, cy, r, c_inner, c_outer):
        if not HAS_PIL or r <= 0:
            return
        ci = self._grad_color(c_inner)
        co = self._grad_color(c_outer)
        if ci.a == 0 and co.a == 0:
            return
        ir = max(1, int(math.ceil(r)))
        size = ir * 2
        # Máscara radial nativa de Pillow (suave y ultrarrápida)
        mask = Image.radial_gradient("L").resize((size, size), Image.Resampling.BILINEAR)
        # En Image.radial_gradient: 0 en el centro, 255 en las esquinas (~180 en el borde del círculo inscrito)
        lut_r = [int(round(ci.r + (co.r - ci.r) * min(1.0, i / 180.0))) for i in range(256)]
        lut_g = [int(round(ci.g + (co.g - ci.g) * min(1.0, i / 180.0))) for i in range(256)]
        lut_b = [int(round(ci.b + (co.b - ci.b) * min(1.0, i / 180.0))) for i in range(256)]
        lut_a = [int(round(ci.a + (co.a - ci.a) * min(1.0, i / 180.0))) for i in range(256)]
        # Recorte suave fuera del círculo para evitar esquinas visibles
        circle_mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(circle_mask).ellipse([0, 0, size - 1, size - 1], fill=255)
        from PIL import ImageChops
        r_ch = mask.point(lut_r)
        g_ch = mask.point(lut_g)
        b_ch = mask.point(lut_b)
        a_ch = ImageChops.multiply(mask.point(lut_a), circle_mask)
        img = Image.merge("RGBA", (r_ch, g_ch, b_ch, a_ch))
        tx, ty = self._transform.apply(cx, cy)
        self.blit_pil(img, tx - ir, ty - ir)

        if self.record_svg:
            gid = f"rg{len(self._svg_elems)}"
            self._svg_elems.append(
                f'<defs><radialGradient id="{gid}">'
                f'<stop offset="0%" stop-color="{ci.to_hex()}" stop-opacity="{ci.a/255:.3f}" />'
                f'<stop offset="100%" stop-color="{co.to_hex()}" stop-opacity="{co.a/255:.3f}" />'
                f'</radialGradient></defs>'
                f'<circle cx="{tx:.2f}" cy="{ty:.2f}" r="{ir}" fill="url(#{gid})" />'
            )

    # ----- Círculos, elipses, arcos, sectores -----

    def circle(self, cx, cy, r, fill=None, stroke=None, stroke_width=1.0):
        self.ellipse(cx - r, cy - r, r * 2, r * 2, fill=fill, stroke=stroke, stroke_width=stroke_width)

    def ellipse(self, x, y, w, h, fill=None, stroke=None, stroke_width=1.0):
        if w <= 0 or h <= 0 or not HAS_PIL:
            return
        fc = self._color(fill) if fill is not None else None
        sc = self._color(stroke) if stroke is not None else None
        if fc is None and sc is None:
            return
        lw = max(1, int(round(stroke_width * self._transform.approx_scale()))) if sc else 0
        if self._transform.is_translate_only():
            x1 = x + self._transform.e
            y1 = y + self._transform.f
            x2 = x1 + w
            y2 = y1 + h
            bbox = (x1 - lw, y1 - lw, x2 + lw, y2 + lw)
            blend = (fc is not None and fc.a < 255) or (sc is not None and sc.a < 255)
            self._draw_with_clip(bbox, lambda d, ox, oy: d.ellipse(
                [x1 - ox, y1 - oy, x2 - ox, y2 - oy],
                fill=fc.to_rgba() if fc else None,
                outline=sc.to_rgba() if sc else None,
                width=lw,
            ), needs_blend=blend)
            if self.record_svg:
                f_attr = f'fill="{fc.to_hex()}" fill-opacity="{fc.a/255:.3f}"' if fc else 'fill="none"'
                s_attr = (
                    f'stroke="{sc.to_hex()}" stroke-opacity="{sc.a/255:.3f}" stroke-width="{lw}"'
                    if sc else 'stroke="none"'
                )
                self._svg_elems.append(
                    f'<ellipse cx="{(x1+x2)/2:.2f}" cy="{(y1+y2)/2:.2f}" rx="{w/2:.2f}" ry="{h/2:.2f}" {f_attr} {s_attr} />'
                )
        else:
            cx, cy = x + w * 0.5, y + h * 0.5
            rx, ry = w * 0.5, h * 0.5
            pts = [[cx + math.cos(i * math.tau / 48) * rx, cy + math.sin(i * math.tau / 48) * ry] for i in range(48)]
            self.polygon(pts, fill=fill, stroke=stroke, stroke_width=stroke_width)

    def arc(self, cx, cy, r, start_deg, end_deg, color="#ffffff", width=2.0):
        c = self._color(color)
        if c is None or not HAS_PIL or r <= 0:
            return
        tx, ty = self._transform.apply(cx, cy)
        sr = r * self._transform.approx_scale()
        lw = max(1, int(round(width * self._transform.approx_scale())))
        bbox = (tx - sr - lw, ty - sr - lw, tx + sr + lw, ty + sr + lw)
        self._draw_with_clip(bbox, lambda d, ox, oy: d.arc(
            [tx - sr - ox, ty - sr - oy, tx + sr - ox, ty + sr - oy],
            start=float(start_deg),
            end=float(end_deg),
            fill=c.to_rgba(),
            width=lw,
        ), needs_blend=(c.a < 255))

    def pie(self, cx, cy, r, start_deg, end_deg, fill="#6366f1", stroke=None, stroke_width=1.0):
        fc = self._color(fill) if fill is not None else None
        sc = self._color(stroke) if stroke is not None else None
        if not HAS_PIL or r <= 0 or (fc is None and sc is None):
            return
        tx, ty = self._transform.apply(cx, cy)
        sr = r * self._transform.approx_scale()
        lw = max(1, int(round(stroke_width * self._transform.approx_scale()))) if sc else 0
        bbox = (tx - sr - lw, ty - sr - lw, tx + sr + lw, ty + sr + lw)
        blend = (fc is not None and fc.a < 255) or (sc is not None and sc.a < 255)
        self._draw_with_clip(bbox, lambda d, ox, oy: d.pieslice(
            [tx - sr - ox, ty - sr - oy, tx + sr - ox, ty + sr - oy],
            start=float(start_deg),
            end=float(end_deg),
            fill=fc.to_rgba() if fc else None,
            outline=sc.to_rgba() if sc else None,
            width=lw,
        ), needs_blend=blend)

    def ring_segment(self, cx, cy, r_outer, r_inner, start_deg, end_deg, fill="#6366f1", steps=36):
        span = end_deg - start_deg
        if abs(span) < 0.01:
            return
        n = max(6, int(steps * abs(span) / 360.0) + 4)
        pts = []
        for i in range(n + 1):
            a = math.radians(start_deg + span * (i / n))
            pts.append([cx + math.cos(a) * r_outer, cy + math.sin(a) * r_outer])
        for i in range(n, -1, -1):
            a = math.radians(start_deg + span * (i / n))
            pts.append([cx + math.cos(a) * r_inner, cy + math.sin(a) * r_inner])
        self.polygon(pts, fill=fill)

    # ----- Polígonos, estrellas y curvas Bézier -----

    def polygon(self, points, fill=None, stroke=None, stroke_width=1.0):
        if len(points) < 3 or not HAS_PIL:
            return
        fc = self._color(fill) if fill is not None else None
        sc = self._color(stroke) if stroke is not None else None
        if fc is None and sc is None:
            return
        pts = [self._transform.apply(p[0], p[1]) for p in points]
        lw = max(1, int(round(stroke_width * self._transform.approx_scale()))) if sc else 0
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        bbox = (min(xs) - lw, min(ys) - lw, max(xs) + lw, max(ys) + lw)
        blend = (fc is not None and fc.a < 255) or (sc is not None and sc.a < 255)

        def _render(d, ox, oy):
            shifted = [(p[0] - ox, p[1] - oy) for p in pts]
            if fc:
                d.polygon(shifted, fill=fc.to_rgba())
            if sc:
                d.line(shifted + [shifted[0]], fill=sc.to_rgba(), width=lw, joint="curve")

        self._draw_with_clip(bbox, _render, needs_blend=blend)

        if self.record_svg:
            pstr = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in pts)
            f_attr = f'fill="{fc.to_hex()}" fill-opacity="{fc.a/255:.3f}"' if fc else 'fill="none"'
            s_attr = (
                f'stroke="{sc.to_hex()}" stroke-opacity="{sc.a/255:.3f}" stroke-width="{lw}"'
                if sc else 'stroke="none"'
            )
            self._svg_elems.append(f'<polygon points="{pstr}" {f_attr} {s_attr} />')

    def triangle(self, x1, y1, x2, y2, x3, y3, fill=None, stroke=None, stroke_width=1.0):
        self.polygon([[x1, y1], [x2, y2], [x3, y3]], fill=fill, stroke=stroke, stroke_width=stroke_width)

    def regular_polygon(self, cx, cy, r, sides=6, fill=None, stroke=None, stroke_width=1.0, angle_deg=-90):
        n = max(3, int(sides))
        base = math.radians(angle_deg)
        pts = [
            [cx + math.cos(base + math.tau * i / n) * r, cy + math.sin(base + math.tau * i / n) * r]
            for i in range(n)
        ]
        self.polygon(pts, fill=fill, stroke=stroke, stroke_width=stroke_width)

    def star(self, cx, cy, r_outer, r_inner, points=5, fill="#facc15", stroke=None, stroke_width=1.0, angle_deg=-90):
        n = max(3, int(points))
        base = math.radians(angle_deg)
        pts = []
        for i in range(n * 2):
            rr = r_outer if i % 2 == 0 else r_inner
            a = base + math.pi * i / n
            pts.append([cx + math.cos(a) * rr, cy + math.sin(a) * rr])
        self.polygon(pts, fill=fill, stroke=stroke, stroke_width=stroke_width)

    def bezier_quad(self, x0, y0, cx, cy, x1, y1, color="#ffffff", width=2.0, steps=28):
        pts = []
        for i in range(steps + 1):
            t = i / float(steps)
            mt = 1.0 - t
            px = mt * mt * x0 + 2 * mt * t * cx + t * t * x1
            py = mt * mt * y0 + 2 * mt * t * cy + t * t * y1
            pts.append([px, py])
        self.polyline(pts, color=color, width=width)

    def bezier_cubic(self, x0, y0, c1x, c1y, c2x, c2y, x1, y1, color="#ffffff", width=2.0, steps=36):
        pts = []
        for i in range(steps + 1):
            t = i / float(steps)
            mt = 1.0 - t
            px = mt ** 3 * x0 + 3 * mt ** 2 * t * c1x + 3 * mt * t ** 2 * c2x + t ** 3 * x1
            py = mt ** 3 * y0 + 3 * mt ** 2 * t * c1y + 3 * mt * t ** 2 * c2y + t ** 3 * y1
            pts.append([px, py])
        self.polyline(pts, color=color, width=width)

    # ----- Texto y métricas -----

    def measure_text(self, text_val, size=13, family="sans", bold=False):
        s = str(text_val)
        if not HAS_PIL:
            return Vec2(len(s) * size * 0.6, size * 1.2)
        font = _load_font(family, size, bold)
        bbox = self._draw.textbbox((0, 0), s, font=font)
        return Vec2(bbox[2] - bbox[0], max(size * 1.0, bbox[3] - bbox[1]))

    def text(self, x, y, text_val, color="#f1f5f9", size=13, family="sans", bold=False, align="left", valign="top"):
        c = self._color(color)
        if c is None or not HAS_PIL:
            return
        s = str(text_val)
        font = _load_font(family, size * self._transform.approx_scale(), bold)
        tx, ty = self._transform.apply(x, y)
        bbox = self._draw.textbbox((0, 0), s, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]

        dx = tx - bbox[0]
        if align == "center":
            dx = tx - tw * 0.5 - bbox[0]
        elif align == "right":
            dx = tx - tw - bbox[0]

        dy = ty - bbox[1]
        if valign == "middle" or valign == "center":
            dy = ty - th * 0.5 - bbox[1]
        elif valign == "bottom":
            dy = ty - th - bbox[1]

        tbbox = (dx - 2, dy - 2, dx + tw + 4, dy + th + 4)
        self._draw_with_clip(
            tbbox,
            lambda d, ox, oy: d.text((dx - ox, dy - oy), s, font=font, fill=c.to_rgba()),
            needs_blend=(c.a < 255),
        )

        if self.record_svg:
            anchor = {"left": "start", "center": "middle", "right": "end"}.get(align, "start")
            weight = "bold" if bold else "normal"
            self._svg_elems.append(
                f'<text x="{tx:.2f}" y="{ty + th * 0.85:.2f}" fill="{c.to_hex()}" fill-opacity="{c.a/255:.3f}" '
                f'font-family="{html.escape(str(family))}" font-size="{int(size)}" font-weight="{weight}" '
                f'text-anchor="{anchor}">{html.escape(s)}</text>'
            )

    def text_wrapped(self, x, y, max_width, text_val, color="#f1f5f9", size=13, family="sans", bold=False, line_height=1.35):
        words = str(text_val).split(" ")
        lines = []
        current = ""
        for w in words:
            trial = w if not current else current + " " + w
            if self.measure_text(trial, size, family, bold).x <= max_width or not current:
                current = trial
            else:
                lines.append(current)
                current = w
        if current:
            lines.append(current)
        cy = y
        step = size * line_height
        for ln in lines:
            self.text(x, cy, ln, color=color, size=size, family=family, bold=bold)
            cy += step
        return cy - y

    # ----- Imágenes / superficies -----

    def blit_pil(self, pil_img, x, y):
        if not HAS_PIL:
            return
        ix, iy = int(round(x)), int(round(y))
        if self._opacity < 0.999:
            img = pil_img.copy()
            r, g, b, a = img.split()
            a = a.point(lambda p: int(p * self._opacity))
            img = Image.merge("RGBA", (r, g, b, a))
        else:
            img = pil_img
        if self._clip is None:
            self.surface.image.alpha_composite(img, (ix, iy))
        else:
            cx1, cy1, cx2, cy2 = self._clip_bounds()
            x1 = max(cx1, ix)
            y1 = max(cy1, iy)
            x2 = min(cx2, ix + img.width)
            y2 = min(cy2, iy + img.height)
            if x2 > x1 and y2 > y1:
                crop = img.crop((x1 - ix, y1 - iy, x2 - ix, y2 - iy))
                self.surface.image.alpha_composite(crop, (x1, y1))

    def image(self, surf, x, y, w=None, h=None):
        if not HAS_PIL or surf is None or surf.image is None:
            return
        img = surf.image
        if w is not None and h is not None:
            img = img.resize((max(1, int(w)), max(1, int(h))), Image.Resampling.LANCZOS)
        tx, ty = self._transform.apply(x, y)
        self.blit_pil(img, tx, ty)

    def grid(self, spacing=40, color="rgba(148,163,184,0.12)", width=1.0, major_every=4, major_color="rgba(148,163,184,0.25)"):
        sp = max(4, float(spacing))
        i = 0
        x = 0.0
        while x <= self.width:
            col = major_color if (major_every > 0 and i % major_every == 0) else color
            self.line(x, 0, x, self.height, col, width)
            x += sp
            i += 1
        j = 0
        y = 0.0
        while y <= self.height:
            col = major_color if (major_every > 0 and j % major_every == 0) else color
            self.line(0, y, self.width, y, col, width)
            y += sp
            j += 1

    # ----- Exportación -----

    def save_png(self, path):
        return self.surface.save(path)

    def save_image(self, path):
        return self.surface.save(path)

    def to_svg(self):
        body = "\n  ".join(self._svg_elems)
        return (
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{self.height}" '
            f'viewBox="0 0 {self.width} {self.height}">\n  {body}\n</svg>\n'
        )

    def save_svg(self, path):
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.to_svg())
        return os.path.abspath(path)


# =====================================================================
# 5. CÁMARA 2D Y SISTEMA DE PARTÍCULAS
# =====================================================================

class Camera2D:
    def __init__(self, x=0.0, y=0.0, zoom=1.0, rotation=0.0):
        self.x = float(x)
        self.y = float(y)
        self.zoom = max(0.05, float(zoom))
        self.rotation = float(rotation)
        self._shake_t = 0.0
        self._shake_mag = 0.0

    def shake(self, magnitude=6.0, duration=0.25):
        self._shake_mag = float(magnitude)
        self._shake_t = float(duration)

    def update(self, dt):
        if self._shake_t > 0:
            self._shake_t = max(0.0, self._shake_t - float(dt))

    def begin(self, canvas):
        canvas.save()
        sx = sy = 0.0
        if self._shake_t > 0:
            sx = random.uniform(-self._shake_mag, self._shake_mag)
            sy = random.uniform(-self._shake_mag, self._shake_mag)
        canvas.translate(canvas.width * 0.5 + sx, canvas.height * 0.5 + sy)
        canvas.rotate(self.rotation)
        canvas.scale(self.zoom, self.zoom)
        canvas.translate(-self.x, -self.y)

    def end(self, canvas):
        canvas.restore()


class ParticleEmitter:
    """Sistema de partículas 2D con gravedad, fricción, escala y gradiente de color."""

    def __init__(self, max_particles=400):
        self.max_particles = int(max_particles)
        self.particles = []

    def emit(self, x, y, count=12, color_start="#f59e0b", color_end="#ef4444",
             speed_min=30.0, speed_max=140.0, life_min=0.4, life_max=1.1,
             size_min=3.0, size_max=8.0, angle_min=0.0, angle_max=math.tau, gravity=120.0):
        c1 = Color.parse(color_start)
        c2 = Color.parse(color_end)
        for _ in range(int(count)):
            if len(self.particles) >= self.max_particles:
                break
            ang = random.uniform(angle_min, angle_max)
            spd = random.uniform(speed_min, speed_max)
            life = random.uniform(life_min, life_max)
            self.particles.append({
                "x": float(x),
                "y": float(y),
                "vx": math.cos(ang) * spd,
                "vy": math.sin(ang) * spd,
                "life": life,
                "max_life": life,
                "size": random.uniform(size_min, size_max),
                "c1": c1,
                "c2": c2,
                "g": float(gravity),
            })

    def update(self, dt):
        dt = float(dt)
        alive = []
        for p in self.particles:
            p["life"] -= dt
            if p["life"] > 0:
                p["vy"] += p["g"] * dt
                p["x"] += p["vx"] * dt
                p["y"] += p["vy"] * dt
                alive.append(p)
        self.particles = alive

    def draw(self, canvas):
        for p in self.particles:
            t = 1.0 - max(0.0, p["life"] / p["max_life"])
            col = p["c1"].mix(p["c2"], t)
            alpha = max(0.0, 1.0 - t)
            r = max(1.0, p["size"] * (1.0 - t * 0.65))
            canvas.circle(p["x"], p["y"], r, fill=col.with_alpha(alpha))

    def count(self):
        return len(self.particles)

    def clear(self):
        self.particles.clear()


# =====================================================================
# 6. NAMESPACE `gfx` PARA SCRIPT
# =====================================================================

class GfxNamespace:
    Surface = Surface
    Canvas2D = Canvas2D
    Camera2D = Camera2D
    ParticleEmitter = ParticleEmitter

    def has_pillow(self):
        return HAS_PIL

    def canvas(self, width=800, height=600, bg="#0f172a", record_svg=False):
        return Canvas2D(width, height, bg=bg, record_svg=record_svg)

    def surface(self, width, height, bg=None):
        return Surface(width, height, bg=bg)

    def load_image(self, path):
        return Surface.load(path)

    def camera(self, x=0.0, y=0.0, zoom=1.0, rotation=0.0):
        return Camera2D(x, y, zoom, rotation)

    def particles(self, max_particles=400):
        return ParticleEmitter(max_particles)
