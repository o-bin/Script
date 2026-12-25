"""
script_gui.window
=================
Motor de ventanas, bucle de eventos y tiempo de ejecución gráfico.
Soporta:
- Ventana nativa interactiva (Tkinter + Pillow ImageTk) con eventos de
  ratón, rueda, teclado, redimensionamiento y cierre.
- Ventana virtual headless (para renderizado offline, CI y tests).
- Modo retenido (árbol de widgets con layout automático) e inmediato
  (callbacks on_update / on_draw).
- Notificaciones toast, modales, cambio de tema en vivo y capturas PNG/SVG.
"""

import os
import time
from .core import Color, Rect, Signal, State
from .renderer import Canvas2D, HAS_PIL
from .theme import get_theme, list_themes

try:
    import tkinter as tk
    from PIL import ImageTk
    HAS_TK = HAS_PIL
except ImportError:
    tk = None
    ImageTk = None
    HAS_TK = False


# Configuración global configurable desde CLI (`main.py`)
_GLOBAL_CONFIG = {
    "headless": False,
    "screenshot": None,
    "max_frames": None,
}


def configure(headless=None, screenshot=None, max_frames=None):
    if headless is not None:
        _GLOBAL_CONFIG["headless"] = bool(headless)
    if screenshot is not None:
        _GLOBAL_CONFIG["screenshot"] = screenshot
    if max_frames is not None:
        _GLOBAL_CONFIG["max_frames"] = int(max_frames)


class _Toast:
    def __init__(self, text_val, variant="info", duration=3.0):
        self.text_val = str(text_val)
        self.variant = variant
        self.life = float(duration)
        self.max_life = float(duration)


class Window:
    def __init__(self, title="Script App", width=960, height=640, theme="dark",
                 fps=60, headless=None, resizable=True, bg=None):
        self.title = str(title)
        self.width = max(160, int(width))
        self.height = max(120, int(height))
        self.theme = get_theme(theme)
        self.fps = max(1, int(fps))
        self.bg_override = bg
        self.resizable = bool(resizable)

        if headless is None:
            self.headless = bool(_GLOBAL_CONFIG["headless"]) or not HAS_TK
        else:
            self.headless = bool(headless)

        self.root_widget = None
        self.modals = []
        self.toasts = []
        self.canvas = Canvas2D(self.width, self.height, bg=self._bg())

        # Estado de entrada y tiempo
        self._keys_down = set()
        self._mouse_x = 0.0
        self._mouse_y = 0.0
        self._mouse_pressed = False
        self._hovered_widget = None
        self._focused_widget = None
        self._active_widget = None
        self.running = False
        self.frame_count = 0
        self.elapsed = 0.0
        self.dt = 1.0 / self.fps
        self._last_time = time.perf_counter()

        # Señales / callbacks
        self.on_draw_sig = Signal()
        self.on_update_sig = Signal()
        self.on_key_down_sig = Signal()
        self.on_key_up_sig = Signal()
        self.on_mouse_down_sig = Signal()
        self.on_mouse_up_sig = Signal()
        self.on_mouse_move_sig = Signal()
        self.on_resize_sig = Signal()
        self.on_close_sig = Signal()

        # Recursos Tkinter
        self._tk_root = None
        self._tk_label = None
        self._tk_photo = None

    def _bg(self):
        return self.bg_override if self.bg_override is not None else self.theme.bg

    # ----- Configuración y registro -----

    def set_title(self, title):
        self.title = str(title)
        if self._tk_root is not None:
            self._tk_root.title(self.title)
        return self

    def set_theme(self, theme_name):
        self.theme = get_theme(theme_name)
        return self

    def set_root(self, widget):
        self.root_widget = widget
        return self

    def add_modal(self, modal):
        if modal not in self.modals:
            self.modals.append(modal)
        return self

    def find(self, widget_id):
        if self.root_widget is not None:
            found = self.root_widget.find(widget_id)
            if found is not None:
                return found
        for m in self.modals:
            found = m.find(widget_id)
            if found is not None:
                return found
        return None

    def toast(self, text_val, variant="info", duration=3.0):
        self.toasts.append(_Toast(text_val, variant, duration))
        return self

    # ----- Registro fluido de callbacks -----

    def on_draw(self, fn):
        self.on_draw_sig.on(fn)
        return self

    def on_update(self, fn):
        self.on_update_sig.on(fn)
        return self

    def on_key_down(self, fn):
        self.on_key_down_sig.on(fn)
        return self

    def on_key_up(self, fn):
        self.on_key_up_sig.on(fn)
        return self

    def on_mouse_down(self, fn):
        self.on_mouse_down_sig.on(fn)
        return self

    def on_mouse_up(self, fn):
        self.on_mouse_up_sig.on(fn)
        return self

    def on_mouse_move(self, fn):
        self.on_mouse_move_sig.on(fn)
        return self

    def on_resize(self, fn):
        self.on_resize_sig.on(fn)
        return self

    def on_close(self, fn):
        self.on_close_sig.on(fn)
        return self

    # ----- Consultas de entrada -----

    def is_key_down(self, key_sym):
        return key_sym in self._keys_down or str(key_sym).lower() in {k.lower() for k in self._keys_down}

    def mouse_x(self): return self._mouse_x
    def mouse_y(self): return self._mouse_y
    def is_mouse_down(self): return self._mouse_pressed

    # ----- Despacho de eventos -----

    def _hit_test(self, x, y):
        for m in reversed(self.modals):
            if m.visible:
                hit = m.hit_test_overlay(x, y)
                if hit is not None:
                    return hit
        if self.root_widget is not None:
            hit = self.root_widget.hit_test_overlay(x, y)
            if hit is not None:
                return hit
            return self.root_widget.hit_test(x, y)
        return None

    def _handle_mouse_down(self, x, y, button=1):
        self._mouse_x, self._mouse_y = float(x), float(y)
        self._mouse_pressed = True
        hit = self._hit_test(x, y)
        if self._focused_widget is not None and self._focused_widget is not hit:
            self._focused_widget.focused = False
            self._focused_widget = None
        if hit is not None:
            if hit.focusable:
                hit.focused = True
                self._focused_widget = hit
            self._active_widget = hit
            hit.handle_mouse_down(x, y, button)
        self.on_mouse_down_sig.emit(x, y, button)

    def _handle_mouse_move(self, x, y):
        self._mouse_x, self._mouse_y = float(x), float(y)
        if self._active_widget is not None and self._mouse_pressed:
            self._active_widget.handle_mouse_move(x, y)
        hit = self._hit_test(x, y)
        if hit is not self._hovered_widget:
            if self._hovered_widget is not None:
                self._hovered_widget.hovered = False
            if hit is not None:
                hit.hovered = True
            self._hovered_widget = hit
        self.on_mouse_move_sig.emit(x, y)

    def _handle_mouse_up(self, x, y, button=1):
        self._mouse_x, self._mouse_y = float(x), float(y)
        self._mouse_pressed = False
        if self._active_widget is not None:
            self._active_widget.handle_mouse_up(x, y, button)
            self._active_widget = None
        self.on_mouse_up_sig.emit(x, y, button)

    def _handle_scroll(self, x, y, delta_y):
        hit = self._hit_test(x, y)
        cur = hit
        while cur is not None:
            if cur.handle_scroll(delta_y):
                break
            cur = cur.parent

    def _handle_key_down(self, key_sym, char=""):
        self._keys_down.add(key_sym)
        consumed = False
        if self._focused_widget is not None:
            consumed = self._focused_widget.handle_key(key_sym, char)
        if not consumed:
            self.on_key_down_sig.emit(key_sym, char)

    def _handle_key_up(self, key_sym):
        self._keys_down.discard(key_sym)
        self.on_key_up_sig.emit(key_sym)

    def _handle_resize(self, w, h):
        nw, nh = max(160, int(w)), max(120, int(h))
        if nw != self.width or nh != self.height:
            self.width, self.height = nw, nh
            self.canvas = Canvas2D(self.width, self.height, bg=self._bg())
            self.on_resize_sig.emit(nw, nh)

    # ----- Simulación de eventos para tests -----

    def simulate_click(self, x, y, button=1):
        self._handle_mouse_move(x, y)
        self._handle_mouse_down(x, y, button)
        self._handle_mouse_up(x, y, button)
        self.render_frame()
        return self

    def simulate_move(self, x, y):
        self._handle_mouse_move(x, y)
        self.render_frame()
        return self

    def simulate_key(self, key_sym, char=""):
        self._handle_key_down(key_sym, char)
        self._handle_key_up(key_sym)
        self.render_frame()
        return self

    def simulate_scroll(self, x, y, delta_y):
        self._handle_scroll(x, y, delta_y)
        self.render_frame()
        return self

    # ----- Renderizado -----

    def _render_toasts(self, canvas):
        if not self.toasts:
            return
        tx = self.width - 20
        ty = self.height - 46
        for t in reversed(self.toasts[-4:]):
            acc = Color.parse(self.theme.accent_for(t.variant))
            tw = max(160, canvas.measure_text(t.text_val, self.theme.font_size, self.theme.font_family).x + 42)
            th = 38
            alpha = min(1.0, t.life / 0.4) if t.life < 0.4 else 1.0
            canvas.save()
            canvas.set_opacity(alpha)
            canvas.shadow(tx - tw, ty - th, tw, th, radius=8, blur=12, offset_y=4, color="rgba(0,0,0,0.4)")
            canvas.rect(tx - tw, ty - th, tw, th, fill=self.theme.surface, stroke=acc,
                        stroke_width=1.4, radius=8)
            canvas.rect(tx - tw + 1, ty - th + 6, 4, th - 12, fill=acc, radius=2)
            canvas.text(tx - tw + 18, ty - th * 0.5, t.text_val, color=self.theme.text,
                        size=self.theme.font_size, family=self.theme.font_family, valign="middle")
            canvas.restore()
            ty -= th + 10

    def render_frame(self, record_svg=False):
        if record_svg or self.canvas.width != self.width or self.canvas.height != self.height:
            self.canvas = Canvas2D(self.width, self.height, bg=self._bg(), record_svg=record_svg)
        else:
            self.canvas.clear(self._bg())

        bounds = Rect(0, 0, self.width, self.height)
        if self.root_widget is not None:
            self.root_widget.layout(bounds, self.canvas, self.theme)
            self.root_widget.render(self.canvas, self.theme)

        self.on_draw_sig.emit(self.canvas, self.width, self.height, self.dt)

        if self.root_widget is not None:
            self.root_widget.render_overlays(self.canvas, self.theme)
        for m in self.modals:
            if m.visible:
                m.layout(bounds, self.canvas, self.theme)
                m.render_overlays(self.canvas, self.theme)
        self._render_toasts(self.canvas)
        return self.canvas

    def step(self, dt=None):
        if dt is None:
            now = time.perf_counter()
            dt = min(0.05, max(0.001, now - self._last_time))
            self._last_time = now
        self.dt = float(dt)
        self.elapsed += self.dt
        self.frame_count += 1

        if self.toasts:
            alive = []
            for t in self.toasts:
                t.life -= self.dt
                if t.life > 0:
                    alive.append(t)
            self.toasts = alive

        if self.root_widget is not None:
            self.root_widget.update(self.dt)
        self.on_update_sig.emit(self.dt)
        return self.render_frame()

    # ----- Capturas y exportación -----

    def screenshot(self, path):
        self.render_frame(record_svg=False)
        return self.canvas.save_png(path)

    def save_svg(self, path):
        self.render_frame(record_svg=True)
        return self.canvas.save_svg(path)

    # ----- Bucle principal -----

    def close(self):
        self.running = False
        self.on_close_sig.emit()
        if self._tk_root is not None:
            try:
                self._tk_root.destroy()
            except Exception:
                pass
            self._tk_root = None

    def run(self, max_frames=None):
        limit = max_frames if max_frames is not None else _GLOBAL_CONFIG["max_frames"]
        self.running = True
        self._last_time = time.perf_counter()

        if self.headless:
            target = limit if limit is not None else 1
            for _ in range(target):
                if not self.running:
                    break
                self.step(1.0 / self.fps)
            if _GLOBAL_CONFIG["screenshot"]:
                self.screenshot(_GLOBAL_CONFIG["screenshot"])
            self.running = False
            return self

        # Modo interactivo Tkinter
        root = tk.Tk()
        self._tk_root = root
        root.title(self.title)
        root.geometry(f"{self.width}x{self.height}")
        root.resizable(self.resizable, self.resizable)
        root.configure(bg=self._bg())

        lbl = tk.Label(root, bd=0, highlightthickness=0, bg=self._bg())
        lbl.pack(fill=tk.BOTH, expand=True)
        self._tk_label = lbl

        lbl.bind("<ButtonPress-1>", lambda e: self._handle_mouse_down(e.x, e.y, 1))
        lbl.bind("<ButtonRelease-1>", lambda e: self._handle_mouse_up(e.x, e.y, 1))
        lbl.bind("<ButtonPress-3>", lambda e: self._handle_mouse_down(e.x, e.y, 3))
        lbl.bind("<ButtonRelease-3>", lambda e: self._handle_mouse_up(e.x, e.y, 3))
        lbl.bind("<Motion>", lambda e: self._handle_mouse_move(e.x, e.y))
        lbl.bind("<B1-Motion>", lambda e: self._handle_mouse_move(e.x, e.y))
        lbl.bind("<MouseWheel>", lambda e: self._handle_scroll(e.x, e.y, e.delta / 120.0))
        lbl.bind("<Button-4>", lambda e: self._handle_scroll(e.x, e.y, 1.0))
        lbl.bind("<Button-5>", lambda e: self._handle_scroll(e.x, e.y, -1.0))
        root.bind("<KeyPress>", lambda e: self._handle_key_down(e.keysym, e.char))
        root.bind("<KeyRelease>", lambda e: self._handle_key_up(e.keysym))
        lbl.bind("<Configure>", lambda e: self._handle_resize(e.width, e.height))
        root.protocol("WM_DELETE_WINDOW", self.close)

        interval_ms = max(8, int(1000 / self.fps))

        def _tick():
            if not self.running or self._tk_root is None:
                return
            self.step()
            self._tk_photo = ImageTk.PhotoImage(self.canvas.surface.image)
            self._tk_label.configure(image=self._tk_photo)
            if limit is not None and self.frame_count >= limit:
                if _GLOBAL_CONFIG["screenshot"]:
                    self.screenshot(_GLOBAL_CONFIG["screenshot"])
                self.close()
                return
            self._tk_root.after(interval_ms, _tick)

        self.step(1.0 / self.fps)
        self._tk_photo = ImageTk.PhotoImage(self.canvas.surface.image)
        self._tk_label.configure(image=self._tk_photo)
        root.after(interval_ms, _tick)
        root.mainloop()
        return self


class GuiNamespace:
    Window = Window
    State = State

    def window(self, title="Script App", width=960, height=640, theme="dark",
               fps=60, headless=None, resizable=True, bg=None):
        return Window(title, width, height, theme, fps, headless, resizable, bg)

    def state(self, initial=None):
        return State(initial)

    def set_headless(self, flag=True):
        configure(headless=bool(flag))

    def is_headless(self):
        return bool(_GLOBAL_CONFIG["headless"]) or not HAS_TK

    def themes(self):
        return list_themes()

    def theme(self, name="dark"):
        return get_theme(name)

    def has_tk(self):
        return HAS_TK
