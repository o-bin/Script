"""
script_gui
==========
Librería completa de interfaces gráficas y renderizado 2D/3D para Script.

Namespaces expuestos en el entorno de ejecución `.script`:
- `gui`    : Ventanas, bucle de eventos, estado reactivo, temas y modo headless.
- `gfx`    : Motor de renderizado 2D (Canvas2D, Surface, Camera2D, partículas, SVG/PNG).
- `gfx3d`  : Motor de renderizado 3D (Scene3D, Camera3D, Mesh3D, primitivas, OBJ).
- `ui`     : Kit completo de widgets retenidos, layouts y gráficos de datos.
- `colors` : Conversión, mezcla y paleta de colores RGBA/HSL/HEX.
- `mathx`  : Funciones matemáticas, trigonometría, RNG y ruido procedural.
- `vec`    : Constructores de Vec2, Vec3, Rect y Mat4.
- `anim`   : Funciones de easing, Tween y Spring.
- `ds`     : Utilidades de listas, mapas, cadenas, lógica, tiempo y archivos.
"""

from .core import (
    AnimNamespace,
    Color,
    ColorsNamespace,
    DSNamespace,
    Mat4,
    MathX,
    Rect,
    Signal,
    State,
    Vec2,
    Vec3,
    VecNamespace,
)
from .renderer import Camera2D, Canvas2D, GfxNamespace, ParticleEmitter, Surface
from .renderer3d import Camera3D, Gfx3DNamespace, Mesh3D, Scene3D
from .theme import Theme, get_theme, list_themes
from .widgets import UINamespace, Widget
from .window import GuiNamespace, Window, configure

__all__ = [
    "inject_into_globals",
    "configure",
    "Window",
    "Canvas2D",
    "Surface",
    "Camera2D",
    "ParticleEmitter",
    "Scene3D",
    "Camera3D",
    "Mesh3D",
    "Theme",
    "get_theme",
    "list_themes",
    "Widget",
    "State",
    "Signal",
    "Color",
    "Vec2",
    "Vec3",
    "Rect",
    "Mat4",
]


def inject_into_globals(env, script_file=None, headless=None, screenshot=None, max_frames=None):
    """Inyecta los namespaces de `script_gui` en el diccionario global del intérprete."""
    import os

    if headless is not None or screenshot is not None or max_frames is not None:
        configure(headless=headless, screenshot=screenshot, max_frames=max_frames)

    env.setdefault("gui", GuiNamespace())
    env.setdefault("gfx", GfxNamespace())
    env.setdefault("gfx3d", Gfx3DNamespace())
    env.setdefault("ui", UINamespace())
    env.setdefault("colors", ColorsNamespace())
    env.setdefault("mathx", MathX())
    env.setdefault("vec", VecNamespace())
    env.setdefault("anim", AnimNamespace())
    env.setdefault("ds", DSNamespace())

    if script_file is not None:
        abs_path = os.path.abspath(script_file)
        env["__script_file__"] = abs_path
        env["__script_dir__"] = os.path.dirname(abs_path)

    return env
