"""
script_gui.widgets
==================
Kit completo de widgets de interfaz gráfica en modo retenido con:
- Motor de layout flexbox (VBox, HBox), rejilla (Grid), Card/Panel, Tabs,
  ScrollView, Modal y StatusBar.
- Controles interactivos: Button, Checkbox, Toggle, RadioGroup, Slider,
  ProgressBar, TextInput, Dropdown, NumberInput, ColorPicker, ListView, Table.
- Visualización de datos: StatCard, ChartBar, ChartLine, ChartPie.
- Integración con renderizado personalizado: CanvasView, Scene3DView, ImageView.
- Hit-testing, estados hover/active/focus/disabled y manejo de teclado/ratón.
"""

import math
from .core import Color, Rect, Signal
from .theme import get_theme


# =====================================================================
# 1. CLASE BASE WIDGET
# =====================================================================

class Widget:
    def __init__(self, widget_id=None, width=None, height=None, flex=0.0,
                 padding=0, gap=0, bg=None, border=None, radius=0):
        self.id = widget_id
        self.fixed_w = width
        self.fixed_h = height
        self.min_w = 0
        self.min_h = 0
        self.flex = float(flex)
        self.padding = padding
        self.gap = gap
        self.bg = bg
        self.border = border
        self.radius = radius
        self.visible = True
        self.disabled = False
        self.children = []
        self.parent = None
        self.rect = Rect(0, 0, 0, 0)
        self.hovered = False
        self.pressed = False
        self.focused = False
        self.focusable = False
        self.tooltip = None
        self.on_click_sig = Signal()
        self.on_change_sig = Signal()
        self._app = None

    # --- API fluida ---
    def add(self, child):
        if child is None:
            return self
        child.parent = self
        self.children.append(child)
        return self

    def add_all(self, items):
        for item in items:
            self.add(item)
        return self

    def clear(self):
        for c in self.children:
            c.parent = None
        self.children.clear()
        return self

    def set_size(self, w=None, h=None):
        if w is not None:
            self.fixed_w = w
        if h is not None:
            self.fixed_h = h
        return self

    def set_flex(self, flex):
        self.flex = float(flex)
        return self

    def set_padding(self, p):
        self.padding = p
        return self

    def set_gap(self, g):
        self.gap = g
        return self

    def set_bg(self, bg):
        self.bg = bg
        return self

    def set_border(self, border):
        self.border = border
        return self

    def set_radius(self, r):
        self.radius = r
        return self

    def set_visible(self, flag):
        self.visible = bool(flag)
        return self

    def set_disabled(self, flag):
        self.disabled = bool(flag)
        return self

    def on_click(self, fn):
        self.on_click_sig.on(fn)
        return self

    def on_change(self, fn):
        self.on_change_sig.on(fn)
        return self

    def find(self, widget_id):
        if self.id == widget_id:
            return self
        for c in self.children:
            found = c.find(widget_id)
            if found is not None:
                return found
        return None

    # --- Métricas y padding ---
    def _pad_tuple(self):
        p = self.padding
        if isinstance(p, (list, tuple)):
            if len(p) == 2:
                return (p[1], p[0], p[1], p[0])
            if len(p) == 4:
                return tuple(p)
        return (p, p, p, p)

    def preferred_size(self, canvas, theme):
        pw = self.fixed_w if self.fixed_w is not None else self.min_w
        ph = self.fixed_h if self.fixed_h is not None else self.min_h
        return (float(pw), float(ph))

    def layout(self, rect, canvas, theme):
        self.rect = rect.copy()

    def render(self, canvas, theme):
        if not self.visible:
            return
        if self.bg or self.border:
            canvas.rect(
                self.rect.x, self.rect.y, self.rect.w, self.rect.h,
                fill=self.bg, stroke=self.border, stroke_width=1.0, radius=self.radius,
            )
        for c in self.children:
            if c.visible:
                c.render(canvas, theme)

    def render_overlays(self, canvas, theme):
        """Renderiza menús desplegables, modales y capas flotantes encima."""
        if not self.visible:
            return
        for c in self.children:
            if c.visible:
                c.render_overlays(canvas, theme)

    def hit_test(self, x, y):
        if not self.visible or self.disabled:
            return None
        for c in reversed(self.children):
            hit = c.hit_test(x, y)
            if hit is not None:
                return hit
        if self.rect.contains(x, y):
            return self
        return None

    def hit_test_overlay(self, x, y):
        if not self.visible or self.disabled:
            return None
        for c in reversed(self.children):
            hit = c.hit_test_overlay(x, y)
            if hit is not None:
                return hit
        return None

    def handle_mouse_down(self, x, y, button=1):
        self.pressed = True
        return True

    def handle_mouse_move(self, x, y):
        return False

    def handle_mouse_up(self, x, y, button=1):
        was_pressed = self.pressed
        self.pressed = False
        if was_pressed and self.rect.contains(x, y) and not self.disabled:
            self.on_click_sig.emit(self)
        return was_pressed

    def handle_scroll(self, delta_y):
        return False

    def handle_key(self, key_sym, char=""):
        return False

    def update(self, dt):
        for c in self.children:
            c.update(dt)


# =====================================================================
# 2. CONTENEDORES Y LAYOUTS (VBox, HBox, Grid, Panel/Card, ScrollView, Tabs, Modal)
# =====================================================================

class Box(Widget):
    def __init__(self, direction="v", padding=0, gap=10, bg=None, border=None,
                 radius=0, width=None, height=None, flex=0.0, widget_id=None,
                 align="stretch", shadow=False):
        super().__init__(widget_id, width, height, flex, padding, gap, bg, border, radius)
        self.direction = direction  # "v" | "h"
        self.align = align
        self.shadow = shadow

    def preferred_size(self, canvas, theme):
        pl, pt, pr, pb = self._pad_tuple()
        vis = [c for c in self.children if c.visible]
        if not vis:
            w = self.fixed_w if self.fixed_w is not None else pl + pr
            h = self.fixed_h if self.fixed_h is not None else pt + pb
            return (float(w), float(h))
        sizes = [c.preferred_size(canvas, theme) for c in vis]
        total_gap = self.gap * max(0, len(vis) - 1)
        if self.direction == "v":
            w = max(s[0] for s in sizes) + pl + pr
            h = sum(s[1] for s in sizes) + total_gap + pt + pb
        else:
            w = sum(s[0] for s in sizes) + total_gap + pl + pr
            h = max(s[1] for s in sizes) + pt + pb
        return (
            float(self.fixed_w if self.fixed_w is not None else max(self.min_w, w)),
            float(self.fixed_h if self.fixed_h is not None else max(self.min_h, h)),
        )

    def layout(self, rect, canvas, theme):
        self.rect = rect.copy()
        vis = [c for c in self.children if c.visible]
        if not vis:
            return
        pl, pt, pr, pb = self._pad_tuple()
        inner_x = rect.x + pl
        inner_y = rect.y + pt
        inner_w = max(0.0, rect.w - pl - pr)
        inner_h = max(0.0, rect.h - pt - pb)
        total_gap = self.gap * max(0, len(vis) - 1)

        is_v = self.direction == "v"
        avail_main = inner_h if is_v else inner_w
        prefs = [c.preferred_size(canvas, theme) for c in vis]
        flex_sum = sum(c.flex for c in vis if c.flex > 0)
        fixed_total = 0.0
        for c, sz in zip(vis, prefs):
            if c.flex <= 0:
                fixed_total += sz[1] if is_v else sz[0]
        remaining = max(0.0, avail_main - fixed_total - total_gap)

        cursor = inner_y if is_v else inner_x
        for c, sz in zip(vis, prefs):
            if c.flex > 0 and flex_sum > 0:
                main_sz = remaining * (c.flex / flex_sum)
            else:
                main_sz = sz[1] if is_v else sz[0]
            if is_v:
                cw = inner_w if self.align == "stretch" else min(inner_w, sz[0])
                cx = inner_x
                if self.align == "center":
                    cx = inner_x + (inner_w - cw) * 0.5
                elif self.align == "end":
                    cx = inner_x + inner_w - cw
                c.layout(Rect(cx, cursor, cw, max(0.0, main_sz)), canvas, theme)
            else:
                ch = inner_h if self.align == "stretch" else min(inner_h, sz[1])
                cy = inner_y
                if self.align == "center":
                    cy = inner_y + (inner_h - ch) * 0.5
                elif self.align == "end":
                    cy = inner_y + inner_h - ch
                c.layout(Rect(cursor, cy, max(0.0, main_sz), ch), canvas, theme)
            cursor += main_sz + self.gap

    def render(self, canvas, theme):
        if not self.visible:
            return
        if self.shadow and self.bg:
            canvas.shadow(
                self.rect.x, self.rect.y, self.rect.w, self.rect.h,
                radius=self.radius, blur=14, offset_y=5, color=theme.shadow,
            )
        super().render(canvas, theme)


class VBox(Box):
    def __init__(self, padding=0, gap=10, bg=None, border=None, radius=0,
                 width=None, height=None, flex=0.0, widget_id=None, align="stretch", shadow=False):
        super().__init__("v", padding, gap, bg, border, radius, width, height, flex, widget_id, align, shadow)


class HBox(Box):
    def __init__(self, padding=0, gap=10, bg=None, border=None, radius=0,
                 width=None, height=None, flex=0.0, widget_id=None, align="stretch", shadow=False):
        super().__init__("h", padding, gap, bg, border, radius, width, height, flex, widget_id, align, shadow)


class Spacer(Widget):
    def __init__(self, width=0, height=0, flex=1.0):
        super().__init__(width=width if width else None, height=height if height else None, flex=flex)

    def preferred_size(self, canvas, theme):
        return (float(self.fixed_w or 0), float(self.fixed_h or 0))


class Card(VBox):
    """Tarjeta estilizada con título, subtítulo opcional, borde y sombra."""

    def __init__(self, title=None, subtitle=None, padding=16, gap=10,
                 width=None, height=None, flex=0.0, widget_id=None, shadow=True):
        super().__init__(padding=padding, gap=gap, radius=12, width=width, height=height,
                         flex=flex, widget_id=widget_id, shadow=shadow)
        self.title = title
        self.subtitle = subtitle
        self._use_theme_bg = True

    def _header_height(self, theme):
        if not self.title and not self.subtitle:
            return 0.0
        h = 0.0
        if self.title:
            h += theme.font_size_lg + 4
        if self.subtitle:
            h += theme.font_size_sm + 6
        return h + 8

    def preferred_size(self, canvas, theme):
        w, h = super().preferred_size(canvas, theme)
        return (w, h + self._header_height(theme))

    def layout(self, rect, canvas, theme):
        hh = self._header_height(theme)
        self.rect = rect.copy()
        if hh <= 0:
            super().layout(rect, canvas, theme)
            return
        pl, pt, pr, pb = self._pad_tuple()
        inner = Rect(rect.x, rect.y + hh, rect.w, max(0.0, rect.h - hh))
        super().layout(inner, canvas, theme)
        self.rect = rect.copy()

    def render(self, canvas, theme):
        if not self.visible:
            return
        bg = self.bg or theme.surface
        border = self.border or theme.border
        radius = self.radius or theme.radius
        if self.shadow:
            canvas.shadow(self.rect.x, self.rect.y, self.rect.w, self.rect.h,
                          radius=radius, blur=14, offset_y=5, color=theme.shadow)
        canvas.rect(self.rect.x, self.rect.y, self.rect.w, self.rect.h,
                    fill=bg, stroke=border, stroke_width=1.0, radius=radius)
        pl, pt, pr, pb = self._pad_tuple()
        cy = self.rect.y + pt
        if self.title:
            canvas.text(self.rect.x + pl, cy, self.title, color=theme.text,
                        size=theme.font_size_lg, family=theme.font_family, bold=True)
            cy += theme.font_size_lg + 4
        if self.subtitle:
            canvas.text(self.rect.x + pl, cy, self.subtitle, color=theme.text_muted,
                        size=theme.font_size_sm, family=theme.font_family)
        for c in self.children:
            if c.visible:
                c.render(canvas, theme)


class Grid(Widget):
    def __init__(self, cols=2, gap=12, padding=0, width=None, height=None, flex=0.0, widget_id=None):
        super().__init__(widget_id, width, height, flex, padding, gap)
        self.cols = max(1, int(cols))

    def preferred_size(self, canvas, theme):
        pl, pt, pr, pb = self._pad_tuple()
        vis = [c for c in self.children if c.visible]
        if not vis:
            return (float(self.fixed_w or pl + pr), float(self.fixed_h or pt + pb))
        rows = math.ceil(len(vis) / self.cols)
        cell_w = max(c.preferred_size(canvas, theme)[0] for c in vis)
        cell_h = max(c.preferred_size(canvas, theme)[1] for c in vis)
        w = cell_w * self.cols + self.gap * (self.cols - 1) + pl + pr
        h = cell_h * rows + self.gap * max(0, rows - 1) + pt + pb
        return (
            float(self.fixed_w if self.fixed_w is not None else w),
            float(self.fixed_h if self.fixed_h is not None else h),
        )

    def layout(self, rect, canvas, theme):
        self.rect = rect.copy()
        vis = [c for c in self.children if c.visible]
        if not vis:
            return
        pl, pt, pr, pb = self._pad_tuple()
        rows = math.ceil(len(vis) / self.cols)
        cw = max(0.0, (rect.w - pl - pr - self.gap * (self.cols - 1)) / self.cols)
        ch = max(0.0, (rect.h - pt - pb - self.gap * max(0, rows - 1)) / max(1, rows))
        for idx, c in enumerate(vis):
            r = idx // self.cols
            col = idx % self.cols
            cx = rect.x + pl + col * (cw + self.gap)
            cy = rect.y + pt + r * (ch + self.gap)
            c.layout(Rect(cx, cy, cw, ch), canvas, theme)


class Tabs(Widget):
    """Contenedor de pestañas con barra interactiva."""

    def __init__(self, tabs=None, active=0, flex=1.0, width=None, height=None, widget_id=None):
        super().__init__(widget_id, width, height, flex)
        self.tab_names = []
        self.tab_panels = []
        self.active = int(active)
        self._tab_rects = []
        self.bar_h = 38
        if tabs:
            for name, panel in tabs:
                self.add_tab(name, panel)

    def add_tab(self, name, panel):
        self.tab_names.append(str(name))
        panel.parent = self
        self.tab_panels.append(panel)
        self.children = [p for p in self.tab_panels]
        return self

    def select(self, index):
        if 0 <= index < len(self.tab_panels):
            self.active = index
            self.on_change_sig.emit(index, self.tab_names[index])
        return self

    def preferred_size(self, canvas, theme):
        cw, ch = 200.0, 120.0
        if self.tab_panels:
            pw, ph = self.tab_panels[min(self.active, len(self.tab_panels) - 1)].preferred_size(canvas, theme)
            cw, ch = max(cw, pw), max(ch, ph)
        return (
            float(self.fixed_w if self.fixed_w is not None else cw),
            float(self.fixed_h if self.fixed_h is not None else ch + self.bar_h + 10),
        )

    def layout(self, rect, canvas, theme):
        self.rect = rect.copy()
        self._tab_rects = []
        tx = rect.x
        for name in self.tab_names:
            tw = max(92.0, canvas.measure_text(name, theme.font_size, theme.font_family, True).x + 32)
            self._tab_rects.append(Rect(tx, rect.y, tw, self.bar_h))
            tx += tw + 6
        content = Rect(rect.x, rect.y + self.bar_h + 10, rect.w, max(0.0, rect.h - self.bar_h - 10))
        for i, p in enumerate(self.tab_panels):
            p.visible = (i == self.active)
            p.layout(content, canvas, theme)

    def render(self, canvas, theme):
        if not self.visible:
            return
        # Línea base de pestañas
        canvas.line(self.rect.x, self.rect.y + self.bar_h, self.rect.right, self.rect.y + self.bar_h,
                    color=theme.border, width=1.0)
        for i, (name, tr) in enumerate(zip(self.tab_names, self._tab_rects)):
            is_act = (i == self.active)
            if is_act:
                canvas.rect(tr.x, tr.y, tr.w, tr.h - 2, fill=theme.surface,
                            stroke=theme.border, stroke_width=1.0, radius=theme.radius_sm)
                canvas.rect(tr.x + 8, tr.bottom - 3, tr.w - 16, 3, fill=theme.primary, radius=2)
                tcol = theme.text
            else:
                tcol = theme.text_muted
            canvas.text(tr.cx, tr.cy - 1, name, color=tcol, size=theme.font_size,
                        family=theme.font_family, bold=is_act, align="center", valign="middle")
        if self.tab_panels:
            self.tab_panels[min(self.active, len(self.tab_panels) - 1)].render(canvas, theme)

    def hit_test(self, x, y):
        if not self.visible or not self.rect.contains(x, y):
            return None
        for tr in self._tab_rects:
            if tr.contains(x, y):
                return self
        if self.tab_panels:
            p = self.tab_panels[min(self.active, len(self.tab_panels) - 1)]
            return p.hit_test(x, y) or self
        return self

    def handle_mouse_down(self, x, y, button=1):
        for i, tr in enumerate(self._tab_rects):
            if tr.contains(x, y):
                self.select(i)
                return True
        return False


class ScrollView(Widget):
    def __init__(self, padding=8, gap=8, width=None, height=200, flex=0.0, widget_id=None):
        super().__init__(widget_id, width, height, flex, padding, gap)
        self.scroll_y = 0.0
        self.content_h = 0.0
        self._inner = VBox(padding=padding, gap=gap)
        self.children = [self._inner]

    def add(self, child):
        self._inner.add(child)
        return self

    def layout(self, rect, canvas, theme):
        self.rect = rect.copy()
        _, ch = self._inner.preferred_size(canvas, theme)
        self.content_h = ch
        max_scroll = max(0.0, self.content_h - rect.h)
        self.scroll_y = max(0.0, min(self.scroll_y, max_scroll))
        self._inner.layout(Rect(rect.x, rect.y - self.scroll_y, max(0.0, rect.w - 10), ch), canvas, theme)

    def handle_scroll(self, delta_y):
        max_scroll = max(0.0, self.content_h - self.rect.h)
        self.scroll_y = max(0.0, min(self.scroll_y - delta_y * 28.0, max_scroll))
        return True

    def render(self, canvas, theme):
        if not self.visible:
            return
        canvas.rect(self.rect.x, self.rect.y, self.rect.w, self.rect.h,
                    fill=self.bg or theme.surface_alt, stroke=self.border or theme.border,
                    stroke_width=1.0, radius=theme.radius_sm)
        canvas.push_clip(self.rect.x + 1, self.rect.y + 1, self.rect.w - 2, self.rect.h - 2)
        self._inner.render(canvas, theme)
        canvas.pop_clip()
        if self.content_h > self.rect.h:
            ratio = self.rect.h / self.content_h
            bar_h = max(24.0, self.rect.h * ratio)
            max_scroll = self.content_h - self.rect.h
            bar_y = self.rect.y + (self.scroll_y / max_scroll) * (self.rect.h - bar_h)
            canvas.rect(self.rect.right - 7, bar_y + 2, 5, bar_h - 4, fill=theme.surface_active, radius=3)


class Modal(Widget):
    """Diálogo modal centrado sobre fondo oscurecido."""

    def __init__(self, title="Diálogo", width=420, height=240, widget_id=None):
        super().__init__(widget_id, width, height)
        self.title = title
        self.visible = False
        self.body = VBox(padding=16, gap=12)
        self.children = [self.body]
        self._dialog_rect = Rect(0, 0, width, height)
        self._close_rect = Rect(0, 0, 28, 28)

    def add(self, child):
        self.body.add(child)
        return self

    def show(self):
        self.visible = True
        return self

    def hide(self):
        self.visible = False
        return self

    def layout(self, rect, canvas, theme):
        self.rect = rect.copy()
        dw = min(self.fixed_w or 420, rect.w - 40)
        dh = min(self.fixed_h or 240, rect.h - 40)
        dx = rect.x + (rect.w - dw) * 0.5
        dy = rect.y + (rect.h - dh) * 0.5
        self._dialog_rect = Rect(dx, dy, dw, dh)
        self._close_rect = Rect(dx + dw - 38, dy + 10, 28, 28)
        self.body.layout(Rect(dx, dy + 48, dw, max(0.0, dh - 48)), canvas, theme)

    def render(self, canvas, theme):
        # Modal se dibuja en la pasada de overlays
        pass

    def render_overlays(self, canvas, theme):
        if not self.visible:
            return
        canvas.rect(self.rect.x, self.rect.y, self.rect.w, self.rect.h, fill=theme.overlay)
        dr = self._dialog_rect
        canvas.shadow(dr.x, dr.y, dr.w, dr.h, radius=theme.radius_lg, blur=24, offset_y=10, color="rgba(0,0,0,0.5)")
        canvas.rect(dr.x, dr.y, dr.w, dr.h, fill=theme.surface, stroke=theme.border,
                    stroke_width=1.0, radius=theme.radius_lg)
        canvas.line(dr.x, dr.y + 46, dr.right, dr.y + 46, color=theme.border, width=1.0)
        canvas.text(dr.x + 18, dr.y + 23, self.title, color=theme.text,
                    size=theme.font_size_lg, family=theme.font_family, bold=True, valign="middle")
        cr = self._close_rect
        canvas.rect(cr.x, cr.y, cr.w, cr.h, fill=theme.surface_alt, radius=6)
        canvas.text(cr.cx, cr.cy, "×", color=theme.text_muted, size=18, align="center", valign="middle")
        self.body.render(canvas, theme)

    def hit_test(self, x, y):
        return None

    def hit_test_overlay(self, x, y):
        if not self.visible:
            return None
        if self._close_rect.contains(x, y):
            return self
        hit = self.body.hit_test(x, y)
        return hit if hit is not None else self

    def handle_mouse_down(self, x, y, button=1):
        if self._close_rect.contains(x, y) or not self._dialog_rect.contains(x, y):
            self.hide()
            self.on_change_sig.emit(False)
        return True


# =====================================================================
# 3. CONTROLES BÁSICOS Y DE ENTRADA
# =====================================================================

class Label(Widget):
    def __init__(self, text_val="", size=None, color=None, bold=False, align="left",
                 family=None, width=None, height=None, flex=0.0, widget_id=None):
        super().__init__(widget_id, width, height, flex)
        self.text_val = str(text_val)
        self.size = size
        self.color = color
        self.bold = bold
        self.align = align
        self.family = family

    def set_text(self, val):
        self.text_val = str(val)
        return self

    def preferred_size(self, canvas, theme):
        sz = self.size or theme.font_size
        fam = self.family or theme.font_family
        m = canvas.measure_text(self.text_val, sz, fam, self.bold)
        return (
            float(self.fixed_w if self.fixed_w is not None else m.x + 2),
            float(self.fixed_h if self.fixed_h is not None else max(sz + 6, m.y + 4)),
        )

    def render(self, canvas, theme):
        if not self.visible:
            return
        sz = self.size or theme.font_size
        fam = self.family or theme.font_family
        col = self.color or theme.text
        ax = self.rect.x
        if self.align == "center":
            ax = self.rect.cx
        elif self.align == "right":
            ax = self.rect.right
        canvas.text(ax, self.rect.cy, self.text_val, color=col, size=sz,
                    family=fam, bold=self.bold, align=self.align, valign="middle")


class Badge(Widget):
    def __init__(self, text_val="Badge", variant="primary", width=None, height=24, widget_id=None):
        super().__init__(widget_id, width, height)
        self.text_val = str(text_val)
        self.variant = variant

    def set_text(self, val):
        self.text_val = str(val)
        return self

    def preferred_size(self, canvas, theme):
        m = canvas.measure_text(self.text_val, theme.font_size_sm, theme.font_family, True)
        return (float(self.fixed_w if self.fixed_w is not None else m.x + 18), float(self.fixed_h or 24))

    def render(self, canvas, theme):
        if not self.visible:
            return
        acc = Color.parse(theme.accent_for(self.variant))
        bg = acc.with_alpha(0.18)
        border = acc.with_alpha(0.45)
        canvas.rect(self.rect.x, self.rect.y, self.rect.w, self.rect.h,
                    fill=bg, stroke=border, stroke_width=1.0, radius=self.rect.h * 0.5)
        canvas.text(self.rect.cx, self.rect.cy, self.text_val, color=acc.lighten(0.12),
                    size=theme.font_size_sm, family=theme.font_family, bold=True,
                    align="center", valign="middle")


class Separator(Widget):
    def __init__(self, vertical=False, color=None, widget_id=None):
        super().__init__(widget_id, width=1 if vertical else None, height=None if vertical else 1)
        self.vertical = vertical
        self.color = color

    def render(self, canvas, theme):
        if not self.visible:
            return
        col = self.color or theme.border
        if self.vertical:
            canvas.line(self.rect.cx, self.rect.y, self.rect.cx, self.rect.bottom, col, 1.0)
        else:
            canvas.line(self.rect.x, self.rect.cy, self.rect.right, self.rect.cy, col, 1.0)


class StatCard(Widget):
    """Tarjeta KPI moderna con valor principal, etiqueta, variación y sparkline opcional."""

    def __init__(self, title="KPI", value="0", delta=None, variant="primary",
                 sparkline=None, width=None, height=112, flex=1.0, widget_id=None):
        super().__init__(widget_id, width, height, flex)
        self.title = str(title)
        self.value = str(value)
        self.delta = delta
        self.variant = variant
        self.sparkline = sparkline or []

    def set_value(self, value, delta=None):
        self.value = str(value)
        if delta is not None:
            self.delta = delta
        return self

    def render(self, canvas, theme):
        if not self.visible:
            return
        r = self.rect
        acc = Color.parse(theme.accent_for(self.variant))
        canvas.shadow(r.x, r.y, r.w, r.h, radius=theme.radius, blur=12, offset_y=4, color=theme.shadow)
        canvas.rect(r.x, r.y, r.w, r.h, fill=theme.surface, stroke=theme.border,
                    stroke_width=1.0, radius=theme.radius)
        # Barra de acento superior
        canvas.rect(r.x + 14, r.y + 1, max(20, r.w - 28), 3, fill=acc, radius=2)
        canvas.text(r.x + 16, r.y + 16, self.title, color=theme.text_muted,
                    size=theme.font_size_sm, family=theme.font_family, bold=True)
        canvas.text(r.x + 16, r.y + 38, self.value, color=theme.text,
                    size=theme.font_size_2xl, family=theme.font_family, bold=True)
        if self.delta is not None:
            dstr = str(self.delta)
            dcol = theme.success if not dstr.startswith("-") else theme.danger
            dc = Color.parse(dcol)
            tw = canvas.measure_text(dstr, theme.font_size_sm, theme.font_family, True).x + 14
            canvas.rect(r.x + 16, r.bottom - 30, tw, 20, fill=dc.with_alpha(0.18), radius=10)
            canvas.text(r.x + 16 + tw * 0.5, r.bottom - 20, dstr, color=dc,
                        size=theme.font_size_sm, family=theme.font_family, bold=True,
                        align="center", valign="middle")
        # Sparkline a la derecha
        if len(self.sparkline) >= 2 and r.w > 140:
            sx = r.right - 92
            sw = 76
            sy = r.bottom - 42
            sh = 28
            mn, mx = min(self.sparkline), max(self.sparkline)
            span = max(1e-6, mx - mn)
            pts = []
            for i, v in enumerate(self.sparkline):
                px = sx + sw * (i / (len(self.sparkline) - 1))
                py = sy + sh - ((v - mn) / span) * sh
                pts.append([px, py])
            canvas.polyline(pts, color=acc, width=2.0)


class Button(Widget):
    def __init__(self, text_val="Botón", variant="primary", on_click=None,
                 width=None, height=38, flex=0.0, widget_id=None, radius=None):
        super().__init__(widget_id, width, height, flex, radius=radius or 8)
        self.text_val = str(text_val)
        self.variant = variant
        self.focusable = True
        if on_click:
            self.on_click(on_click)

    def set_text(self, val):
        self.text_val = str(val)
        return self

    def preferred_size(self, canvas, theme):
        m = canvas.measure_text(self.text_val, theme.font_size, theme.font_family, True)
        return (
            float(self.fixed_w if self.fixed_w is not None else max(88, m.x + 32)),
            float(self.fixed_h if self.fixed_h is not None else 38),
        )

    def render(self, canvas, theme):
        if not self.visible:
            return
        r = self.rect
        if self.variant == "outline":
            fill = theme.surface_hover if self.hovered else "transparent"
            stroke = theme.primary if self.hovered else theme.border
            tcol = theme.text
        elif self.variant == "ghost":
            fill = theme.surface_hover if self.hovered else None
            stroke = None
            tcol = theme.text
        else:
            base = Color.parse(theme.accent_for(self.variant))
            if self.disabled:
                fill = base.with_alpha(0.35)
            elif self.pressed:
                fill = base.darken(0.14)
            elif self.hovered:
                fill = base.lighten(0.10)
            else:
                fill = base
            stroke = base.lighten(0.18).with_alpha(0.35) if self.focused else None
            tcol = theme.text_on(base)
        canvas.rect(r.x, r.y, r.w, r.h, fill=fill, stroke=stroke,
                    stroke_width=1.5 if self.focused else 1.0, radius=self.radius)
        canvas.text(r.cx, r.cy, self.text_val, color=tcol, size=theme.font_size,
                    family=theme.font_family, bold=True, align="center", valign="middle")


class Checkbox(Widget):
    def __init__(self, label="", checked=False, on_change=None, width=None, height=28, widget_id=None):
        super().__init__(widget_id, width, height)
        self.label = str(label)
        self.checked = bool(checked)
        self.focusable = True
        if on_change:
            self.on_change(on_change)

    def set_checked(self, val):
        self.checked = bool(val)
        return self

    def preferred_size(self, canvas, theme):
        m = canvas.measure_text(self.label, theme.font_size, theme.font_family)
        return (float(self.fixed_w or m.x + 34), float(self.fixed_h or 28))

    def handle_mouse_down(self, x, y, button=1):
        if not self.disabled:
            self.checked = not self.checked
            self.on_change_sig.emit(self.checked)
        return True

    def render(self, canvas, theme):
        if not self.visible:
            return
        bx = self.rect.x
        by = self.rect.cy - 10
        fill = theme.primary if self.checked else theme.input_bg
        stroke = theme.primary if (self.checked or self.hovered) else theme.border
        canvas.rect(bx, by, 20, 20, fill=fill, stroke=stroke, stroke_width=1.5, radius=5)
        if self.checked:
            canvas.polyline([[bx + 4.5, by + 10.5], [bx + 8.5, by + 14.5], [bx + 15.5, by + 6.0]],
                            color=theme.text_on(theme.primary), width=2.4)
        canvas.text(bx + 28, self.rect.cy, self.label, color=theme.text,
                    size=theme.font_size, family=theme.font_family, valign="middle")


class Toggle(Widget):
    """Interruptor deslizante (switch)."""

    def __init__(self, label="", value=False, on_change=None, width=None, height=30, widget_id=None):
        super().__init__(widget_id, width, height)
        self.label = str(label)
        self.value = bool(value)
        if on_change:
            self.on_change(on_change)

    def set_value(self, v):
        self.value = bool(v)
        return self

    def preferred_size(self, canvas, theme):
        m = canvas.measure_text(self.label, theme.font_size, theme.font_family)
        return (float(self.fixed_w or m.x + 60), float(self.fixed_h or 30))

    def handle_mouse_down(self, x, y, button=1):
        if not self.disabled:
            self.value = not self.value
            self.on_change_sig.emit(self.value)
        return True

    def render(self, canvas, theme):
        if not self.visible:
            return
        tw, th = 44, 24
        tx = self.rect.x
        ty = self.rect.cy - th * 0.5
        track_col = theme.primary if self.value else theme.surface_active
        canvas.rect(tx, ty, tw, th, fill=track_col, radius=th * 0.5)
        kx = tx + tw - th + 3 if self.value else tx + 3
        canvas.circle(kx + (th - 6) * 0.5, ty + th * 0.5, (th - 6) * 0.5, fill="#ffffff")
        if self.label:
            canvas.text(tx + tw + 10, self.rect.cy, self.label, color=theme.text,
                        size=theme.font_size, family=theme.font_family, valign="middle")


class RadioGroup(Widget):
    def __init__(self, options, selected=0, horizontal=False, on_change=None, width=None, widget_id=None):
        super().__init__(widget_id, width)
        self.options = [str(o) for o in options]
        self.selected = int(selected)
        self.horizontal = horizontal
        self._opt_rects = []
        if on_change:
            self.on_change(on_change)

    def value(self):
        return self.options[self.selected] if 0 <= self.selected < len(self.options) else ""

    def preferred_size(self, canvas, theme):
        if self.horizontal:
            w = sum(canvas.measure_text(o, theme.font_size, theme.font_family).x + 38 for o in self.options)
            return (float(self.fixed_w or w), 30.0)
        w = max((canvas.measure_text(o, theme.font_size, theme.font_family).x + 34 for o in self.options), default=80)
        return (float(self.fixed_w or w), float(len(self.options) * 28))

    def layout(self, rect, canvas, theme):
        self.rect = rect.copy()
        self._opt_rects = []
        if self.horizontal:
            cx = rect.x
            for o in self.options:
                ow = canvas.measure_text(o, theme.font_size, theme.font_family).x + 38
                self._opt_rects.append(Rect(cx, rect.y, ow, 28))
                cx += ow
        else:
            cy = rect.y
            for o in self.options:
                self._opt_rects.append(Rect(rect.x, cy, rect.w, 26))
                cy += 28

    def handle_mouse_down(self, x, y, button=1):
        for i, r in enumerate(self._opt_rects):
            if r.contains(x, y):
                self.selected = i
                self.on_change_sig.emit(i, self.options[i])
                return True
        return False

    def render(self, canvas, theme):
        if not self.visible:
            return
        for i, (opt, r) in enumerate(zip(self.options, self._opt_rects)):
            cx, cy = r.x + 10, r.cy
            sel = (i == self.selected)
            canvas.circle(cx, cy, 9, fill=theme.input_bg,
                          stroke=theme.primary if sel else theme.border, stroke_width=1.8)
            if sel:
                canvas.circle(cx, cy, 4.5, fill=theme.primary)
            canvas.text(cx + 16, cy, opt, color=theme.text, size=theme.font_size,
                        family=theme.font_family, valign="middle")


class Slider(Widget):
    def __init__(self, min_val=0.0, max_val=100.0, value=50.0, label=None,
                 show_value=True, on_change=None, width=None, height=34, flex=0.0, widget_id=None):
        super().__init__(widget_id, width, height, flex)
        self.min_val = float(min_val)
        self.max_val = float(max_val)
        self.value = float(value)
        self.label = label
        self.show_value = show_value
        self._dragging = False
        if on_change:
            self.on_change(on_change)

    def set_value(self, v):
        self.value = max(self.min_val, min(self.max_val, float(v)))
        return self

    def _track_bounds(self):
        pad = 10
        y = self.rect.cy + (6 if self.label else 0)
        return (self.rect.x + pad, self.rect.right - pad, y)

    def _update_from_x(self, x):
        x1, x2, _ = self._track_bounds()
        t = max(0.0, min(1.0, (x - x1) / max(1.0, x2 - x1)))
        self.value = self.min_val + (self.max_val - self.min_val) * t
        self.on_change_sig.emit(self.value)

    def preferred_size(self, canvas, theme):
        h = 44.0 if self.label else 30.0
        return (float(self.fixed_w or 180), float(self.fixed_h or h))

    def handle_mouse_down(self, x, y, button=1):
        self._dragging = True
        self._update_from_x(x)
        return True

    def handle_mouse_move(self, x, y):
        if self._dragging:
            self._update_from_x(x)
            return True
        return False

    def handle_mouse_up(self, x, y, button=1):
        self._dragging = False
        return True

    def render(self, canvas, theme):
        if not self.visible:
            return
        if self.label or self.show_value:
            if self.label:
                canvas.text(self.rect.x + 2, self.rect.y + 2, self.label, color=theme.text_muted,
                            size=theme.font_size_sm, family=theme.font_family)
            if self.show_value:
                vtxt = f"{self.value:.0f}" if abs(self.max_val - self.min_val) >= 10 else f"{self.value:.2f}"
                canvas.text(self.rect.right - 2, self.rect.y + 2, vtxt, color=theme.text,
                            size=theme.font_size_sm, family=theme.font_mono, bold=True, align="right")
        x1, x2, ty = self._track_bounds()
        t = (self.value - self.min_val) / max(1e-6, self.max_val - self.min_val)
        t = max(0.0, min(1.0, t))
        kx = x1 + (x2 - x1) * t
        canvas.rect(x1, ty - 3, x2 - x1, 6, fill=theme.surface_active, radius=3)
        canvas.rect(x1, ty - 3, max(4, kx - x1), 6, fill=theme.primary, radius=3)
        canvas.circle(kx, ty, 9 if (self.hovered or self._dragging) else 8,
                      fill="#ffffff", stroke=theme.primary, stroke_width=2.5)


class ProgressBar(Widget):
    def __init__(self, value=0.6, label=None, show_pct=True, variant="primary",
                 width=None, height=22, flex=0.0, widget_id=None):
        super().__init__(widget_id, width, height, flex)
        self.value = max(0.0, min(1.0, float(value)))
        self.label = label
        self.show_pct = show_pct
        self.variant = variant

    def set_value(self, v):
        self.value = max(0.0, min(1.0, float(v)))
        return self

    def preferred_size(self, canvas, theme):
        h = 34.0 if self.label else 18.0
        return (float(self.fixed_w or 180), float(self.fixed_h or h))

    def render(self, canvas, theme):
        if not self.visible:
            return
        r = self.rect
        acc = Color.parse(theme.accent_for(self.variant))
        by = r.y
        bh = r.h
        if self.label:
            canvas.text(r.x, r.y, self.label, color=theme.text_muted,
                        size=theme.font_size_sm, family=theme.font_family)
            if self.show_pct:
                canvas.text(r.right, r.y, f"{int(round(self.value * 100))}%", color=theme.text,
                            size=theme.font_size_sm, family=theme.font_mono, bold=True, align="right")
            by = r.y + 18
            bh = max(8, r.h - 20)
        canvas.rect(r.x, by, r.w, bh, fill=theme.surface_active, radius=bh * 0.5)
        fw = r.w * self.value
        if fw > 2:
            canvas.linear_gradient(r.x, by, fw, bh, acc.darken(0.08), acc.lighten(0.14),
                                   vertical=False, radius=bh * 0.5)


class TextInput(Widget):
    def __init__(self, value="", placeholder="Escribe aquí...", password=False,
                 on_change=None, on_submit=None, width=None, height=38, flex=0.0, widget_id=None):
        super().__init__(widget_id, width, height, flex)
        self.value = str(value)
        self.placeholder = str(placeholder)
        self.password = bool(password)
        self.focusable = True
        self.on_submit_sig = Signal()
        if on_change:
            self.on_change(on_change)
        if on_submit:
            self.on_submit_sig.on(on_submit)

    def set_text(self, val):
        self.value = str(val)
        return self

    def preferred_size(self, canvas, theme):
        return (float(self.fixed_w or 200), float(self.fixed_h or 38))

    def handle_key(self, key_sym, char=""):
        if key_sym == "BackSpace":
            self.value = self.value[:-1]
            self.on_change_sig.emit(self.value)
            return True
        if key_sym in ("Return", "KP_Enter"):
            self.on_submit_sig.emit(self.value)
            return True
        if char and len(char) == 1 and ord(char) >= 32:
            self.value += char
            self.on_change_sig.emit(self.value)
            return True
        return False

    def render(self, canvas, theme):
        if not self.visible:
            return
        r = self.rect
        border = theme.border_focus if self.focused else (theme.surface_active if self.hovered else theme.border)
        canvas.rect(r.x, r.y, r.w, r.h, fill=theme.input_bg, stroke=border,
                    stroke_width=1.6 if self.focused else 1.0, radius=theme.radius_sm)
        canvas.push_clip(r.x + 8, r.y + 2, max(0, r.w - 16), r.h - 4)
        if self.value:
            shown = ("•" * len(self.value)) if self.password else self.value
            canvas.text(r.x + 12, r.cy, shown, color=theme.text, size=theme.font_size,
                        family=theme.font_family, valign="middle")
            if self.focused:
                tw = canvas.measure_text(shown, theme.font_size, theme.font_family).x
                cx = r.x + 14 + tw
                canvas.line(cx, r.y + 9, cx, r.bottom - 9, theme.primary, 1.8)
        else:
            canvas.text(r.x + 12, r.cy, self.placeholder, color=theme.text_muted,
                        size=theme.font_size, family=theme.font_family, valign="middle")
            if self.focused:
                canvas.line(r.x + 12, r.y + 9, r.x + 12, r.bottom - 9, theme.primary, 1.8)
        canvas.pop_clip()


class NumberInput(Widget):
    def __init__(self, value=0, min_val=0, max_val=100, step=1, on_change=None,
                 width=136, height=36, widget_id=None):
        super().__init__(widget_id, width, height)
        self.value = float(value)
        self.min_val = float(min_val)
        self.max_val = float(max_val)
        self.step = float(step)
        if on_change:
            self.on_change(on_change)

    def _set(self, v):
        self.value = max(self.min_val, min(self.max_val, v))
        self.on_change_sig.emit(self.value)

    def handle_mouse_down(self, x, y, button=1):
        if x < self.rect.x + 34:
            self._set(self.value - self.step)
        elif x > self.rect.right - 34:
            self._set(self.value + self.step)
        return True

    def render(self, canvas, theme):
        if not self.visible:
            return
        r = self.rect
        canvas.rect(r.x, r.y, r.w, r.h, fill=theme.input_bg, stroke=theme.border,
                    stroke_width=1.0, radius=theme.radius_sm)
        canvas.rect(r.x + 2, r.y + 2, 30, r.h - 4, fill=theme.surface_alt, radius=theme.radius_sm - 2)
        canvas.rect(r.right - 32, r.y + 2, 30, r.h - 4, fill=theme.surface_alt, radius=theme.radius_sm - 2)
        canvas.text(r.x + 17, r.cy, "−", color=theme.text, size=16, bold=True, align="center", valign="middle")
        canvas.text(r.right - 17, r.cy, "+", color=theme.text, size=16, bold=True, align="center", valign="middle")
        txt = f"{int(self.value)}" if self.step >= 1 and float(self.value).is_integer() else f"{self.value:.2f}"
        canvas.text(r.cx, r.cy, txt, color=theme.text, size=theme.font_size,
                    family=theme.font_mono, bold=True, align="center", valign="middle")


class Dropdown(Widget):
    def __init__(self, options, selected=0, on_change=None, width=None, height=38, flex=0.0, widget_id=None):
        super().__init__(widget_id, width, height, flex)
        self.options = [str(o) for o in options]
        self.selected = max(0, min(int(selected), max(0, len(self.options) - 1)))
        self.open = False
        self.focusable = True
        if on_change:
            self.on_change(on_change)

    def value(self):
        return self.options[self.selected] if self.options else ""

    def preferred_size(self, canvas, theme):
        mw = max((canvas.measure_text(o, theme.font_size, theme.font_family).x for o in self.options), default=80)
        return (float(self.fixed_w or max(140, mw + 48)), float(self.fixed_h or 38))

    def _menu_rect(self):
        ih = 34
        return Rect(self.rect.x, self.rect.bottom + 4, self.rect.w, ih * len(self.options) + 8)

    def handle_mouse_down(self, x, y, button=1):
        if self.open:
            mr = self._menu_rect()
            if mr.contains(x, y):
                idx = int((y - mr.y - 4) // 34)
                if 0 <= idx < len(self.options):
                    self.selected = idx
                    self.on_change_sig.emit(idx, self.options[idx])
                self.open = False
                return True
        self.open = not self.open
        return True

    def hit_test_overlay(self, x, y):
        if self.open and self._menu_rect().contains(x, y):
            return self
        return None

    def render(self, canvas, theme):
        if not self.visible:
            return
        r = self.rect
        border = theme.border_focus if self.open else theme.border
        canvas.rect(r.x, r.y, r.w, r.h, fill=theme.input_bg, stroke=border,
                    stroke_width=1.4 if self.open else 1.0, radius=theme.radius_sm)
        canvas.text(r.x + 12, r.cy, self.value(), color=theme.text,
                    size=theme.font_size, family=theme.font_family, valign="middle")
        canvas.text(r.right - 16, r.cy, "▾", color=theme.text_muted,
                    size=14, align="center", valign="middle")

    def render_overlays(self, canvas, theme):
        if not self.visible or not self.open:
            return
        mr = self._menu_rect()
        canvas.shadow(mr.x, mr.y, mr.w, mr.h, radius=8, blur=16, offset_y=6, color="rgba(0,0,0,0.4)")
        canvas.rect(mr.x, mr.y, mr.w, mr.h, fill=theme.surface, stroke=theme.border,
                    stroke_width=1.0, radius=8)
        for i, opt in enumerate(self.options):
            iy = mr.y + 4 + i * 34
            if i == self.selected:
                canvas.rect(mr.x + 4, iy + 2, mr.w - 8, 30,
                            fill=Color.parse(theme.primary).with_alpha(0.22), radius=6)
            canvas.text(mr.x + 14, iy + 17, opt, color=theme.text,
                        size=theme.font_size, family=theme.font_family,
                        bold=(i == self.selected), valign="middle")


class ColorPicker(Widget):
    def __init__(self, palette=None, selected=0, on_change=None, width=None, height=34, widget_id=None):
        super().__init__(widget_id, width, height)
        self.palette = palette or [
            "#6366f1", "#0ea5e9", "#10b981", "#f59e0b",
            "#ef4444", "#ec4899", "#8b5cf6", "#ffffff", "#0f172a",
        ]
        self.selected = int(selected)
        if on_change:
            self.on_change(on_change)

    def value(self):
        return self.palette[self.selected]

    def preferred_size(self, canvas, theme):
        return (float(self.fixed_w or len(self.palette) * 32), float(self.fixed_h or 32))

    def handle_mouse_down(self, x, y, button=1):
        sw = 28
        gap = 6
        idx = int((x - self.rect.x) // (sw + gap))
        if 0 <= idx < len(self.palette):
            self.selected = idx
            self.on_change_sig.emit(self.palette[idx])
        return True

    def render(self, canvas, theme):
        if not self.visible:
            return
        sw = 26
        gap = 6
        for i, col in enumerate(self.palette):
            sx = self.rect.x + i * (sw + gap)
            sy = self.rect.cy - sw * 0.5
            is_sel = (i == self.selected)
            canvas.rect(sx, sy, sw, sw, fill=col,
                        stroke="#ffffff" if is_sel else theme.border,
                        stroke_width=2.5 if is_sel else 1.0, radius=6)


# =====================================================================
# 4. DATOS: LISTVIEW, TABLE Y GRÁFICOS
# =====================================================================

class ListView(Widget):
    def __init__(self, items=None, selected=-1, on_change=None, width=None, height=180, flex=0.0, widget_id=None):
        super().__init__(widget_id, width, height, flex)
        self.items = [str(i) for i in (items or [])]
        self.selected = int(selected)
        self.row_h = 34
        if on_change:
            self.on_change(on_change)

    def set_items(self, items):
        self.items = [str(i) for i in items]
        return self

    def handle_mouse_down(self, x, y, button=1):
        idx = int((y - self.rect.y - 4) // self.row_h)
        if 0 <= idx < len(self.items):
            self.selected = idx
            self.on_change_sig.emit(idx, self.items[idx])
        return True

    def render(self, canvas, theme):
        if not self.visible:
            return
        r = self.rect
        canvas.rect(r.x, r.y, r.w, r.h, fill=theme.surface_alt, stroke=theme.border,
                    stroke_width=1.0, radius=theme.radius_sm)
        canvas.push_clip(r.x + 2, r.y + 2, r.w - 4, r.h - 4)
        for i, item in enumerate(self.items):
            iy = r.y + 4 + i * self.row_h
            if iy > r.bottom:
                break
            if i == self.selected:
                canvas.rect(r.x + 6, iy + 2, r.w - 12, self.row_h - 4,
                            fill=Color.parse(theme.primary).with_alpha(0.24), radius=6)
            canvas.text(r.x + 14, iy + self.row_h * 0.5, item,
                        color=theme.text if i == self.selected else theme.text_muted,
                        size=theme.font_size, family=theme.font_family,
                        bold=(i == self.selected), valign="middle")
        canvas.pop_clip()


class Table(Widget):
    def __init__(self, headers, rows, on_change=None, width=None, height=None, flex=1.0, widget_id=None):
        super().__init__(widget_id, width, height, flex)
        self.headers = [str(h) for h in headers]
        self.rows = rows
        self.selected = -1
        self.header_h = 36
        self.row_h = 34
        if on_change:
            self.on_change(on_change)

    def set_rows(self, rows):
        self.rows = rows
        return self

    def preferred_size(self, canvas, theme):
        h = self.header_h + len(self.rows) * self.row_h + 6
        return (float(self.fixed_w or 400), float(self.fixed_h or min(280, max(120, h))))

    def handle_mouse_down(self, x, y, button=1):
        ry = y - (self.rect.y + self.header_h)
        if ry >= 0:
            idx = int(ry // self.row_h)
            if 0 <= idx < len(self.rows):
                self.selected = idx
                self.on_change_sig.emit(idx, self.rows[idx])
        return True

    def render(self, canvas, theme):
        if not self.visible:
            return
        r = self.rect
        ncols = max(1, len(self.headers))
        cw = r.w / ncols
        canvas.rect(r.x, r.y, r.w, r.h, fill=theme.surface, stroke=theme.border,
                    stroke_width=1.0, radius=theme.radius_sm)
        canvas.push_clip(r.x + 1, r.y + 1, r.w - 2, r.h - 2)
        # Encabezado
        canvas.rect(r.x, r.y, r.w, self.header_h, fill=theme.surface_alt)
        canvas.line(r.x, r.y + self.header_h, r.right, r.y + self.header_h, theme.border, 1.0)
        for j, h in enumerate(self.headers):
            canvas.push_clip(r.x + j * cw + 6, r.y, max(0, cw - 12), self.header_h)
            canvas.text(r.x + j * cw + 12, r.y + self.header_h * 0.5, h,
                        color=theme.text_muted, size=theme.font_size_sm,
                        family=theme.font_family, bold=True, valign="middle")
            canvas.pop_clip()
        # Filas
        for i, row in enumerate(self.rows):
            iy = r.y + self.header_h + i * self.row_h
            if iy > r.bottom:
                break
            if i == self.selected:
                canvas.rect(r.x, iy, r.w, self.row_h, fill=Color.parse(theme.primary).with_alpha(0.18))
            elif i % 2 == 1:
                canvas.rect(r.x, iy, r.w, self.row_h, fill=Color.parse(theme.surface_alt).with_alpha(0.45))
            canvas.line(r.x, iy + self.row_h, r.right, iy + self.row_h,
                        Color.parse(theme.border).with_alpha(0.5), 1.0)
            for j, cell in enumerate(row):
                if j >= ncols:
                    break
                val = str(cell)
                col = theme.text
                if val.startswith("+"):
                    col = theme.success
                elif val.startswith("-"):
                    col = theme.danger
                canvas.push_clip(r.x + j * cw + 6, iy, max(0, cw - 12), self.row_h)
                canvas.text(r.x + j * cw + 12, iy + self.row_h * 0.5, val,
                            color=col, size=theme.font_size_sm + 1, family=theme.font_family, valign="middle")
                canvas.pop_clip()
        canvas.pop_clip()


class ChartBar(Widget):
    def __init__(self, labels, values, colors=None, title=None, width=None, height=220, flex=1.0, widget_id=None):
        super().__init__(widget_id, width, height, flex)
        self.labels = [str(l) for l in labels]
        self.values = [float(v) for v in values]
        self.colors = colors
        self.title = title

    def set_data(self, labels, values):
        self.labels = [str(l) for l in labels]
        self.values = [float(v) for v in values]
        return self

    def render(self, canvas, theme):
        if not self.visible or not self.values:
            return
        r = self.rect
        pal = self.colors or theme.chart_palette
        pad_l, pad_r, pad_t, pad_b = 44, 16, (30 if self.title else 16), 30
        if self.title:
            canvas.text(r.x + 8, r.y + 4, self.title, color=theme.text,
                        size=theme.font_size, family=theme.font_family, bold=True)
        px, py = r.x + pad_l, r.y + pad_t
        pw, ph = max(20, r.w - pad_l - pad_r), max(20, r.h - pad_t - pad_b)
        max_v = max(1e-6, max(self.values) * 1.15)

        # Guías horizontales
        for s in range(5):
            t = s / 4.0
            gy = py + ph - t * ph
            canvas.line(px, gy, px + pw, gy, Color.parse(theme.border).with_alpha(0.55), 1.0)
            canvas.text(px - 8, gy, f"{max_v * t:.0f}", color=theme.text_muted,
                        size=theme.font_size_sm - 1, family=theme.font_mono, align="right", valign="middle")

        n = len(self.values)
        slot = pw / n
        bw = max(8, slot * 0.62)
        for i, v in enumerate(self.values):
            bh = (v / max_v) * ph
            bx = px + i * slot + (slot - bw) * 0.5
            by = py + ph - bh
            col = Color.parse(pal[i % len(pal)])
            canvas.linear_gradient(bx, by, bw, max(2, bh), col.lighten(0.12), col.darken(0.12),
                                   vertical=True, radius=5)
            canvas.text(bx + bw * 0.5, by - 12, f"{v:.0f}", color=theme.text,
                        size=theme.font_size_sm - 1, family=theme.font_mono, bold=True, align="center")
            lbl = self.labels[i] if i < len(self.labels) else ""
            canvas.text(bx + bw * 0.5, py + ph + 10, lbl, color=theme.text_muted,
                        size=theme.font_size_sm - 1, family=theme.font_family, align="center")


class ChartLine(Widget):
    def __init__(self, labels, series, title=None, area=True, width=None, height=220, flex=1.0, widget_id=None):
        """series: lista de dicts {name, values, color} o lista de listas de números."""
        super().__init__(widget_id, width, height, flex)
        self.labels = [str(l) for l in labels]
        self.series = series
        self.title = title
        self.area = area

    def render(self, canvas, theme):
        if not self.visible or not self.series:
            return
        r = self.rect
        pal = theme.chart_palette
        norm_series = []
        for i, s in enumerate(self.series):
            if isinstance(s, dict):
                norm_series.append((s.get("name", f"S{i+1}"), [float(v) for v in s["values"]], s.get("color", pal[i % len(pal)])))
            else:
                norm_series.append((f"S{i+1}", [float(v) for v in s], pal[i % len(pal)]))

        all_vals = [v for _, vs, _ in norm_series for v in vs]
        if not all_vals:
            return
        max_v = max(all_vals) * 1.15
        min_v = min(0.0, min(all_vals))
        span = max(1e-6, max_v - min_v)

        pad_l, pad_r, pad_t, pad_b = 44, 18, (32 if self.title else 16), 34
        if self.title:
            canvas.text(r.x + 8, r.y + 4, self.title, color=theme.text,
                        size=theme.font_size, family=theme.font_family, bold=True)
        # Leyenda superior derecha
        lx = r.right - pad_r
        for name, _, col in reversed(norm_series):
            nw = canvas.measure_text(name, theme.font_size_sm - 1, theme.font_family).x
            lx -= nw
            canvas.text(lx, r.y + 6, name, color=theme.text_muted,
                        size=theme.font_size_sm - 1, family=theme.font_family)
            lx -= 14
            canvas.circle(lx + 4, r.y + 12, 4, fill=col)
            lx -= 12

        px, py = r.x + pad_l, r.y + pad_t
        pw, ph = max(20, r.w - pad_l - pad_r), max(20, r.h - pad_t - pad_b)
        for s in range(5):
            t = s / 4.0
            gy = py + ph - t * ph
            canvas.line(px, gy, px + pw, gy, Color.parse(theme.border).with_alpha(0.5), 1.0)
            canvas.text(px - 8, gy, f"{min_v + span * t:.0f}", color=theme.text_muted,
                        size=theme.font_size_sm - 1, family=theme.font_mono, align="right", valign="middle")

        n_lbl = max(1, len(self.labels))
        for i, lbl in enumerate(self.labels):
            lx_p = px + pw * (i / max(1, n_lbl - 1))
            canvas.text(lx_p, py + ph + 10, lbl, color=theme.text_muted,
                        size=theme.font_size_sm - 1, family=theme.font_family, align="center")

        for _, vals, col in norm_series:
            c = Color.parse(col)
            pts = []
            denom = max(1, len(vals) - 1)
            for i, v in enumerate(vals):
                pts.append([px + pw * (i / denom), py + ph - ((v - min_v) / span) * ph])
            if self.area and len(pts) >= 2:
                poly = [[pts[0][0], py + ph]] + pts + [[pts[-1][0], py + ph]]
                canvas.polygon(poly, fill=c.with_alpha(0.16))
            canvas.polyline(pts, color=c, width=2.5)
            for p in pts:
                canvas.circle(p[0], p[1], 3.8, fill=theme.surface, stroke=c, stroke_width=2.0)


class ChartPie(Widget):
    def __init__(self, labels, values, donut=True, center_label="", colors=None,
                 width=None, height=210, flex=1.0, widget_id=None):
        super().__init__(widget_id, width, height, flex)
        self.labels = [str(l) for l in labels]
        self.values = [max(0.0, float(v)) for v in values]
        self.donut = bool(donut)
        self.center_label = str(center_label)
        self.colors = colors

    def render(self, canvas, theme):
        if not self.visible or not self.values:
            return
        r = self.rect
        pal = self.colors or theme.chart_palette
        total = sum(self.values) or 1.0
        radius = max(24, min(r.w * 0.22, r.h * 0.39))
        cx = r.x + radius + 8
        cy = r.cy
        start = -90.0
        for i, v in enumerate(self.values):
            sweep = (v / total) * 360.0
            col = pal[i % len(pal)]
            if self.donut:
                canvas.ring_segment(cx, cy, radius, radius * 0.58, start, start + sweep - 1.2, fill=col)
            else:
                canvas.pie(cx, cy, radius, start, start + sweep, fill=col, stroke=theme.surface, stroke_width=2.0)
            start += sweep
        if self.donut and self.center_label:
            canvas.text(cx, cy, self.center_label, color=theme.text, size=theme.font_size_sm + 1,
                        family=theme.font_family, bold=True, align="center", valign="middle")

        # Leyenda lateral ajustada al ancho disponible
        lx = cx + radius + 16
        ly = r.y + max(10, (r.h - len(self.labels) * 24) * 0.5)
        canvas.push_clip(r.x, r.y, r.w, r.h)
        for i, (lbl, v) in enumerate(zip(self.labels, self.values)):
            pct = (v / total) * 100.0
            col = pal[i % len(pal)]
            canvas.rect(lx, ly + 4, 11, 11, fill=col, radius=3)
            canvas.text(lx + 17, ly + 9.5, f"{lbl} ({pct:.0f}%)", color=theme.text_muted,
                        size=theme.font_size_sm - 0.5, family=theme.font_family, valign="middle")
            ly += 24
        canvas.pop_clip()


# =====================================================================
# 5. VISTAS DE RENDERIZADO PERSONALIZADO (CanvasView, Scene3DView, ImageView)
# =====================================================================

class CanvasView(Widget):
    """Incrusta un lienzo de dibujo Script personalizado dentro de cualquier layout."""

    def __init__(self, on_draw=None, width=None, height=260, flex=1.0, bg=None, radius=10, widget_id=None):
        super().__init__(widget_id, width, height, flex, bg=bg, radius=radius)
        self._draw_fn = on_draw
        self.on_pointer_down = Signal()
        self.on_pointer_move = Signal()
        self.on_pointer_up = Signal()
        self._dt = 0.016

    def set_drawer(self, fn):
        self._draw_fn = fn
        return self

    def update(self, dt):
        self._dt = dt

    def handle_mouse_down(self, x, y, button=1):
        self.on_pointer_down.emit(x - self.rect.x, y - self.rect.y, button)
        return True

    def handle_mouse_move(self, x, y):
        self.on_pointer_move.emit(x - self.rect.x, y - self.rect.y)
        return True

    def handle_mouse_up(self, x, y, button=1):
        self.on_pointer_up.emit(x - self.rect.x, y - self.rect.y, button)
        return True

    def render(self, canvas, theme):
        if not self.visible:
            return
        r = self.rect
        canvas.rect(r.x, r.y, r.w, r.h, fill=self.bg or theme.input_bg,
                    stroke=self.border or theme.border, stroke_width=1.0, radius=self.radius)
        if self._draw_fn:
            canvas.push_clip(r.x + 1, r.y + 1, max(0, r.w - 2), max(0, r.h - 2))
            canvas.save()
            canvas.translate(r.x, r.y)
            self._draw_fn(canvas, r.w, r.h, self._dt)
            canvas.restore()
            canvas.pop_clip()


class Scene3DView(Widget):
    """Incrusta una escena 3D con órbita interactiva con el ratón."""

    def __init__(self, scene, mode="shaded", width=None, height=280, flex=1.0, widget_id=None):
        super().__init__(widget_id, width, height, flex, radius=10)
        self.scene = scene
        self.mode = mode
        self._dragging = False
        self._last_x = 0
        self._last_y = 0
        self.azimuth = 35.0
        self.elevation = 22.0
        self.distance = 6.2

    def handle_mouse_down(self, x, y, button=1):
        self._dragging = True
        self._last_x = x
        self._last_y = y
        return True

    def handle_mouse_move(self, x, y):
        if self._dragging:
            dx = x - self._last_x
            dy = y - self._last_y
            self._last_x = x
            self._last_y = y
            self.azimuth += dx * 0.6
            self.elevation = max(-80.0, min(80.0, self.elevation + dy * 0.45))
            self.scene.camera.orbit(self.distance, self.azimuth, self.elevation)
            return True
        return False

    def handle_mouse_up(self, x, y, button=1):
        self._dragging = False
        return True

    def handle_scroll(self, delta_y):
        self.distance = max(2.2, min(20.0, self.distance - delta_y * 0.5))
        self.scene.camera.orbit(self.distance, self.azimuth, self.elevation)
        return True

    def render(self, canvas, theme):
        if not self.visible or self.scene is None:
            return
        r = self.rect
        self.scene.render(canvas, r.x, r.y, r.w, r.h, mode=self.mode, clear_bg=True)
        canvas.rect(r.x, r.y, r.w, r.h, fill=None, stroke=theme.border,
                    stroke_width=1.0, radius=self.radius)


class ImageView(Widget):
    def __init__(self, surface=None, width=None, height=180, flex=0.0, widget_id=None):
        super().__init__(widget_id, width, height, flex)
        self.surface = surface

    def set_image(self, surface):
        self.surface = surface
        return self

    def render(self, canvas, theme):
        if not self.visible or self.surface is None:
            return
        r = self.rect
        canvas.image(self.surface, r.x, r.y, r.w, r.h)


class StatusBar(Widget):
    def __init__(self, left_text="Listo", right_text="", height=28, widget_id=None):
        super().__init__(widget_id, height=height)
        self.left_text = str(left_text)
        self.right_text = str(right_text)

    def set_text(self, left=None, right=None):
        if left is not None:
            self.left_text = str(left)
        if right is not None:
            self.right_text = str(right)
        return self

    def render(self, canvas, theme):
        if not self.visible:
            return
        r = self.rect
        canvas.rect(r.x, r.y, r.w, r.h, fill=theme.header_bg)
        canvas.line(r.x, r.y, r.right, r.y, theme.border, 1.0)
        canvas.text(r.x + 14, r.cy, self.left_text, color=theme.text_muted,
                    size=theme.font_size_sm, family=theme.font_family, valign="middle")
        if self.right_text:
            canvas.text(r.right - 14, r.cy, self.right_text, color=theme.text_muted,
                        size=theme.font_size_sm, family=theme.font_mono, align="right", valign="middle")


# =====================================================================
# 6. NAMESPACE `ui` PARA SCRIPT
# =====================================================================

class UINamespace:
    def vbox(self, padding=0, gap=10, bg=None, border=None, radius=0, width=None, height=None, flex=0.0, id=None, align="stretch", shadow=False):
        return VBox(padding, gap, bg, border, radius, width, height, flex, id, align, shadow)

    def hbox(self, padding=0, gap=10, bg=None, border=None, radius=0, width=None, height=None, flex=0.0, id=None, align="stretch", shadow=False):
        return HBox(padding, gap, bg, border, radius, width, height, flex, id, align, shadow)

    def card(self, title=None, subtitle=None, padding=16, gap=10, width=None, height=None, flex=0.0, id=None, shadow=True):
        return Card(title, subtitle, padding, gap, width, height, flex, id, shadow)

    def grid(self, cols=2, gap=12, padding=0, width=None, height=None, flex=0.0, id=None):
        return Grid(cols, gap, padding, width, height, flex, id)

    def spacer(self, width=0, height=0, flex=1.0):
        return Spacer(width, height, flex)

    def tabs(self, tabs=None, active=0, flex=1.0, width=None, height=None, id=None):
        return Tabs(tabs, active, flex, width, height, id)

    def scroll_view(self, padding=8, gap=8, width=None, height=200, flex=0.0, id=None):
        return ScrollView(padding, gap, width, height, flex, id)

    def modal(self, title="Diálogo", width=420, height=240, id=None):
        return Modal(title, width, height, id)

    def label(self, text_val="", size=None, color=None, bold=False, align="left", family=None, width=None, height=None, flex=0.0, id=None):
        return Label(text_val, size, color, bold, align, family, width, height, flex, id)

    def heading(self, text_val="", size=22, color=None, id=None):
        return Label(text_val, size=size, color=color, bold=True, widget_id=id)

    def badge(self, text_val="Badge", variant="primary", width=None, height=24, id=None):
        return Badge(text_val, variant, width, height, id)

    def separator(self, vertical=False, color=None, id=None):
        return Separator(vertical, color, id)

    def stat_card(self, title="KPI", value="0", delta=None, variant="primary", sparkline=None, width=None, height=112, flex=1.0, id=None):
        return StatCard(title, value, delta, variant, sparkline, width, height, flex, id)

    def button(self, text_val="Botón", variant="primary", on_click=None, width=None, height=38, flex=0.0, id=None, radius=None):
        return Button(text_val, variant, on_click, width, height, flex, id, radius)

    def checkbox(self, label="", checked=False, on_change=None, width=None, height=28, id=None):
        return Checkbox(label, checked, on_change, width, height, id)

    def toggle(self, label="", value=False, on_change=None, width=None, height=30, id=None):
        return Toggle(label, value, on_change, width, height, id)

    def radio_group(self, options, selected=0, horizontal=False, on_change=None, width=None, id=None):
        return RadioGroup(options, selected, horizontal, on_change, width, id)

    def slider(self, min_val=0.0, max_val=100.0, value=50.0, label=None, show_value=True, on_change=None, width=None, height=34, flex=0.0, id=None):
        return Slider(min_val, max_val, value, label, show_value, on_change, width, height, flex, id)

    def progress(self, value=0.6, label=None, show_pct=True, variant="primary", width=None, height=22, flex=0.0, id=None):
        return ProgressBar(value, label, show_pct, variant, width, height, flex, id)

    def input(self, value="", placeholder="Escribe aquí...", password=False, on_change=None, on_submit=None, width=None, height=38, flex=0.0, id=None):
        return TextInput(value, placeholder, password, on_change, on_submit, width, height, flex, id)

    def number_input(self, value=0, min_val=0, max_val=100, step=1, on_change=None, width=136, height=36, id=None):
        return NumberInput(value, min_val, max_val, step, on_change, width, height, id)

    def dropdown(self, options, selected=0, on_change=None, width=None, height=38, flex=0.0, id=None):
        return Dropdown(options, selected, on_change, width, height, flex, id)

    def color_picker(self, palette=None, selected=0, on_change=None, width=None, height=34, id=None):
        return ColorPicker(palette, selected, on_change, width, height, id)

    def list_view(self, items=None, selected=-1, on_change=None, width=None, height=180, flex=0.0, id=None):
        return ListView(items, selected, on_change, width, height, flex, id)

    def table(self, headers, rows, on_change=None, width=None, height=None, flex=1.0, id=None):
        return Table(headers, rows, on_change, width, height, flex, id)

    def chart_bar(self, labels, values, colors=None, title=None, width=None, height=220, flex=1.0, id=None):
        return ChartBar(labels, values, colors, title, width, height, flex, id)

    def chart_line(self, labels, series, title=None, area=True, width=None, height=220, flex=1.0, id=None):
        return ChartLine(labels, series, title, area, width, height, flex, id)

    def chart_pie(self, labels, values, donut=True, center_label="", colors=None, width=None, height=210, flex=1.0, id=None):
        return ChartPie(labels, values, donut, center_label, colors, width, height, flex, id)

    def canvas_view(self, on_draw=None, width=None, height=260, flex=1.0, bg=None, radius=10, id=None):
        return CanvasView(on_draw, width, height, flex, bg, radius, id)

    def scene3d_view(self, scene, mode="shaded", width=None, height=280, flex=1.0, id=None):
        return Scene3DView(scene, mode, width, height, flex, id)

    def image_view(self, surface=None, width=None, height=180, flex=0.0, id=None):
        return ImageView(surface, width, height, flex, id)

    def status_bar(self, left_text="Listo", right_text="", height=28, id=None):
        return StatusBar(left_text, right_text, height, id)
