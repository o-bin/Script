"""
script_gui.theme
================
Sistema de temas visuales para widgets e interfaces gráficas.
Incluye temas predefinidos modernos: dark, light, nord, dracula, ocean.
"""

from .core import Color


class Theme:
    """Define paleta de colores, tipografía, radios y espaciado."""

    def __init__(self, name="dark", **overrides):
        self.name = name
        # Valores por defecto (dark moderno)
        self.bg = "#0f172a"
        self.surface = "#1e293b"
        self.surface_alt = "#273549"
        self.surface_hover = "#334155"
        self.surface_active = "#475569"
        self.border = "#334155"
        self.border_focus = "#6366f1"
        self.text = "#f1f5f9"
        self.text_muted = "#94a3b8"
        self.text_inverse = "#0f172a"
        self.primary = "#6366f1"
        self.primary_hover = "#818cf8"
        self.primary_active = "#4f46e5"
        self.primary_text = "#ffffff"
        self.secondary = "#334155"
        self.secondary_hover = "#475569"
        self.success = "#10b981"
        self.warning = "#f59e0b"
        self.danger = "#ef4444"
        self.info = "#0ea5e9"
        self.shadow = "rgba(0,0,0,0.35)"
        self.overlay = "rgba(2,6,23,0.65)"
        self.input_bg = "#0b1220"
        self.sidebar_bg = "#0b1120"
        self.header_bg = "#111827"
        self.chart_palette = [
            "#6366f1", "#10b981", "#f59e0b", "#0ea5e9",
            "#ec4899", "#8b5cf6", "#14b8a6", "#f97316",
        ]

        # Tipografía y métricas
        self.font_family = "DejaVu Sans"
        self.font_mono = "DejaVu Sans Mono"
        self.font_size = 13
        self.font_size_sm = 11
        self.font_size_lg = 16
        self.font_size_xl = 22
        self.font_size_2xl = 28
        self.radius_sm = 6
        self.radius = 10
        self.radius_lg = 14
        self.padding_sm = 8
        self.padding = 12
        self.padding_lg = 18
        self.gap = 10

        for k, v in overrides.items():
            setattr(self, k, v)

    def clone(self, **overrides):
        data = dict(self.__dict__)
        data.update(overrides)
        return Theme(**data)

    def get(self, key, default=None):
        return getattr(self, key, default)

    def set(self, key, value):
        setattr(self, key, value)
        return self

    def accent_for(self, variant="primary"):
        mapping = {
            "primary": self.primary,
            "secondary": self.secondary,
            "success": self.success,
            "warning": self.warning,
            "danger": self.danger,
            "info": self.info,
            "ghost": "transparent",
        }
        return mapping.get(variant, self.primary)

    def text_on(self, bg_color):
        c = Color.parse(bg_color)
        if c is None or c.a < 20:
            return self.text
        return c.contrast_text("#0f172a", "#ffffff")

    def __repr__(self):
        return f"Theme({self.name!r})"


PRESET_THEMES = {
    "dark": Theme(name="dark"),
    "light": Theme(
        name="light",
        bg="#f1f5f9",
        surface="#ffffff",
        surface_alt="#f8fafc",
        surface_hover="#e2e8f0",
        surface_active="#cbd5e1",
        border="#cbd5e1",
        border_focus="#4f46e5",
        text="#0f172a",
        text_muted="#64748b",
        text_inverse="#ffffff",
        primary="#4f46e5",
        primary_hover="#6366f1",
        primary_active="#4338ca",
        primary_text="#ffffff",
        secondary="#e2e8f0",
        secondary_hover="#cbd5e1",
        success="#059669",
        warning="#d97706",
        danger="#dc2626",
        info="#0284c7",
        shadow="rgba(15,23,42,0.12)",
        overlay="rgba(15,23,42,0.45)",
        input_bg="#ffffff",
        sidebar_bg="#0f172a",
        header_bg="#ffffff",
    ),
    "nord": Theme(
        name="nord",
        bg="#2e3440",
        surface="#3b4252",
        surface_alt="#434c5e",
        surface_hover="#4c566a",
        surface_active="#5e6980",
        border="#4c566a",
        border_focus="#88c0d0",
        text="#eceff4",
        text_muted="#d8dee9",
        text_inverse="#2e3440",
        primary="#88c0d0",
        primary_hover="#8fbcbb",
        primary_active="#5e81ac",
        primary_text="#2e3440",
        secondary="#434c5e",
        secondary_hover="#4c566a",
        success="#a3be8c",
        warning="#ebcb8b",
        danger="#bf616a",
        info="#81a1c1",
        input_bg="#292e39",
        sidebar_bg="#272c36",
        header_bg="#323845",
        chart_palette=["#88c0d0", "#a3be8c", "#ebcb8b", "#b48ead", "#d08770", "#bf616a", "#81a1c1", "#8fbcbb"],
    ),
    "dracula": Theme(
        name="dracula",
        bg="#1e1f29",
        surface="#282a36",
        surface_alt="#313442",
        surface_hover="#44475a",
        surface_active="#55586e",
        border="#44475a",
        border_focus="#bd93f9",
        text="#f8f8f2",
        text_muted="#9aa5ce",
        text_inverse="#1e1f29",
        primary="#bd93f9",
        primary_hover="#caa9fa",
        primary_active="#a370f7",
        primary_text="#1e1f29",
        secondary="#44475a",
        secondary_hover="#565a70",
        success="#50fa7b",
        warning="#f1fa8c",
        danger="#ff5555",
        info="#8be9fd",
        input_bg="#1a1b24",
        sidebar_bg="#191a21",
        header_bg="#21222c",
        chart_palette=["#bd93f9", "#50fa7b", "#ff79c6", "#8be9fd", "#f1fa8c", "#ffb86c", "#ff5555", "#6272a4"],
    ),
    "ocean": Theme(
        name="ocean",
        bg="#061826",
        surface="#0b253a",
        surface_alt="#11324d",
        surface_hover="#184366",
        surface_active="#1e537d",
        border="#1b4666",
        border_focus="#00d4ff",
        text="#e6f4ff",
        text_muted="#7eb0d5",
        text_inverse="#061826",
        primary="#0ea5e9",
        primary_hover="#38bdf8",
        primary_active="#0284c7",
        primary_text="#041524",
        secondary="#11324d",
        secondary_hover="#184366",
        success="#2dd4bf",
        warning="#fbbf24",
        danger="#fb7185",
        info="#38bdf8",
        input_bg="#04121d",
        sidebar_bg="#04111c",
        header_bg="#082032",
        chart_palette=["#38bdf8", "#2dd4bf", "#818cf8", "#fbbf24", "#fb7185", "#a78bfa", "#34d399", "#f472b6"],
    ),
}


def get_theme(name_or_theme="dark"):
    if isinstance(name_or_theme, Theme):
        return name_or_theme
    return PRESET_THEMES.get(str(name_or_theme).lower(), PRESET_THEMES["dark"])


def list_themes():
    return list(PRESET_THEMES.keys())
