"""
script_gui.core
===============
Tipos base, matemáticas vectoriales/matriciales, gestión de color,
animación/easing, contenedor de estado reactivo y utilidades de datos
para el lenguaje Script.

Nota de compatibilidad con Script:
Ningún nombre público usa palabras reservadas del lenguaje
(var, fn, struct, if, else, or, while, true, false, return,
string, integer, float).
"""

import math
import os
import random
import time
import json


# =====================================================================
# 1. VECTORES Y GEOMETRÍA
# =====================================================================

class Vec2:
    __slots__ = ("x", "y")

    def __init__(self, x=0.0, y=0.0):
        self.x = float(x)
        self.y = float(y)

    def copy(self):
        return Vec2(self.x, self.y)

    def add(self, other):
        return Vec2(self.x + other.x, self.y + other.y)

    def sub(self, other):
        return Vec2(self.x - other.x, self.y - other.y)

    def scale(self, s):
        return Vec2(self.x * s, self.y * s)

    def mul(self, other):
        if isinstance(other, Vec2):
            return Vec2(self.x * other.x, self.y * other.y)
        return Vec2(self.x * other, self.y * other)

    def div(self, s):
        return Vec2(self.x / s, self.y / s) if s != 0 else Vec2(0.0, 0.0)

    def dot(self, other):
        return self.x * other.x + self.y * other.y

    def cross(self, other):
        return self.x * other.y - self.y * other.x

    def length(self):
        return math.hypot(self.x, self.y)

    def length_sq(self):
        return self.x * self.x + self.y * self.y

    def distance(self, other):
        return math.hypot(self.x - other.x, self.y - other.y)

    def normalized(self):
        ln = self.length()
        if ln == 0:
            return Vec2(0.0, 0.0)
        return Vec2(self.x / ln, self.y / ln)

    def rotate(self, radians):
        c = math.cos(radians)
        s = math.sin(radians)
        return Vec2(self.x * c - self.y * s, self.x * s + self.y * c)

    def perp(self):
        return Vec2(-self.y, self.x)

    def angle(self):
        return math.atan2(self.y, self.x)

    def lerp(self, other, t):
        return Vec2(self.x + (other.x - self.x) * t, self.y + (other.y - self.y) * t)

    def clamp_length(self, max_len):
        ln = self.length()
        if ln > max_len and ln > 0:
            return self.scale(max_len / ln)
        return self.copy()

    def to_list(self):
        return [self.x, self.y]

    def __add__(self, o): return self.add(o)
    def __sub__(self, o): return self.sub(o)
    def __mul__(self, o): return self.mul(o)
    def __truediv__(self, o): return self.div(o)
    def __neg__(self): return Vec2(-self.x, -self.y)
    def __repr__(self): return f"Vec2({self.x:.3f}, {self.y:.3f})"


class Vec3:
    __slots__ = ("x", "y", "z")

    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)

    def copy(self):
        return Vec3(self.x, self.y, self.z)

    def add(self, other):
        return Vec3(self.x + other.x, self.y + other.y, self.z + other.z)

    def sub(self, other):
        return Vec3(self.x - other.x, self.y - other.y, self.z - other.z)

    def scale(self, s):
        return Vec3(self.x * s, self.y * s, self.z * s)

    def mul(self, other):
        if isinstance(other, Vec3):
            return Vec3(self.x * other.x, self.y * other.y, self.z * other.z)
        return Vec3(self.x * other, self.y * other, self.z * other)

    def div(self, s):
        return Vec3(self.x / s, self.y / s, self.z / s) if s != 0 else Vec3()

    def dot(self, other):
        return self.x * other.x + self.y * other.y + self.z * other.z

    def cross(self, other):
        return Vec3(
            self.y * other.z - self.z * other.y,
            self.z * other.x - self.x * other.z,
            self.x * other.y - self.y * other.x,
        )

    def length(self):
        return math.sqrt(self.x * self.x + self.y * self.y + self.z * self.z)

    def distance(self, other):
        return self.sub(other).length()

    def normalized(self):
        ln = self.length()
        if ln == 0:
            return Vec3(0.0, 0.0, 0.0)
        return Vec3(self.x / ln, self.y / ln, self.z / ln)

    def lerp(self, other, t):
        return Vec3(
            self.x + (other.x - self.x) * t,
            self.y + (other.y - self.y) * t,
            self.z + (other.z - self.z) * t,
        )

    def rotate_x(self, rad):
        c, s = math.cos(rad), math.sin(rad)
        return Vec3(self.x, self.y * c - self.z * s, self.y * s + self.z * c)

    def rotate_y(self, rad):
        c, s = math.cos(rad), math.sin(rad)
        return Vec3(self.x * c + self.z * s, self.y, -self.x * s + self.z * c)

    def rotate_z(self, rad):
        c, s = math.cos(rad), math.sin(rad)
        return Vec3(self.x * c - self.y * s, self.x * s + self.y * c, self.z)

    def to_list(self):
        return [self.x, self.y, self.z]

    def __add__(self, o): return self.add(o)
    def __sub__(self, o): return self.sub(o)
    def __mul__(self, o): return self.mul(o)
    def __truediv__(self, o): return self.div(o)
    def __neg__(self): return Vec3(-self.x, -self.y, -self.z)
    def __repr__(self): return f"Vec3({self.x:.3f}, {self.y:.3f}, {self.z:.3f})"


class Rect:
    __slots__ = ("x", "y", "w", "h")

    def __init__(self, x=0.0, y=0.0, w=0.0, h=0.0):
        self.x = float(x)
        self.y = float(y)
        self.w = float(w)
        self.h = float(h)

    @property
    def left(self): return self.x
    @property
    def top(self): return self.y
    @property
    def right(self): return self.x + self.w
    @property
    def bottom(self): return self.y + self.h
    @property
    def cx(self): return self.x + self.w * 0.5
    @property
    def cy(self): return self.y + self.h * 0.5

    def copy(self):
        return Rect(self.x, self.y, self.w, self.h)

    def contains(self, px, py):
        return self.x <= px <= self.x + self.w and self.y <= py <= self.y + self.h

    def intersects(self, other):
        return not (
            self.right <= other.left
            or self.left >= other.right
            or self.bottom <= other.top
            or self.top >= other.bottom
        )

    def intersection(self, other):
        x1 = max(self.left, other.left)
        y1 = max(self.top, other.top)
        x2 = min(self.right, other.right)
        y2 = min(self.bottom, other.bottom)
        if x2 <= x1 or y2 <= y1:
            return Rect(x1, y1, 0, 0)
        return Rect(x1, y1, x2 - x1, y2 - y1)

    def inset(self, pad_x, pad_y=None):
        if pad_y is None:
            pad_y = pad_x
        return Rect(
            self.x + pad_x,
            self.y + pad_y,
            max(0.0, self.w - pad_x * 2),
            max(0.0, self.h - pad_y * 2),
        )

    def inflate(self, dx, dy=None):
        if dy is None:
            dy = dx
        return Rect(self.x - dx, self.y - dy, self.w + dx * 2, self.h + dy * 2)

    def translate(self, dx, dy):
        return Rect(self.x + dx, self.y + dy, self.w, self.h)

    def center(self):
        return Vec2(self.cx, self.cy)

    def to_list(self):
        return [self.x, self.y, self.w, self.h]

    def __repr__(self):
        return f"Rect({self.x:.1f}, {self.y:.1f}, {self.w:.1f}, {self.h:.1f})"


class Mat4:
    """Matriz 4x4 en orden fila-mayor para transformaciones 3D."""

    def __init__(self, m=None):
        if m is None:
            self.m = [
                1.0, 0.0, 0.0, 0.0,
                0.0, 1.0, 0.0, 0.0,
                0.0, 0.0, 1.0, 0.0,
                0.0, 0.0, 0.0, 1.0,
            ]
        else:
            self.m = [float(v) for v in m]

    @staticmethod
    def identity():
        return Mat4()

    @staticmethod
    def translation(tx, ty, tz):
        return Mat4([
            1, 0, 0, tx,
            0, 1, 0, ty,
            0, 0, 1, tz,
            0, 0, 0, 1,
        ])

    @staticmethod
    def scaling(sx, sy, sz):
        return Mat4([
            sx, 0, 0, 0,
            0, sy, 0, 0,
            0, 0, sz, 0,
            0, 0, 0, 1,
        ])

    @staticmethod
    def rotation_x(rad):
        c, s = math.cos(rad), math.sin(rad)
        return Mat4([
            1, 0, 0, 0,
            0, c, -s, 0,
            0, s, c, 0,
            0, 0, 0, 1,
        ])

    @staticmethod
    def rotation_y(rad):
        c, s = math.cos(rad), math.sin(rad)
        return Mat4([
            c, 0, s, 0,
            0, 1, 0, 0,
            -s, 0, c, 0,
            0, 0, 0, 1,
        ])

    @staticmethod
    def rotation_z(rad):
        c, s = math.cos(rad), math.sin(rad)
        return Mat4([
            c, -s, 0, 0,
            s, c, 0, 0,
            0, 0, 1, 0,
            0, 0, 0, 1,
        ])

    @staticmethod
    def rotation_euler(rx, ry, rz):
        return Mat4.rotation_z(rz).mul(Mat4.rotation_y(ry)).mul(Mat4.rotation_x(rx))

    @staticmethod
    def look_at(eye, target, up):
        z = eye.sub(target).normalized()
        x = up.cross(z).normalized()
        if x.length() == 0:
            x = Vec3(1, 0, 0)
        y = z.cross(x)
        return Mat4([
            x.x, x.y, x.z, -x.dot(eye),
            y.x, y.y, y.z, -y.dot(eye),
            z.x, z.y, z.z, -z.dot(eye),
            0, 0, 0, 1,
        ])

    def mul(self, other):
        a, b = self.m, other.m
        out = [0.0] * 16
        for r in range(4):
            r4 = r * 4
            for c in range(4):
                out[r4 + c] = (
                    a[r4] * b[c]
                    + a[r4 + 1] * b[4 + c]
                    + a[r4 + 2] * b[8 + c]
                    + a[r4 + 3] * b[12 + c]
                )
        return Mat4(out)

    def transform_point(self, v):
        m = self.m
        x = m[0] * v.x + m[1] * v.y + m[2] * v.z + m[3]
        y = m[4] * v.x + m[5] * v.y + m[6] * v.z + m[7]
        z = m[8] * v.x + m[9] * v.y + m[10] * v.z + m[11]
        w = m[12] * v.x + m[13] * v.y + m[14] * v.z + m[15]
        if w != 0 and w != 1:
            return Vec3(x / w, y / w, z / w)
        return Vec3(x, y, z)

    def transform_dir(self, v):
        m = self.m
        return Vec3(
            m[0] * v.x + m[1] * v.y + m[2] * v.z,
            m[4] * v.x + m[5] * v.y + m[6] * v.z,
            m[8] * v.x + m[9] * v.y + m[10] * v.z,
        )

    def __mul__(self, other):
        if isinstance(other, Mat4):
            return self.mul(other)
        if isinstance(other, Vec3):
            return self.transform_point(other)
        raise TypeError("Mat4 solo puede multiplicarse por Mat4 o Vec3")


class VecNamespace:
    Vec2 = Vec2
    Vec3 = Vec3
    Rect = Rect
    Mat4 = Mat4

    @staticmethod
    def v2(x=0.0, y=0.0):
        return Vec2(x, y)

    @staticmethod
    def v3(x=0.0, y=0.0, z=0.0):
        return Vec3(x, y, z)

    @staticmethod
    def rect(x=0.0, y=0.0, w=0.0, h=0.0):
        return Rect(x, y, w, h)

    @staticmethod
    def mat4():
        return Mat4.identity()


# =====================================================================
# 2. COLORES
# =====================================================================

NAMED_COLORS = {
    "transparent": (0, 0, 0, 0),
    "black": (0, 0, 0, 255),
    "white": (255, 255, 255, 255),
    "red": (239, 68, 68, 255),
    "crimson": (220, 38, 38, 255),
    "rose": (244, 63, 94, 255),
    "pink": (236, 72, 153, 255),
    "fuchsia": (217, 70, 239, 255),
    "purple": (168, 85, 247, 255),
    "violet": (139, 92, 246, 255),
    "indigo": (99, 102, 241, 255),
    "blue": (59, 130, 246, 255),
    "sky": (14, 165, 233, 255),
    "cyan": (6, 182, 212, 255),
    "teal": (20, 184, 166, 255),
    "emerald": (16, 185, 129, 255),
    "green": (34, 197, 94, 255),
    "lime": (132, 204, 22, 255),
    "yellow": (234, 179, 8, 255),
    "amber": (245, 158, 11, 255),
    "orange": (249, 115, 22, 255),
    "slate": (100, 116, 139, 255),
    "gray": (107, 114, 128, 255),
    "zinc": (113, 113, 122, 255),
    "gold": (250, 204, 21, 255),
    "silver": (203, 213, 225, 255),
    "navy": (30, 58, 138, 255),
    "maroon": (127, 29, 29, 255),
    "brown": (120, 53, 15, 255),
    "coral": (251, 113, 133, 255),
    "mint": (110, 231, 183, 255),
}


def _clamp_byte(v):
    return max(0, min(255, int(round(v))))


def _hsl_to_rgb(h, s, l):
    h = h % 360.0
    s = max(0.0, min(1.0, s))
    l = max(0.0, min(1.0, l))
    c = (1.0 - abs(2.0 * l - 1.0)) * s
    x = c * (1.0 - abs((h / 60.0) % 2.0 - 1.0))
    m = l - c * 0.5
    if h < 60:
        r, g, b = c, x, 0
    elif h < 120:
        r, g, b = x, c, 0
    elif h < 180:
        r, g, b = 0, c, x
    elif h < 240:
        r, g, b = 0, x, c
    elif h < 300:
        r, g, b = x, 0, c
    else:
        r, g, b = c, 0, x
    return (
        _clamp_byte((r + m) * 255),
        _clamp_byte((g + m) * 255),
        _clamp_byte((b + m) * 255),
    )


def _rgb_to_hsl(r, g, b):
    r, g, b = r / 255.0, g / 255.0, b / 255.0
    mx, mn = max(r, g, b), min(r, g, b)
    d = mx - mn
    l = (mx + mn) * 0.5
    if d == 0:
        return (0.0, 0.0, l)
    s = d / (1.0 - abs(2.0 * l - 1.0))
    if mx == r:
        h = 60.0 * (((g - b) / d) % 6.0)
    elif mx == g:
        h = 60.0 * ((b - r) / d + 2.0)
    else:
        h = 60.0 * ((r - g) / d + 4.0)
    return (h, s, l)


class Color:
    """Color RGBA inmutable con utilidades de conversión y mezcla."""
    __slots__ = ("r", "g", "b", "a")

    def __init__(self, r=0, g=0, b=0, a=255):
        self.r = _clamp_byte(r)
        self.g = _clamp_byte(g)
        self.b = _clamp_byte(b)
        self.a = _clamp_byte(a)

    @staticmethod
    def parse(value):
        if value is None:
            return None
        if isinstance(value, Color):
            return value
        if isinstance(value, (tuple, list)):
            if len(value) == 3:
                return Color(value[0], value[1], value[2], 255)
            if len(value) == 4:
                a = value[3]
                if isinstance(a, float) and 0.0 <= a <= 1.0:
                    a = a * 255
                return Color(value[0], value[1], value[2], a)
        if isinstance(value, str):
            s = value.strip().lower()
            if s in ("none", ""):
                return None
            if s in NAMED_COLORS:
                return Color(*NAMED_COLORS[s])
            if s.startswith("#"):
                hx = s[1:]
                if len(hx) == 3:
                    return Color(int(hx[0] * 2, 16), int(hx[1] * 2, 16), int(hx[2] * 2, 16), 255)
                if len(hx) == 4:
                    return Color(int(hx[0] * 2, 16), int(hx[1] * 2, 16), int(hx[2] * 2, 16), int(hx[3] * 2, 16))
                if len(hx) == 6:
                    return Color(int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16), 255)
                if len(hx) == 8:
                    return Color(int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16), int(hx[6:8], 16))
            if s.startswith("rgba(") and s.endswith(")"):
                parts = [p.strip() for p in s[5:-1].split(",")]
                a = float(parts[3])
                if a <= 1.0:
                    a *= 255.0
                return Color(float(parts[0]), float(parts[1]), float(parts[2]), a)
            if s.startswith("rgb(") and s.endswith(")"):
                parts = [p.strip() for p in s[4:-1].split(",")]
                return Color(float(parts[0]), float(parts[1]), float(parts[2]), 255)
            if s.startswith("hsl(") and s.endswith(")"):
                parts = [p.strip().rstrip("%") for p in s[4:-1].split(",")]
                h = float(parts[0])
                sat = float(parts[1]) / (100.0 if float(parts[1]) > 1 else 1.0)
                lit = float(parts[2]) / (100.0 if float(parts[2]) > 1 else 1.0)
                r, g, b = _hsl_to_rgb(h, sat, lit)
                return Color(r, g, b, 255)
        raise ValueError(f"Color inválido: {value!r}")

    def to_rgb(self):
        return (self.r, self.g, self.b)

    def to_rgba(self):
        return (self.r, self.g, self.b, self.a)

    def to_hex(self):
        return f"#{self.r:02x}{self.g:02x}{self.b:02x}"

    def to_hex_rgba(self):
        return f"#{self.r:02x}{self.g:02x}{self.b:02x}{self.a:02x}"

    def to_hsl(self):
        return _rgb_to_hsl(self.r, self.g, self.b)

    def with_alpha(self, alpha):
        if isinstance(alpha, float) and 0.0 <= alpha <= 1.0:
            return Color(self.r, self.g, self.b, alpha * 255.0)
        return Color(self.r, self.g, self.b, alpha)

    def lighten(self, amount=0.15):
        h, s, l = self.to_hsl()
        r, g, b = _hsl_to_rgb(h, s, min(1.0, l + amount))
        return Color(r, g, b, self.a)

    def darken(self, amount=0.15):
        h, s, l = self.to_hsl()
        r, g, b = _hsl_to_rgb(h, s, max(0.0, l - amount))
        return Color(r, g, b, self.a)

    def saturate(self, amount=0.15):
        h, s, l = self.to_hsl()
        r, g, b = _hsl_to_rgb(h, min(1.0, s + amount), l)
        return Color(r, g, b, self.a)

    def invert(self):
        return Color(255 - self.r, 255 - self.g, 255 - self.b, self.a)

    def complement(self):
        h, s, l = self.to_hsl()
        r, g, b = _hsl_to_rgb((h + 180.0) % 360.0, s, l)
        return Color(r, g, b, self.a)

    def mix(self, other, t=0.5):
        o = Color.parse(other)
        t = max(0.0, min(1.0, float(t)))
        return Color(
            self.r + (o.r - self.r) * t,
            self.g + (o.g - self.g) * t,
            self.b + (o.b - self.b) * t,
            self.a + (o.a - self.a) * t,
        )

    def scale_rgb(self, factor):
        return Color(self.r * factor, self.g * factor, self.b * factor, self.a)

    def luminance(self):
        return (0.2126 * self.r + 0.7152 * self.g + 0.0722 * self.b) / 255.0

    def contrast_text(self, dark="#0f172a", light="#f8fafc"):
        return dark if self.luminance() > 0.56 else light

    def __repr__(self):
        if self.a == 255:
            return self.to_hex()
        return f"rgba({self.r},{self.g},{self.b},{self.a / 255.0:.2f})"


def blend_over(dst, src):
    """Compone src sobre dst con alpha blending estándar."""
    sa = src.a / 255.0
    da = dst.a / 255.0
    out_a = sa + da * (1.0 - sa)
    if out_a <= 0:
        return Color(0, 0, 0, 0)
    r = (src.r * sa + dst.r * da * (1.0 - sa)) / out_a
    g = (src.g * sa + dst.g * da * (1.0 - sa)) / out_a
    b = (src.b * sa + dst.b * da * (1.0 - sa)) / out_a
    return Color(r, g, b, out_a * 255.0)


class ColorsNamespace:
    def rgb(self, r, g, b):
        return Color(r, g, b, 255)

    def rgba(self, r, g, b, a=1.0):
        if isinstance(a, float) and a <= 1.0:
            a = a * 255.0
        return Color(r, g, b, a)

    def hsl(self, h, s, l, a=1.0):
        sat = s / 100.0 if s > 1 else s
        lit = l / 100.0 if l > 1 else l
        r, g, b = _hsl_to_rgb(h, sat, lit)
        alpha = a * 255.0 if isinstance(a, float) and a <= 1.0 else a
        return Color(r, g, b, alpha)

    def hex_color(self, value):
        return Color.parse(value)

    def parse(self, value):
        return Color.parse(value)

    def mix(self, c1, c2, t=0.5):
        return Color.parse(c1).mix(Color.parse(c2), t)

    def alpha(self, c, a):
        return Color.parse(c).with_alpha(a)

    def lighten(self, c, amount=0.15):
        return Color.parse(c).lighten(amount)

    def darken(self, c, amount=0.15):
        return Color.parse(c).darken(amount)

    def saturate(self, c, amount=0.15):
        return Color.parse(c).saturate(amount)

    def contrast(self, c, dark="#0f172a", light="#f8fafc"):
        return Color.parse(c).contrast_text(dark, light)

    def gradient_step(self, stops, t):
        if not stops:
            return Color(0, 0, 0, 255)
        t = max(0.0, min(1.0, float(t)))
        if len(stops) == 1:
            return Color.parse(stops[0])
        scaled = t * (len(stops) - 1)
        idx = min(int(scaled), len(stops) - 2)
        frac = scaled - idx
        return Color.parse(stops[idx]).mix(Color.parse(stops[idx + 1]), frac)

    def names(self):
        return sorted(NAMED_COLORS.keys())

    # Paleta rápida de constantes
    transparent = "transparent"
    black = "#000000"
    white = "#ffffff"
    red = "#ef4444"
    rose = "#f43f5e"
    pink = "#ec4899"
    purple = "#a855f7"
    violet = "#8b5cf6"
    indigo = "#6366f1"
    blue = "#3b82f6"
    sky = "#0ea5e9"
    cyan = "#06b6d4"
    teal = "#14b8a6"
    emerald = "#10b981"
    green = "#22c55e"
    lime = "#84cc16"
    yellow = "#eab308"
    amber = "#f59e0b"
    orange = "#f97316"
    slate = "#64748b"
    gray = "#6b7280"
    gold = "#facc15"
    silver = "#cbd5e1"


# =====================================================================
# 3. MATEMÁTICAS Y RUIDO PROCEDURAL
# =====================================================================

class MathX:
    pi = math.pi
    tau = math.tau
    e = math.e

    def __init__(self):
        self._rng = random.Random()

    def sin(self, x): return math.sin(x)
    def cos(self, x): return math.cos(x)
    def tan(self, x): return math.tan(x)
    def asin(self, x): return math.asin(max(-1.0, min(1.0, x)))
    def acos(self, x): return math.acos(max(-1.0, min(1.0, x)))
    def atan(self, x): return math.atan(x)
    def atan2(self, y, x): return math.atan2(y, x)
    def sqrt(self, x): return math.sqrt(max(0.0, x))
    def abs(self, x): return abs(x)
    def floor(self, x): return math.floor(x)
    def ceil(self, x): return math.ceil(x)
    def round(self, x, n=0): return round(x, int(n)) if n else int(round(x))
    def min(self, a, b): return a if a < b else b
    def max(self, a, b): return a if a > b else b
    def clamp(self, x, lo, hi): return lo if x < lo else (hi if x > hi else x)
    def lerp(self, a, b, t): return a + (b - a) * t
    def inv_lerp(self, a, b, v): return 0.0 if b == a else (v - a) / (b - a)
    def remap(self, v, a1, b1, a2, b2): return a2 + (b2 - a2) * self.inv_lerp(a1, b1, v)
    def smoothstep(self, edge0, edge1, x):
        t = self.clamp(self.inv_lerp(edge0, edge1, x), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)
    def mod(self, a, b): return a % b
    def pow(self, a, b): return math.pow(a, b)
    def exp(self, x): return math.exp(x)
    def log(self, x): return math.log(max(1e-12, x))
    def deg(self, r): return math.degrees(r)
    def rad(self, d): return math.radians(d)
    def hypot(self, x, y): return math.hypot(x, y)
    def sign(self, x): return 1 if x > 0 else (-1 if x < 0 else 0)
    def fract(self, x): return x - math.floor(x)
    def ping_pong(self, t, length):
        m = t % (length * 2.0)
        return m if m <= length else (length * 2.0 - m)

    def rand_seed(self, seed):
        self._rng.seed(seed)

    def rand(self):
        return self._rng.random()

    def rand_range(self, lo, hi):
        return self._rng.uniform(lo, hi)

    def rand_int(self, lo, hi):
        return self._rng.randint(int(lo), int(hi))

    def rand_choice(self, items):
        return self._rng.choice(items) if items else None

    def _hash2(self, ix, iy, seed=0):
        n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFFFF) / float(0xFFFFFF)

    def noise2d(self, x, y, seed=0):
        ix, iy = math.floor(x), math.floor(y)
        fx, fy = x - ix, y - iy
        ux = fx * fx * (3.0 - 2.0 * fx)
        uy = fy * fy * (3.0 - 2.0 * fy)
        a = self._hash2(ix, iy, seed)
        b = self._hash2(ix + 1, iy, seed)
        c = self._hash2(ix, iy + 1, seed)
        d = self._hash2(ix + 1, iy + 1, seed)
        return a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy

    def fbm2d(self, x, y, octaves=4, seed=0):
        val = 0.0
        amp = 0.5
        freq = 1.0
        norm = 0.0
        for i in range(int(octaves)):
            val += amp * self.noise2d(x * freq, y * freq, seed + i * 31)
            norm += amp
            amp *= 0.5
            freq *= 2.0
        return val / norm if norm else 0.0


# =====================================================================
# 4. ANIMACIÓN Y EASING
# =====================================================================

def _ease_out_bounce(t):
    n1, d1 = 7.5625, 2.75
    if t < 1 / d1:
        return n1 * t * t
    elif t < 2 / d1:
        t -= 1.5 / d1
        return n1 * t * t + 0.75
    elif t < 2.5 / d1:
        t -= 2.25 / d1
        return n1 * t * t + 0.9375
    else:
        t -= 2.625 / d1
        return n1 * t * t + 0.984375


EASINGS = {
    "linear": lambda t: t,
    "ease_in_quad": lambda t: t * t,
    "ease_out_quad": lambda t: 1.0 - (1.0 - t) * (1.0 - t),
    "ease_in_out_quad": lambda t: 2 * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 2) / 2,
    "ease_in_cubic": lambda t: t * t * t,
    "ease_out_cubic": lambda t: 1.0 - (1.0 - t) ** 3,
    "ease_in_out_cubic": lambda t: 4 * t ** 3 if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2,
    "ease_in_sine": lambda t: 1.0 - math.cos((t * math.pi) / 2.0),
    "ease_out_sine": lambda t: math.sin((t * math.pi) / 2.0),
    "ease_in_out_sine": lambda t: -(math.cos(math.pi * t) - 1.0) / 2.0,
    "ease_in_back": lambda t: 2.70158 * t ** 3 - 1.70158 * t ** 2,
    "ease_out_back": lambda t: 1.0 + 2.70158 * (t - 1.0) ** 3 + 1.70158 * (t - 1.0) ** 2,
    "ease_out_bounce": _ease_out_bounce,
    "ease_out_elastic": lambda t: 0.0 if t == 0 else (
        1.0 if t == 1 else (2.0 ** (-10.0 * t)) * math.sin((t * 10.0 - 0.75) * (2.0 * math.pi / 3.0)) + 1.0
    ),
}


class Tween:
    def __init__(self, start, end, duration=1.0, easing="ease_out_cubic", on_update=None, on_done=None, loop=False, yoyo=False):
        self.start = float(start)
        self.end = float(end)
        self.duration = max(1e-6, float(duration))
        self.easing_name = easing
        self.easing = EASINGS.get(easing, EASINGS["linear"])
        self.on_update = on_update
        self.on_done = on_done
        self.loop = loop
        self.yoyo = yoyo
        self.elapsed = 0.0
        self.value = self.start
        self.finished = False
        self._dir = 1.0

    def update(self, dt):
        if self.finished:
            return self.value
        self.elapsed += float(dt) * self._dir
        if self.elapsed >= self.duration:
            if self.loop:
                if self.yoyo:
                    self.elapsed = self.duration
                    self._dir = -1.0
                else:
                    self.elapsed = self.elapsed % self.duration
            else:
                self.elapsed = self.duration
                self.finished = True
        elif self.elapsed <= 0.0 and self._dir < 0:
            self.elapsed = 0.0
            self._dir = 1.0
        t = max(0.0, min(1.0, self.elapsed / self.duration))
        e = self.easing(t)
        self.value = self.start + (self.end - self.start) * e
        if self.on_update:
            self.on_update(self.value)
        if self.finished and self.on_done:
            self.on_done()
        return self.value

    def reset(self):
        self.elapsed = 0.0
        self.value = self.start
        self.finished = False
        self._dir = 1.0


class Spring:
    """Resorte amortiguado para transiciones suaves de interfaz."""

    def __init__(self, value=0.0, stiffness=180.0, damping=20.0):
        self.value = float(value)
        self.target = float(value)
        self.velocity = 0.0
        self.stiffness = float(stiffness)
        self.damping = float(damping)

    def set_target(self, target):
        self.target = float(target)

    def update(self, dt):
        dt = min(float(dt), 0.05)
        force = (self.target - self.value) * self.stiffness
        accel = force - self.velocity * self.damping
        self.velocity += accel * dt
        self.value += self.velocity * dt
        return self.value


class AnimNamespace:
    def ease(self, name, t):
        fn = EASINGS.get(name, EASINGS["linear"])
        return fn(max(0.0, min(1.0, float(t))))

    def tween(self, start, end, duration=1.0, easing="ease_out_cubic", on_update=None, on_done=None, loop=False, yoyo=False):
        return Tween(start, end, duration, easing, on_update, on_done, loop, yoyo)

    def spring(self, value=0.0, stiffness=180.0, damping=20.0):
        return Spring(value, stiffness, damping)

    def easings(self):
        return sorted(EASINGS.keys())


# =====================================================================
# 5. SEÑALES Y ESTADO REACTIVO
# =====================================================================

class Signal:
    def __init__(self):
        self._handlers = []

    def on(self, fn):
        self._handlers.append(fn)
        return fn

    def off(self, fn):
        self._handlers = [h for h in self._handlers if h is not fn]

    def clear(self):
        self._handlers.clear()

    def emit(self, *args):
        for h in list(self._handlers):
            h(*args)


class State:
    """
    Contenedor mutable clave-valor con acceso por atributo y notificaciones.
    Especialmente útil en Script porque las funciones no tienen 'global'/'nonlocal'.
    """

    def __init__(self, initial=None):
        object.__setattr__(self, "_data", {})
        object.__setattr__(self, "_watchers", {})
        object.__setattr__(self, "_any_watchers", [])
        if isinstance(initial, dict):
            self._data.update(initial)

    def get(self, key, default=None):
        return self._data.get(key, default)

    def set(self, key, value):
        old = self._data.get(key)
        self._data[key] = value
        if old != value:
            for fn in list(self._watchers.get(key, [])):
                fn(value, old)
            for fn in list(self._any_watchers):
                fn(key, value, old)
        return value

    def inc(self, key, delta=1):
        return self.set(key, self._data.get(key, 0) + delta)

    def dec(self, key, delta=1):
        return self.set(key, self._data.get(key, 0) - delta)

    def toggle(self, key):
        return self.set(key, not bool(self._data.get(key, False)))

    def has(self, key):
        return key in self._data

    def keys(self):
        return list(self._data.keys())

    def to_dict(self):
        return dict(self._data)

    def watch(self, key, fn):
        self._watchers.setdefault(key, []).append(fn)
        return fn

    def watch_all(self, fn):
        self._any_watchers.append(fn)
        return fn

    def __getattr__(self, name):
        data = object.__getattribute__(self, "_data")
        if name in data:
            return data[name]
        raise AttributeError(f"State no tiene la clave '{name}'")

    def __setattr__(self, name, value):
        if name in ("_data", "_watchers", "_any_watchers"):
            object.__setattr__(self, name, value)
        else:
            self.set(name, value)

    def __getitem__(self, key):
        return self._data[key]

    def __setitem__(self, key, value):
        self.set(key, value)

    def __repr__(self):
        return f"State({self._data!r})"


# =====================================================================
# 6. UTILIDADES DE DATOS, CADENAS, LÓGICA Y ARCHIVOS PARA SCRIPT
# =====================================================================

class DSNamespace:
    # Listas
    def list_new(self): return []
    def push(self, arr, val):
        arr.append(val)
        return arr
    def pop(self, arr): return arr.pop() if arr else None
    def insert(self, arr, idx, val):
        arr.insert(int(idx), val)
        return arr
    def remove_at(self, arr, idx): return arr.pop(int(idx))
    def length(self, x): return len(x)
    def clear(self, arr):
        arr.clear()
        return arr
    def slice_list(self, arr, start, end=None):
        return arr[int(start):] if end is None else arr[int(start):int(end)]
    def sort_list(self, arr, reverse=False):
        return sorted(arr, reverse=bool(reverse))
    def reverse_list(self, arr):
        return list(reversed(arr))
    def contains(self, container, item):
        return item in container
    def index_of(self, arr, item):
        try:
            return arr.index(item)
        except ValueError:
            return -1
    def range_list(self, start, end=None, step=1):
        if end is None:
            return list(range(int(start)))
        return list(range(int(start), int(end), int(step)))

    # Mapas / diccionarios
    def map_new(self): return {}
    def map_get(self, m, k, default=None): return m.get(k, default)
    def map_set(self, m, k, v):
        m[k] = v
        return m
    def map_has(self, m, k): return k in m
    def map_keys(self, m): return list(m.keys())
    def map_values(self, m): return list(m.values())
    def map_del(self, m, k):
        m.pop(k, None)
        return m

    # Cadenas
    def str_len(self, s): return len(str(s))
    def str_sub(self, s, start, end=None):
        s = str(s)
        return s[int(start):] if end is None else s[int(start):int(end)]
    def str_upper(self, s): return str(s).upper()
    def str_lower(self, s): return str(s).lower()
    def str_trim(self, s): return str(s).strip()
    def str_split(self, s, sep=" "): return str(s).split(sep)
    def str_join(self, arr, sep=""): return sep.join(str(x) for x in arr)
    def str_replace(self, s, old, new): return str(s).replace(old, new)
    def str_contains(self, s, sub): return str(sub) in str(s)
    def str_starts(self, s, prefix): return str(s).startswith(str(prefix))
    def str_ends(self, s, suffix): return str(s).endswith(str(suffix))
    def fmt_num(self, val, decimals=2):
        return f"{float(val):.{int(decimals)}f}"
    def fmt_currency(self, val, symbol="$"):
        return f"{symbol}{float(val):,.2f}"

    # Conversiones y utilidades
    def to_str(self, v): return str(v)
    def to_int(self, v): return int(v)
    def to_num(self, v): return float(v)
    def to_bool(self, v): return bool(v)
    def is_none(self, v): return v is None
    def none(self): return None
    def type_name(self, v): return type(v).__name__

    # Operadores lógicos (Script no tiene &&, ||, ! ni and/or/not)
    def land(self, a, b): return bool(a) and bool(b)
    def lor(self, a, b): return bool(a) or bool(b)
    def lnot(self, a): return not bool(a)
    def cond(self, test, a, b): return a if test else b

    # Tiempo y consola
    def time_s(self): return time.time()
    def time_ms(self): return int(time.time() * 1000)
    def sleep_ms(self, ms): time.sleep(max(0, ms) / 1000.0)
    def print_out(self, *args):
        print(*args)

    # Archivos y JSON
    def read_file(self, path):
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    def write_file(self, path, content):
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(str(content))
        return True

    def file_exists(self, path):
        return os.path.exists(path)

    def json_parse(self, text):
        return json.loads(text)

    def json_dump(self, data, indent=2):
        return json.dumps(data, indent=indent, ensure_ascii=False)
