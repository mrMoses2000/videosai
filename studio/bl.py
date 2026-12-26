"""Набор для сцен в Blender: материалы, профиль, стекло, свет, съёмка кадров по времени. Запуск: studio/blender.sh <сцена.py> --t 1,2.5 | --all [--w 1080] [--spp 48] [--tiles 4] [--again]

Сцена строит предметы один раз и даёт move(t): расставить всё на секунду t. Зерно случайности постоянное, поэтому повторная съёмка даёт тот же кадр.
"""
import bpy, numpy as np, math, os, sys, time
from pathlib import Path
from mathutils import Vector

ARG = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FPS = 30


def arg(k, d=None):
    return (ARG[ARG.index(k) + 1] if ARG.index(k) + 1 < len(ARG) and not ARG[ARG.index(k) + 1].startswith("--") else True) if k in ARG else d


clamp = lambda x, a=0.0, b=1.0: max(a, min(b, x))
mix = lambda a, b, p: a + (b - a) * p


def ease(t, a, b):
    """Мягкий разгон и торможение."""
    x = clamp((t - a) / (b - a)); return x * x * x * (x * (6 * x - 15) + 10)


def land(t, a, b):
    """Быстро подошло и мягко село."""
    x = clamp((t - a) / (b - a)); return 1 - (1 - x) ** 4


def start(spp=48, w=1080, h=1920, view="Standard", look="None", exposure=0.0, bounces=10):
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; r = s.render; r.engine = "CYCLES"
    p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = "METAL"; p.get_devices()
    for d in p.devices: d.use = d.type == "METAL"
    c = s.cycles; c.device = "GPU"; c.samples = int(arg("--spp", spp)); c.seed = 7; c.use_adaptive_sampling, c.adaptive_threshold = True, .02
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"; c.max_bounces = c.transmission_bounces = bounces; c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces = 3, 5, 12
    c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 6
    try: c.denoising_use_gpu = not arg("--cpu-denoise")
    except Exception: pass
    k = int(arg("--w", w)) / w; r.resolution_x, r.resolution_y, r.resolution_percentage = round(w * k), round(h * k), 100
    r.use_persistent_data = True; r.image_settings.file_format = "JPEG"; r.image_settings.quality = 96; r.film_transparent = False
    s.view_settings.view_transform = view
    try: s.view_settings.look = look
    except TypeError as e: print(e)
    s.view_settings.exposure = exposure; s.world = bpy.data.worlds.new("w"); s.world.use_nodes = True
    return s


def world(color, power):
    n = next(x for x in bpy.context.scene.world.node_tree.nodes if x.type == "BACKGROUND"); n.inputs[0].default_value, n.inputs[1].default_value = (*color, 1), power


def mat(name, color, rough=.5, metal=0.0, **kw):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value, p.inputs["Roughness"].default_value, p.inputs["Metallic"].default_value = (*color, 1), rough, metal
    for k, v in kw.items(): p.inputs[k.replace("_", " ")].default_value = v
    return m


def glass(name="glass", tint=(1, 1, 1), rough=0.0, edge=(.55, .86, .74), depth=1.2, ior=1.5):
    """Стекло с настоящим цветом в толще: торец сам становится зеленоватым."""
    m = mat(name, tint, rough, 0, Transmission_Weight=1.0, IOR=ior); t = m.node_tree; o = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    if edge:
        v = t.nodes.new("ShaderNodeVolumeAbsorption"); v.inputs["Color"].default_value = (*edge, 1); v.inputs["Density"].default_value = depth; t.links.new(v.outputs[0], o.inputs["Volume"])
    return clear_shadow(m, tint)


def clear_shadow(m, tint=(1, 1, 1)):
    """Тень от стекла прозрачная, иначе за ним темно и много шума."""
    t = m.node_tree; o = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL"); src = o.inputs["Surface"].links[0].from_socket
    lp, tr, mx = (t.nodes.new(x) for x in ("ShaderNodeLightPath", "ShaderNodeBsdfTransparent", "ShaderNodeMixShader")); tr.inputs[0].default_value = (*[.93 * c for c in tint], 1)
    t.links.new(lp.outputs["Is Shadow Ray"], mx.inputs[0]); t.links.new(src, mx.inputs[1]); t.links.new(tr.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], o.inputs["Surface"]); return m


def glow(name, color=(1, 1, 1), power=1.0, image=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; o = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL"); e = t.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value, e.inputs[1].default_value = (*color, 1), power
    if image:
        i = t.nodes.new("ShaderNodeTexImage"); i.image = bpy.data.images.load(str(image)); i.interpolation = "Cubic"; i.extension = "EXTEND"; t.links.new(i.outputs[0], e.inputs[0])
    t.links.new(e.outputs[0], o.inputs["Surface"]); return m


def put(o, m=None, parent=None):
    bpy.context.scene.collection.objects.link(o)
    if m: o.data.materials.append(m)
    if parent: o.parent = parent
    return o


def empty(name="e", at=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None); o.location = at; return put(o, None, parent)


def mesh(name, v, f, m, parent=None, smooth=False, bevel=0.0, seg=3):
    d = bpy.data.meshes.new(name); d.from_pydata(v, [], f); d.validate(); o = put(bpy.data.objects.new(name, d), m, parent)
    if bevel:
        b = o.modifiers.new("b", "BEVEL"); b.width, b.segments, b.limit_method = bevel, seg, "ANGLE"; b.harden_normals = True; d.shade_smooth()
    elif smooth: d.shade_smooth()
    return o


def box(size, at, m, parent=None, bevel=0.0, name="box"):
    x, y, z = (s / 2 for s in size); o = mesh(name, [(a * x, b * y, c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m, parent, bevel=bevel); o.location = at; return o


def extrude(outline, length, m, axis="z", at=(0, 0, 0), parent=None, bevel=.0006, name="profile"):
    """Профиль: сечение outline в двух других осях, вытянутое вдоль axis на length (от середины)."""
    n, h = len(outline), length / 2; put3 = {"z": lambda a, b, c: (a, b, c), "x": lambda a, b, c: (c, b, a), "y": lambda a, b, c: (a, c, b)}[axis]
    v = [put3(a, b, c) for c in (-h, h) for a, b in outline]; f = [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)] + [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    o = mesh(name, v, f, m, parent, bevel=bevel); o.location = at
    import bmesh; b = bmesh.new(); b.from_mesh(o.data); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(o.data); b.free(); return o


def ribs(w, h, thick, rib, depth, m, parent=None, at=(0, 0, 0), seg=14):
    """Рифлёное стекло: спереди выпуклые вертикальные рёбра, сзади ровная плоскость."""
    n = round(w / rib); rib = w / n; xs, ys = [], []
    for k in range(n):
        for i in range(seg): u = i / seg; xs.append(-w / 2 + (k + u) * rib); ys.append(-thick / 2 - depth * math.sqrt(max(0, 1 - (2 * u - 1) ** 2)) ** 1.0)
    xs.append(w / 2); ys.append(-thick / 2); c = len(xs); v = [(x, y, z) for z in (-h / 2, h / 2) for x, y in zip(xs, ys)] + [(x, thick / 2, z) for z in (-h / 2, h / 2) for x in (-w / 2, w / 2)]
    f = [(i, i + 1, c + i + 1, c + i) for i in range(c - 1)]; a, b, d, e = 2 * c, 2 * c + 1, 2 * c + 2, 2 * c + 3
    f += [(b, a, d, e), (a, 0, c, d), (c - 1, b, e, 2 * c - 1), tuple([a, b] + list(range(c - 1, -1, -1))), tuple([e, d] + list(range(c, 2 * c)))]
    o = mesh("ribs", v, f, m, parent); o.location = at; import bmesh; q = bmesh.new(); q.from_mesh(o.data); bmesh.ops.recalc_face_normals(q, faces=q.faces); q.to_mesh(o.data); q.free()
    for k, p in enumerate(o.data.polygons): p.use_smooth = k < c - 1
    s = o.modifiers.new("s", "EDGE_SPLIT"); s.split_angle = math.radians(40); return o


def panel(size, at, aim, power, color=(1, 1, 1), parent=None, camera=False):
    """Светящийся щит: виден в отражениях, но не в самом кадре."""
    o = mesh("light", [(-size[0] / 2, -size[1] / 2, 0), (size[0] / 2, -size[1] / 2, 0), (size[0] / 2, size[1] / 2, 0), (-size[0] / 2, size[1] / 2, 0)], [(0, 1, 2, 3)], glow("light", color, power), parent)
    o.location = at; o.rotation_euler = (Vector(aim) - Vector(at)).to_track_quat("Z", "Y").to_euler(); o.visible_camera = o.visible_transmission = camera; return o


def camera(at, aim, lens=50, fstop=None, focus=None, parent=None):
    d = bpy.data.cameras.new("cam"); o = put(bpy.data.objects.new("cam", d), None, parent); d.sensor_fit, d.sensor_height, d.lens, d.clip_start = "VERTICAL", 36, lens, .01; bpy.context.scene.camera = o; look(o, at, aim)
    if fstop: d.dof.use_dof, d.dof.aperture_fstop = True, fstop; d.dof.focus_distance = focus or (Vector(at) - Vector(aim)).length
    return o


def look(o, at, aim):
    o.location = at; o.rotation_euler = (Vector(aim) - Vector(at)).to_track_quat("-Z", "Y").to_euler()


def tiles(r, f, n, over=.012):
    """Кадр по частям, сверху вниз с нахлёстом: на 8 ГБ памяти крупный кадр целиком считается в 10 раз дольше. Швы убирает плавный переход."""
    W, H = r.resolution_x, r.resolution_y; out, w = np.zeros((H, W, 3), np.float32), np.zeros((H, 1, 1), np.float32); r.use_border = r.use_crop_to_border = True; r.image_settings.file_format = "PNG"; tmp = f.with_suffix(".part.png")
    for i in range(n):
        a, b = max(0, round((i / n - over) * H)), min(H, round(((i + 1) / n + over) * H)); r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = 0, 1, a / H, b / H; r.filepath = str(tmp); bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(str(tmp)); im.colorspace_settings.name = "Non-Color"; q = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(q); q = q.reshape(im.size[1], im.size[0], 4)[:, :, :3]; bpy.data.images.remove(im); h = min(len(q), H - a)
        y = (np.arange(h) + .5)[:, None, None]; g = np.ones_like(y) if n == 1 else np.minimum(1 if i == 0 else y / (2 * over * H), 1 if i == n - 1 else (h - y) / (2 * over * H)).clip(1e-3, 1); out[a:a + h] += q[:h] * g; w[a:a + h] += g
    im = bpy.data.images.new("whole", W, H); im.colorspace_settings.name = "Non-Color"; im.pixels.foreach_set(np.dstack([out / w, np.ones((H, W, 1), np.float32)]).astype(np.float32).ravel()); im.file_format = "JPEG"; im.filepath_raw = str(f.with_suffix(".tmp.jpg")); im.save(quality=96); bpy.data.images.remove(im); tmp.unlink(); os.replace(f.with_suffix(".tmp.jpg"), f)


def shoot(out, move, ranges):
    """ranges: [(с, по)] в секундах, концы включены. Имя файла это номер кадра. Готовое не переснимается."""
    out = Path(out); out.mkdir(parents=True, exist_ok=True); s = bpy.context.scene
    if arg("--t"): (out / "proba").mkdir(exist_ok=True); todo = [(float(x), out / f"proba/{x}.jpg", True) for x in str(arg("--t")).split(",")]
    else:
        ns = sorted({n for a, b in ranges for n in range(round(a * FPS), round(b * FPS) + 1)}); todo = [(n / FPS, out / f"{n:05d}.jpg", bool(arg("--again"))) for n in ns]
        if arg("--part"): i, m = map(int, str(arg("--part")).split("/")); todo = todo[i::m]
    todo = [x for x in todo if x[2] or not x[1].exists()]; print(f"кадров {len(todo)}", flush=True); t0 = time.time()
    for k, (t, f, _) in enumerate(todo, 1):
        move(t)
        if arg("--tiles"): tiles(s.render, f, int(arg("--tiles")))
        else: s.render.filepath = str(f.with_suffix(".tmp.jpg")); bpy.ops.render.render(write_still=True); os.replace(f.with_suffix(".tmp.jpg"), f)
        if k % 10 == 0 or k in (1, len(todo)): print(f"СНЯТО {k}/{len(todo)} {(time.time() - t0) / k:.1f} с на кадр", flush=True)
