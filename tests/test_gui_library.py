"""
tests/test_gui_library.py
=========================
Suite de pruebas automatizadas para script_gui y su integración con Script.
"""

import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import main as script_main
import script_gui
from script_gui.core import Color, Mat4, MathX, Rect, State, Vec2, Vec3
from script_gui.renderer import Canvas2D, ParticleEmitter, Surface
from script_gui.renderer3d import Gfx3DNamespace
from script_gui.theme import get_theme, list_themes
from script_gui.widgets import UINamespace
from script_gui.window import Window


class TestReservedWordSafety(unittest.TestCase):
    """Ningún método o atributo público de los namespaces debe colisionar con Script."""

    def test_no_script_keyword_collisions(self):
        reserved = set(script_main.KEYWORDS) | set(script_main.STRUCT_TYPES)
        env = {}
        script_gui.inject_into_globals(env)
        for ns_name, ns in env.items():
            self.assertNotIn(ns_name, reserved, f"Namespace '{ns_name}' es palabra reservada")
            for attr in dir(ns):
                if attr.startswith("_"):
                    continue
                self.assertNotIn(
                    attr, reserved,
                    f"Atributo '{ns_name}.{attr}' colisiona con palabra reservada de Script",
                )


class TestCore(unittest.TestCase):
    def test_vectors_and_rect(self):
        a = Vec2(3, 4)
        self.assertAlmostEqual(a.length(), 5.0)
        self.assertAlmostEqual(a.normalized().length(), 1.0)
        b = Vec3(1, 0, 0).cross(Vec3(0, 1, 0))
        self.assertAlmostEqual(b.z, 1.0)
        r = Rect(10, 20, 100, 50)
        self.assertTrue(r.contains(50, 40))
        self.assertFalse(r.contains(5, 40))
        self.assertTrue(r.intersects(Rect(50, 40, 20, 20)))

    def test_mat4_transform(self):
        m = Mat4.translation(5, -2, 3)
        p = m.transform_point(Vec3(1, 2, 3))
        self.assertAlmostEqual(p.x, 6.0)
        self.assertAlmostEqual(p.y, 0.0)
        self.assertAlmostEqual(p.z, 6.0)

    def test_color_parsing_and_mixing(self):
        c1 = Color.parse("#ff0000")
        c2 = Color.parse("rgb(0, 0, 255)")
        mid = c1.mix(c2, 0.5)
        self.assertEqual(mid.r, 128)
        self.assertEqual(mid.b, 128)
        c3 = Color.parse("rgba(10, 20, 30, 0.5)")
        self.assertEqual(c3.a, 128)
        self.assertEqual(Color.parse("#ffffff").contrast_text(), "#0f172a")

    def test_state_reactivity(self):
        st = State({"count": 0})
        seen = []
        st.watch("count", lambda nv, ov: seen.append((ov, nv)))
        st.inc("count", 3)
        st.set("count", 10)
        self.assertEqual(st.count, 10)
        self.assertEqual(seen, [(0, 3), (3, 10)])

    def test_mathx_noise(self):
        mx = MathX()
        mx.rand_seed(7)
        n1 = mx.fbm2d(1.5, 2.3, 4, 99)
        self.assertTrue(0.0 <= n1 <= 1.0)
        self.assertAlmostEqual(mx.clamp(15, 0, 10), 10)


class TestRenderer2DAndSVG(unittest.TestCase):
    def test_primitives_png_and_svg(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = Canvas2D(320, 240, bg="#0f172a", record_svg=True)
            c.linear_gradient(0, 0, 320, 120, "#0f172a", "#312e81", True, 0)
            c.radial_gradient(160, 120, 60, "rgba(251,191,36,0.5)", "rgba(251,191,36,0.0)")
            c.rect(20, 20, 120, 60, "#1e293b", "#6366f1", 2, 10)
            c.circle(220, 80, 30, "#10b981")
            c.star(100, 160, 24, 10, 5, "#facc15")
            c.bezier_cubic(20, 200, 100, 120, 220, 230, 300, 150, "#38bdf8", 3)
            c.text(30, 36, "Prueba 2D", "#ffffff", 16, "sans", True)

            png = os.path.join(tmp, "out.png")
            svg = os.path.join(tmp, "out.svg")
            c.save_png(png)
            c.save_svg(svg)
            self.assertTrue(os.path.isfile(png) and os.path.getsize(png) > 500)
            self.assertTrue(os.path.isfile(svg))
            with open(svg, "r", encoding="utf-8") as f:
                self.assertIn("<svg", f.read())

    def test_alpha_compositing_blends(self):
        c = Canvas2D(64, 64, bg="#0f172a")
        c.rect(0, 0, 64, 64, fill="rgba(255, 0, 0, 0.5)")
        px = c.surface.get_pixel(32, 32)
        self.assertEqual(px.a, 255)
        self.assertGreater(px.r, 100)
        self.assertGreater(px.b, 10)

    def test_surface_filters(self):
        s = Surface(64, 64, bg="#6366f1")
        self.assertEqual(s.resize(32, 32).width, 32)
        self.assertEqual(s.blur(2).width, 64)
        self.assertEqual(s.grayscale().width, 64)
        self.assertEqual(s.invert().get_pixel(0, 0).r, 255 - 99)

    def test_particles(self):
        em = ParticleEmitter(50)
        em.emit(100, 100, count=20)
        self.assertEqual(em.count(), 20)
        em.update(0.1)
        self.assertGreater(em.count(), 0)
        c = Canvas2D(200, 200, bg="#000000")
        em.draw(c)


class TestRenderer3D(unittest.TestCase):
    def test_scene_modes(self):
        g3 = Gfx3DNamespace()
        scene = g3.scene(bg="#070d1f")
        scene.camera.orbit(6.5, 35, 22)
        scene.add(g3.cube(1.2, "#6366f1").set_pos(-1.5, 0.6, 0))
        scene.add(g3.torus(0.8, 0.25, 16, 10, "#ec4899").set_pos(0.8, 0.8, 0))
        scene.add(g3.sphere(0.6, 8, 12, "#0ea5e9").set_pos(0, 0.6, -1.8))
        scene.add(g3.pyramid(1.0, 1.3, "#f59e0b").set_pos(1.6, 0, 1.4))
        scene.add(g3.cylinder(0.4, 1.2, 12, "#10b981").set_pos(-1.2, 0.6, 1.6))

        for mode in ("shaded", "shaded_wire", "wireframe", "solid"):
            c = Canvas2D(320, 240, bg="#070d1f")
            scene.render(c, 0, 0, 320, 240, mode=mode)
            # Confirmar que se dibujaron píxeles distintos al fondo
            px = c.surface.image.getcolors(maxcolors=200000)
            self.assertGreater(len(px), 2, f"Modo 3D '{mode}' no renderizó geometría")


class TestWidgetsAndEvents(unittest.TestCase):
    def test_interactive_widget_events(self):
        ui = UINamespace()
        win = Window("Test", 640, 480, theme="dark", headless=True)
        clicks = []
        toggled = []
        typed = []

        root = ui.vbox(16, 12)
        btn = ui.button("OK", "primary", on_click=lambda b: clicks.append(True))
        cb = ui.checkbox("Aceptar", False, on_change=lambda v: toggled.append(v))
        inp = ui.input("", "Nombre", on_change=lambda v: typed.append(v))
        dd = ui.dropdown(["Uno", "Dos", "Tres"], 0)
        root.add_all([btn, cb, inp, dd])
        win.set_root(root)
        win.render_frame()

        # Clic en botón
        win.simulate_click(btn.rect.cx, btn.rect.cy)
        self.assertEqual(len(clicks), 1)

        # Clic en checkbox
        win.simulate_click(cb.rect.x + 10, cb.rect.cy)
        self.assertEqual(toggled, [True])

        # Foco + escritura en TextInput
        win.simulate_click(inp.rect.cx, inp.rect.cy)
        win.simulate_key("H", "H")
        win.simulate_key("i", "i")
        win.simulate_key("BackSpace", "")
        self.assertEqual(inp.value, "H")
        self.assertEqual(typed[-1], "H")

        # Abrir dropdown y seleccionar segunda opción
        win.simulate_click(dd.rect.cx, dd.rect.cy)
        self.assertTrue(dd.open)
        win.simulate_click(dd.rect.cx, dd.rect.bottom + 4 + 34 + 17)
        self.assertEqual(dd.selected, 1)
        self.assertEqual(dd.value(), "Dos")
        self.assertFalse(dd.open)

    def test_all_themes(self):
        for name in list_themes():
            t = get_theme(name)
            self.assertEqual(t.name, name)


class TestScriptExamples(unittest.TestCase):
    """Ejecuta todos los ejemplos .script en modo headless y verifica salida PNG."""

    def test_all_examples_run_headlessly(self):
        examples = [
            ("dashboard.script", 2),
            ("scene_2d.script", 1),
            ("scene_3d.script", 2),
            ("form_app.script", 1),
            ("game_pong.script", 10),
            ("paint_app.script", 1),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for filename, frames in examples:
                script_path = os.path.join(ROOT, "examples", filename)
                out_png = os.path.join(tmp, filename.replace(".script", ".png"))
                res = subprocess.run(
                    [
                        sys.executable,
                        os.path.join(ROOT, "main.py"),
                        script_path,
                        "--headless",
                        "--frames", str(frames),
                        "--screenshot", out_png,
                    ],
                    cwd=tmp,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                self.assertEqual(
                    res.returncode, 0,
                    f"Falló {filename}: stdout={res.stdout} stderr={res.stderr}",
                )
                self.assertTrue(
                    os.path.isfile(out_png) and os.path.getsize(out_png) > 1000,
                    f"No se generó captura válida para {filename}",
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
