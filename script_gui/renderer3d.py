"""
script_gui.renderer3d
=====================
Motor de renderizado 3D por software completo para Script.
Incluye:
- Cámara 3D con proyección en perspectiva y look-at.
- Primitivas procedurales: cubo, esfera, pirámide, cilindro, toroide, plano/rejilla.
- Cargador de mallas Wavefront .OBJ.
- Luces direccionales, ambientales y niebla de profundidad.
- Sombreado plano (Lambert + especular Phong simple), culling de caras traseras,
  ordenamiento por profundidad (algoritmo del pintor).
- Modos: "solid", "wireframe", "shaded", "shaded_wire".
"""

import math
from .core import Color, Mat4, Vec3


class Camera3D:
    def __init__(self, pos=None, target=None, up=None, fov_deg=55.0, near=0.2, far=100.0):
        self.pos = pos if pos is not None else Vec3(0, 2.2, 6.0)
        self.target = target if target is not None else Vec3(0, 0, 0)
        self.up = up if up is not None else Vec3(0, 1, 0)
        self.fov_deg = float(fov_deg)
        self.near = float(near)
        self.far = float(far)

    def set_pos(self, x, y, z):
        self.pos = Vec3(x, y, z)
        return self

    def look_at(self, x, y, z):
        self.target = Vec3(x, y, z)
        return self

    def orbit(self, radius, azimuth_deg, elevation_deg=20.0):
        az = math.radians(azimuth_deg)
        el = math.radians(max(-85.0, min(85.0, elevation_deg)))
        self.pos = Vec3(
            self.target.x + radius * math.cos(el) * math.sin(az),
            self.target.y + radius * math.sin(el),
            self.target.z + radius * math.cos(el) * math.cos(az),
        )
        return self

    def view_matrix(self):
        return Mat4.look_at(self.pos, self.target, self.up)


class Mesh3D:
    def __init__(self, vertices=None, faces=None, color="#6366f1", name="mesh"):
        self.vertices = vertices if vertices is not None else []
        self.faces = faces if faces is not None else []  # Lista de índices [i0, i1, i2, ...]
        self.color = color
        self.name = name
        self.pos = Vec3(0, 0, 0)
        self.rot = Vec3(0, 0, 0)  # radianes
        self.scale_vec = Vec3(1, 1, 1)
        self.specular = 0.35
        self.shininess = 24.0
        self.double_sided = False
        self.wire_color = None

    def set_pos(self, x, y, z):
        self.pos = Vec3(x, y, z)
        return self

    def set_rot(self, rx, ry, rz):
        self.rot = Vec3(rx, ry, rz)
        return self

    def set_rot_deg(self, dx, dy, dz):
        self.rot = Vec3(math.radians(dx), math.radians(dy), math.radians(dz))
        return self

    def set_scale(self, sx, sy=None, sz=None):
        if sy is None:
            sy = sx
        if sz is None:
            sz = sx
        self.scale_vec = Vec3(sx, sy, sz)
        return self

    def set_color(self, color):
        self.color = color
        return self

    def model_matrix(self):
        t = Mat4.translation(self.pos.x, self.pos.y, self.pos.z)
        r = Mat4.rotation_euler(self.rot.x, self.rot.y, self.rot.z)
        s = Mat4.scaling(self.scale_vec.x, self.scale_vec.y, self.scale_vec.z)
        return t.mul(r).mul(s)


def make_cube(size=1.5, color="#6366f1"):
    h = size * 0.5
    verts = [
        Vec3(-h, -h, -h), Vec3(h, -h, -h), Vec3(h, h, -h), Vec3(-h, h, -h),
        Vec3(-h, -h, h), Vec3(h, -h, h), Vec3(h, h, h), Vec3(-h, h, h),
    ]
    faces = [
        [4, 5, 6, 7],  # frente
        [1, 0, 3, 2],  # atrás
        [5, 1, 2, 6],  # derecha
        [0, 4, 7, 3],  # izquierda
        [7, 6, 2, 3],  # arriba
        [0, 1, 5, 4],  # abajo
    ]
    return Mesh3D(verts, faces, color=color, name="cube")


def make_pyramid(base=1.5, height=1.8, color="#f59e0b"):
    h = base * 0.5
    verts = [
        Vec3(-h, 0, -h), Vec3(h, 0, -h), Vec3(h, 0, h), Vec3(-h, 0, h),
        Vec3(0, height, 0),
    ]
    faces = [
        [0, 3, 2, 1],
        [3, 4, 2],
        [2, 4, 1],
        [1, 4, 0],
        [0, 4, 3],
    ]
    return Mesh3D(verts, faces, color=color, name="pyramid")


def make_sphere(radius=0.9, stacks=12, slices=18, color="#0ea5e9"):
    verts = []
    faces = []
    for i in range(stacks + 1):
        phi = math.pi * i / stacks
        y = radius * math.cos(phi)
        r = radius * math.sin(phi)
        for j in range(slices):
            theta = math.tau * j / slices
            verts.append(Vec3(r * math.cos(theta), y, r * math.sin(theta)))
    for i in range(stacks):
        for j in range(slices):
            a = i * slices + j
            b = a + slices
            c = i * slices + (j + 1) % slices + slices
            d = i * slices + (j + 1) % slices
            if i != 0:
                faces.append([a, d, b])
            if i != stacks - 1:
                faces.append([d, c, b])
    return Mesh3D(verts, faces, color=color, name="sphere")


def make_cylinder(radius=0.7, height=1.8, slices=18, color="#10b981"):
    verts = []
    faces = []
    h2 = height * 0.5
    for j in range(slices):
        a = math.tau * j / slices
        verts.append(Vec3(math.cos(a) * radius, -h2, math.sin(a) * radius))
    for j in range(slices):
        a = math.tau * j / slices
        verts.append(Vec3(math.cos(a) * radius, h2, math.sin(a) * radius))
    bot_center = len(verts)
    verts.append(Vec3(0, -h2, 0))
    top_center = len(verts)
    verts.append(Vec3(0, h2, 0))
    for j in range(slices):
        jn = (j + 1) % slices
        faces.append([j, slices + j, slices + jn, jn])
        faces.append([bot_center, j, jn])
        faces.append([top_center, slices + jn, slices + j])
    return Mesh3D(verts, faces, color=color, name="cylinder")


def make_torus(R=1.0, r=0.35, seg_u=22, seg_v=14, color="#ec4899"):
    verts = []
    faces = []
    for i in range(seg_u):
        u = math.tau * i / seg_u
        cu, su = math.cos(u), math.sin(u)
        for j in range(seg_v):
            v = math.tau * j / seg_v
            cv, sv = math.cos(v), math.sin(v)
            x = (R + r * cv) * cu
            y = r * sv
            z = (R + r * cv) * su
            verts.append(Vec3(x, y, z))
    for i in range(seg_u):
        inext = (i + 1) % seg_u
        for j in range(seg_v):
            jnext = (j + 1) % seg_v
            a = i * seg_v + j
            b = inext * seg_v + j
            c = inext * seg_v + jnext
            d = i * seg_v + jnext
            faces.append([a, b, c, d])
    return Mesh3D(verts, faces, color=color, name="torus")


def load_obj(path, color="#94a3b8", scale=1.0):
    verts = []
    faces = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split()
            if not parts:
                continue
            if parts[0] == "v" and len(parts) >= 4:
                verts.append(Vec3(float(parts[1]) * scale, float(parts[2]) * scale, float(parts[3]) * scale))
            elif parts[0] == "f" and len(parts) >= 4:
                idx = [int(p.split("/")[0]) - 1 for p in parts[1:]]
                faces.append(idx)
    return Mesh3D(verts, faces, color=color, name=path)


class Scene3D:
    """Escena 3D con cámara, iluminación direccional, niebla y rejilla opcional."""

    def __init__(self, camera=None, bg="#0b1120"):
        self.camera = camera if camera is not None else Camera3D()
        self.meshes = []
        self.bg = bg
        self.light_dir = Vec3(0.45, 0.85, 0.55).normalized()
        self.ambient = 0.24
        self.light_color = Color(255, 252, 245, 255)
        self.fog_color = Color.parse(bg)
        self.fog_start = 10.0
        self.fog_end = 28.0
        self.use_fog = True
        self.show_grid = True
        self.grid_size = 6
        self.grid_color = "rgba(100,116,139,0.28)"

    def add(self, mesh):
        self.meshes.append(mesh)
        return mesh

    def remove(self, mesh):
        self.meshes = [m for m in self.meshes if m is not mesh]

    def clear(self):
        self.meshes.clear()

    def set_light(self, dx, dy, dz, ambient=0.24):
        self.light_dir = Vec3(dx, dy, dz).normalized()
        self.ambient = max(0.0, min(1.0, float(ambient)))
        return self

    def _project(self, p_cam, f, cx, cy):
        z = -p_cam.z
        if z <= self.camera.near:
            return None
        sx = cx + (p_cam.x * f) / z
        sy = cy - (p_cam.y * f) / z
        return (sx, sy, z)

    def render(self, canvas, x=0, y=0, w=None, h=None, mode="shaded", clear_bg=True):
        """Renderiza la escena 3D sobre cualquier Canvas2D."""
        vw = float(w if w is not None else canvas.width)
        vh = float(h if h is not None else canvas.height)
        if clear_bg and self.bg:
            canvas.rect(x, y, vw, vh, fill=self.bg)

        canvas.save()
        canvas.push_clip(x, y, vw, vh)

        cx = x + vw * 0.5
        cy = y + vh * 0.5
        f = (vh * 0.5) / math.tan(math.radians(self.camera.fov_deg) * 0.5)
        view = self.camera.view_matrix()

        # Rejilla de suelo
        if self.show_grid:
            gs = int(self.grid_size)
            for i in range(-gs, gs + 1):
                for a, b in [
                    (Vec3(i, 0, -gs), Vec3(i, 0, gs)),
                    (Vec3(-gs, 0, i), Vec3(gs, 0, i)),
                ]:
                    pa = self._project(view.transform_point(a), f, cx, cy)
                    pb = self._project(view.transform_point(b), f, cx, cy)
                    if pa and pb:
                        col = "rgba(148,163,184,0.45)" if i == 0 else self.grid_color
                        canvas.line(pa[0], pa[1], pb[0], pb[1], color=col, width=1.0)

        draw_list = []
        ldir = self.light_dir.normalized()

        for mesh in self.meshes:
            model = mesh.model_matrix()
            mv = view.mul(model)
            world_verts = [model.transform_point(v) for v in mesh.vertices]
            cam_verts = [mv.transform_point(v) for v in mesh.vertices]
            base_col = Color.parse(mesh.color)

            for face in mesh.faces:
                if len(face) < 3:
                    continue
                cv = [cam_verts[i] for i in face]
                proj = [self._project(v, f, cx, cy) for v in cv]
                if any(p is None for p in proj):
                    continue

                # Normal en espacio mundo
                w0, w1, w2 = world_verts[face[0]], world_verts[face[1]], world_verts[face[2]]
                normal = w1.sub(w0).cross(w2.sub(w0)).normalized()
                # Vector vista
                face_center_w = Vec3(
                    sum(world_verts[i].x for i in face) / len(face),
                    sum(world_verts[i].y for i in face) / len(face),
                    sum(world_verts[i].z for i in face) / len(face),
                )
                view_dir = self.camera.pos.sub(face_center_w).normalized()
                facing = normal.dot(view_dir)
                if not mesh.double_sided and mode != "wireframe" and facing <= 0:
                    continue
                if facing < 0:
                    normal = normal.scale(-1.0)

                depth = sum(p[2] for p in proj) / len(proj)
                pts2d = [[p[0], p[1]] for p in proj]

                if mode == "wireframe":
                    col_fill = None
                    col_stroke = mesh.wire_color or base_col.to_hex()
                else:
                    if mode == "solid":
                        col_fill = base_col
                    else:
                        diff = max(0.0, normal.dot(ldir))
                        # Especular Blinn-Phong simple
                        half_vec = ldir.add(view_dir).normalized()
                        spec = math.pow(max(0.0, normal.dot(half_vec)), mesh.shininess) * mesh.specular
                        intensity = min(1.35, self.ambient + (1.0 - self.ambient) * diff)
                        r = base_col.r * intensity + self.light_color.r * spec
                        g = base_col.g * intensity + self.light_color.g * spec
                        b = base_col.b * intensity + self.light_color.b * spec
                        col_fill = Color(r, g, b, base_col.a)
                    if self.use_fog and self.fog_color is not None:
                        t_fog = max(0.0, min(1.0, (depth - self.fog_start) / max(0.1, self.fog_end - self.fog_start)))
                        col_fill = col_fill.mix(self.fog_color, t_fog)
                    col_stroke = (
                        mesh.wire_color or col_fill.darken(0.28).with_alpha(0.55)
                        if mode == "shaded_wire"
                        else col_fill.with_alpha(1.0)
                    )

                draw_list.append((depth, pts2d, col_fill, col_stroke))

        # Ordenar de atrás hacia adelante (painter's algorithm)
        draw_list.sort(key=lambda item: item[0], reverse=True)
        for _, pts2d, col_fill, col_stroke in draw_list:
            canvas.polygon(pts2d, fill=col_fill, stroke=col_stroke, stroke_width=1.0)

        canvas.pop_clip()
        canvas.restore()


class Gfx3DNamespace:
    Camera3D = Camera3D
    Mesh3D = Mesh3D
    Scene3D = Scene3D

    def scene(self, camera=None, bg="#0b1120"):
        return Scene3D(camera, bg=bg)

    def camera(self, x=0.0, y=2.2, z=6.0, fov_deg=55.0):
        return Camera3D(Vec3(x, y, z), Vec3(0, 0, 0), fov_deg=fov_deg)

    def cube(self, size=1.5, color="#6366f1"):
        return make_cube(size, color)

    def pyramid(self, base=1.5, height=1.8, color="#f59e0b"):
        return make_pyramid(base, height, color)

    def sphere(self, radius=0.9, stacks=12, slices=18, color="#0ea5e9"):
        return make_sphere(radius, stacks, slices, color)

    def cylinder(self, radius=0.7, height=1.8, slices=18, color="#10b981"):
        return make_cylinder(radius, height, slices, color)

    def torus(self, radius=1.0, tube=0.35, seg_u=22, seg_v=14, color="#ec4899"):
        return make_torus(radius, tube, seg_u, seg_v, color)

    def mesh(self, vertices, faces, color="#6366f1", name="mesh"):
        return Mesh3D(vertices, faces, color=color, name=name)

    def load_obj(self, path, color="#94a3b8", scale=1.0):
        return load_obj(path, color=color, scale=scale)
