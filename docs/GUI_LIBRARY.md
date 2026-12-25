# Librería GUI y Motor de Renderizado para Script (`script_gui`)

`script_gui` es una librería completa de interfaces gráficas retenidas y renderizado 2D/3D integrada directamente en el intérprete de **Script** ([`main.py`](../main.py)).

No requiere dependencias externas obligatorias: usa **Tkinter** para ventanas interactivas y **Pillow** (si está instalado) para rasterización RGBA con anti-aliasing real, composición alpha, gradientes, filtros y fuentes TrueType, además de exportación vectorial **SVG**.

---

## Ejecución Rápida

```bash
# Modo ventana interactiva
python3 main.py examples/dashboard.script

# Modo headless (sin ventana) con captura automática PNG
python3 main.py examples/dashboard.script --headless --screenshot dashboard.png

# Animación limitada a N fotogramas
python3 main.py examples/game_pong.script --headless --frames 45 --screenshot pong.png
```

---

## Namespaces Disponibles en `.script`

| Namespace | Propósito |
| --- | --- |
| `gui` | Ventanas, bucle de eventos, temas, estado reactivo y control headless. |
| `gfx` | Motor de renderizado 2D (`Canvas2D`, `Surface`, `Camera2D`, partículas, PNG/SVG). |
| `gfx3d` | Motor de renderizado 3D por software (`Scene3D`, `Camera3D`, `Mesh3D`, primitivas, `.obj`). |
| `ui` | Widgets de interfaz gráfica, layouts flexbox/grid y gráficos de datos. |
| `colors` | Parseo, conversión, mezcla y paleta de colores RGBA/HSL/HEX. |
| `mathx` | Trigonometría, clamping, interpolación, RNG determinista y ruido procedural 2D/fBM. |
| `vec` | Vectores `Vec2`, `Vec3`, rectángulos `Rect` y matrices 4×4 `Mat4`. |
| `anim` | Funciones de easing, `Tween` y resortes `Spring`. |
| `ds` | Utilidades de listas, mapas, cadenas, lógica booleana, tiempo y archivos JSON. |

---

## 1. Ventanas y Estado (`gui`)

```rust
var state = gui.state();
state.set("contador", 0);

var win = gui.window("Mi App", 960, 640, "dark", 60);
win.set_theme("nord"); // "dark", "light", "nord", "dracula", "ocean"
win.toast("¡Operación completada!", "success", 2.5);
win.screenshot("captura.png");
win.save_svg("captura.svg");
win.run();
```

### Métodos principales de `Window`
- `set_title(title)`, `set_theme(name)`, `set_root(widget)`, `add_modal(modal)`
- `find(widget_id)` — busca un widget por su identificador en todo el árbol.
- `toast(text, variant, duration)` — muestra notificaciones flotantes.
- `on_draw(fn(canvas, w, h, dt))`, `on_update(fn(dt))`
- `on_key_down(fn(sym, char))`, `on_key_up(fn(sym))`
- `on_mouse_down(fn(x, y, btn))`, `on_mouse_up(fn(x, y, btn))`, `on_mouse_move(fn(x, y))`
- `on_resize(fn(w, h))`, `on_close(fn())`
- `is_key_down(sym)`, `mouse_x()`, `mouse_y()`, `is_mouse_down()`
- `simulate_click(x, y)`, `simulate_move(x, y)`, `simulate_key(sym, char)`, `simulate_scroll(x, y, dy)`
- `step(dt)`, `render_frame(record_svg)`, `screenshot(path)`, `save_svg(path)`, `close()`

---

## 2. Motor de Renderizado 2D (`gfx`)

```rust
var c = gfx.canvas(800, 600, "#0b1026", true); // true = registrar SVG
c.linear_gradient(0, 0, 800, 600, "#0f172a", "#312e81", true, 0);
c.radial_gradient(400, 300, 140, "rgba(251,191,36,0.5)", "rgba(251,191,36,0.0)");
c.rect(40, 40, 220, 100, "#1e293b", "#6366f1", 2, 12);
c.circle(400, 300, 60, "#facc15");
c.star(160, 120, 22, 9, 5, "#fde68a");
c.bezier_cubic(50, 500, 200, 300, 500, 550, 750, 350, "#38bdf8", 3);
c.text(56, 72, "Hola Script", "#ffffff", 24, "sans", true);
c.save_png("salida.png");
c.save_svg("salida.svg");
```

### Características de `Canvas2D`
- **Primitivas:** `line`, `dashed_line`, `arrow`, `polyline`, `rect`, `shadow`, `circle`, `ellipse`, `arc`, `pie`, `ring_segment`, `polygon`, `triangle`, `regular_polygon`, `star`, `bezier_quad`, `bezier_cubic`, `grid`.
- **Gradientes:** `linear_gradient`, `radial_gradient`.
- **Estado y Transformaciones:** `save`, `restore`, `reset_transform`, `translate`, `rotate`, `rotate_deg`, `scale`, `set_opacity`, `push_clip`, `pop_clip`.
- **Texto:** `measure_text`, `text`, `text_wrapped`.
- **Imágenes y Filtros (`Surface`):** `gfx.load_image(path)`, `resize`, `rotate`, `flip_h`, `flip_v`, `crop`, `blur`, `sharpen`, `grayscale`, `invert`, `get_pixel`, `set_pixel`, `save`.
- **Escena:** `gfx.camera(x, y, zoom, rotation)` con `shake(mag, dur)` y `gfx.particles(max_particles)`.

---

## 3. Motor de Renderizado 3D (`gfx3d`)

```rust
var scene = gfx3d.scene(ds.none(), "#070d1f");
scene.camera.orbit(7.5, 38, 24);
scene.set_light(0.55, 0.85, 0.5, 0.25);

var cube = gfx3d.cube(1.5, "#6366f1");
cube.set_pos(-1.5, 0.8, 0);
scene.add(cube);

var torus = gfx3d.torus(0.95, 0.34, 24, 16, "#ec4899");
torus.set_pos(1.4, 1.1, 0);
scene.add(torus);

// Modos: "shaded", "shaded_wire", "wireframe", "solid"
scene.render(canvas, 0, 0, 800, 600, "shaded");
```

Primitivas incluidas: `cube`, `pyramid`, `sphere`, `cylinder`, `torus`, `mesh(vertices, faces, color)` y `load_obj(path, color, scale)`.

---

## 4. Kit de Widgets y Layouts (`ui`)

- **Contenedores y Layouts:** `vbox`, `hbox`, `grid`, `card`, `tabs`, `scroll_view`, `modal`, `spacer`, `separator`, `status_bar`.
- **Básicos:** `heading`, `label`, `badge`, `stat_card`, `button` (`primary`, `secondary`, `success`, `warning`, `danger`, `info`, `outline`, `ghost`).
- **Entradas:** `checkbox`, `toggle`, `radio_group`, `slider`, `progress`, `input`, `number_input`, `dropdown`, `color_picker`.
- **Datos:** `list_view`, `table`, `chart_bar`, `chart_line`, `chart_pie`.
- **Vistas de renderizado:** `canvas_view`, `scene3d_view`, `image_view`.

---

## Ejemplos Incluidos

| Archivo | Descripción |
| --- | --- |
| [`examples/dashboard.script`](../examples/dashboard.script) | Panel ejecutivo completo con sidebar, KPIs, gráficos de barras/líneas/dona, tabla, modal y selector de temas. |
| [`examples/scene_2d.script`](../examples/scene_2d.script) | Escena 2D con cielo crepuscular, montañas parallax, agua, curvas Bézier, estrellas, partículas y exportación PNG + SVG. |
| [`examples/scene_3d.script`](../examples/scene_3d.script) | Visor 3D interactivo con cubo, toroide, esfera, pirámide y cilindro con iluminación y órbita de cámara. |
| [`examples/form_app.script`](../examples/form_app.script) | Catálogo de controles de formulario, pestañas, radio buttons, checkboxes, toggle, sliders y barras de progreso. |
| [`examples/game_pong.script`](../examples/game_pong.script) | Mini-juego Pong interactivo con física, IA básica, partículas y entrada de teclado. |
| [`examples/paint_app.script`](../examples/paint_app.script) | Aplicación de dibujo libre con selector de color, grosor de pincel y exportación PNG. |
