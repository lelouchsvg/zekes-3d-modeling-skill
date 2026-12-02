"""Character sheet registration, reference silhouette masks, sheet-registered cameras and review renders.

Axes: the character faces -Y, Z is up, floor at z = 0, +X is image-right in the front view.
Camera types per view:  front (camera at -Y), back (camera at +Y), side (camera at +X, face on the image LEFT),
side_r (camera at -X, face on the image RIGHT). A registered ortho camera makes one mask pixel = px_m / mask_k metres,
so a model rendered flat black lines up pixel-for-pixel with the sheet's own view: IoU needs no fudge alignment."""
import json, math, os
from collections import deque
import numpy as np
import bpy
from mathutils import Vector
from silhouette import align, overlay
from validation import validate_config

BG = (0.93, 0.89, 0.80)


# ---------- image io ----------
def load_image(path):
    """PNG/JPG -> float RGB array, rows top-down, sRGB values 0..1"""
    im = bpy.data.images.load(os.path.abspath(path), check_existing=False); w, h = im.size; c = im.channels
    px = np.empty(w * h * c, np.float32); im.pixels.foreach_get(px); bpy.data.images.remove(im)
    return px.reshape(h, w, c)[::-1, :, :3].copy()


def save(path, a):
    h, w = a.shape[:2]; im = bpy.data.images.new(os.path.basename(path), w, h, alpha=True)
    px = np.ones((h, w, 4), np.float32); px[..., :a.shape[2]] = a[::-1]
    im.pixels.foreach_set(np.clip(px, 0, 1).ravel()); im.filepath_raw = path; im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)


def resize(a, W, H):
    ys = ((np.arange(H) + .5) * a.shape[0] / H).astype(int).clip(0, a.shape[0] - 1); xs = ((np.arange(W) + .5) * a.shape[1] / W).astype(int).clip(0, a.shape[1] - 1)
    return a[ys][:, xs]


def fit_h(a, h): return resize(a, max(1, int(a.shape[1] * h / a.shape[0])), h)


def hstack(tiles, gap=8):
    H = max(t.shape[0] for t in tiles); pad = lambda t: np.concatenate([t, np.ones((H - t.shape[0], t.shape[1], 3), np.float32)], 0)
    return np.concatenate(sum([[pad(t), np.ones((H, gap, 3), np.float32)] for t in tiles], [])[:-1], 1)


def vstack(rows, gap=10):
    W = max(r.shape[1] for r in rows); pad = lambda r: np.concatenate([r, np.ones((r.shape[0], W - r.shape[1], 3), np.float32)], 1)
    return np.concatenate(sum([[pad(r), np.ones((gap, W, 3), np.float32)] for r in rows], [])[:-1], 0)


def upscale(a, k):
    h, w = a.shape[:2]
    y = np.clip((np.arange(h * k) + .5) / k - .5, 0, h - 1); x = np.clip((np.arange(w * k) + .5) / k - .5, 0, w - 1)
    y0 = np.floor(y).astype(int); x0 = np.floor(x).astype(int); y1 = np.minimum(y0 + 1, h - 1); x1 = np.minimum(x0 + 1, w - 1)
    fy = (y - y0)[:, None, None]; fx = (x - x0)[None, :, None]
    return (a[y0][:, x0] * (1 - fx) + a[y0][:, x1] * fx) * (1 - fy) + (a[y1][:, x0] * (1 - fx) + a[y1][:, x1] * fx) * fy


# ---------- masks ----------
def morph(m, n, grow):
    for _ in range(n):
        r = m.copy(); pad = np.pad(m, 1, constant_values=False)
        for shifted in (pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2], pad[1:-1, 2:]):
            r = (r | shifted) if grow else (r & shifted)
        m = r
    return m


def outside(fig):
    """background reachable from the crop border (so pale interiors of the figure still count as solid)"""
    h, w = fig.shape; out = np.zeros((h, w), bool); q = deque()
    for y, x in [(y, x) for y in range(h) for x in (0, w - 1)] + [(y, x) for x in range(w) for y in (0, h - 1)]:
        if not fig[y, x] and not out[y, x]: out[y, x] = True; q.append((y, x))
    while q:
        y, x = q.popleft()
        for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= ny < h and 0 <= nx < w and not fig[ny, nx] and not out[ny, nx]: out[ny, nx] = True; q.append((ny, nx))
    return out


def largest(m, min_px):
    h, w = m.shape; seen = np.zeros_like(m); res = np.zeros_like(m)
    for sy, sx in zip(*np.nonzero(m)):
        if seen[sy, sx]: continue
        comp = [(sy, sx)]; seen[sy, sx] = True; i = 0
        while i < len(comp):
            y, x = comp[i]; i += 1
            for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= ny < h and 0 <= nx < w and m[ny, nx] and not seen[ny, nx]: seen[ny, nx] = True; comp.append((ny, nx))
        if len(comp) >= min_px: res[tuple(np.array(comp).T)] = True
    return res


def background(c, k):
    """smooth panel colour: quadratic fit to the crop's frame, outliers rejected (handles gradients and vignettes)"""
    h, w = c.shape[:2]; yy, xx = np.mgrid[0:h, 0:w]; u = xx / w - .5; v = yy / h - .5
    basis = np.stack([np.ones_like(u), u, v, u * u, v * v, u * v], -1)
    frame = np.zeros((h, w), bool); b = 3 * k; frame[:b] = frame[-b:] = True; frame[:, :b] = frame[:, -b:] = True; keep = frame.copy()
    for _ in range(4):
        coef = np.linalg.lstsq(basis[keep], c[keep], rcond=None)[0]
        err = np.abs(basis @ coef - c).max(2); keep = frame & (err < max(0.02, np.percentile(err[keep], 80)))
    return basis @ coef


# ---------- the sheet ----------
class Sheet:
    def __init__(self, image_path, config_path, out_dir):
        cfg = json.load(open(config_path)); self.cfg = cfg
        self.img = load_image(image_path)
        validate_config(cfg, self.img.shape[:2])
        self.config_dir = os.path.dirname(os.path.abspath(config_path))
        self.px = float(cfg["px_m"]); self.k = int(cfg.get("mask_k", 2)); self.elev = float(cfg.get("elev_deg", 0.0))
        self.thr = float(cfg.get("threshold", 0.06)); self.views = cfg["views"]; self.hero = cfg.get("hero")
        self.out = out_dir; self.study = os.path.join(out_dir, "study"); self.renders = os.path.join(out_dir, "renders")
        os.makedirs(self.study, exist_ok=True); os.makedirs(self.renders, exist_ok=True); self.masks = {}

    def cam_type(self, v): return self.views[v].get("camera", v)

    def crop(self, v):
        x0, y0, x1, y1 = self.views[v]["box"]; return np.clip(self.img[y0:y1, x0:x1], 0, 1)

    def shape(self, v):
        x0, y0, x1, y1 = self.views[v]["box"]; return ((y1 - y0) * self.k, (x1 - x0) * self.k)

    def z_of_row(self, v, r):
        c = self.views[v]; return (c["floor"] - (c["box"][1] + np.asarray(r) / self.k)) * self.px

    def h_of_col(self, v, col):
        c = self.views[v]; return (c["box"][0] + np.asarray(col) / self.k - c["centre"]) * self.px

    def cut(self, v, thr):
        c = upscale(self.crop(v), self.k)
        fig = np.abs(c - background(c, self.k)).max(2) > thr
        fig = morph(morph(fig, 2, True), 2, False)                       # close highlight pinholes
        vert = fig.copy()                                                # vertical opening drops a thin ground line, feet stay
        for _ in range(2 * self.k): vert = vert & np.pad(vert, ((1,0),(0,0)))[:-1] & np.pad(vert, ((0,1),(0,0)))[1:]
        for _ in range(2 * self.k): vert = vert | np.pad(vert, ((1,0),(0,0)))[:-1] | np.pad(vert, ((0,1),(0,0)))[1:]
        fig &= vert; fig[-self.k:] = False
        return c, morph(morph(~outside(fig), 2, False), 2, True)

    def prep(self):
        """masks for every view (strict edge threshold, loose eroded interior), check image, grid overlays, consistency cap"""
        shown = []; k = self.k
        for v in self.views:
            if self.views[v].get("mask"):
                c = upscale(self.crop(v), k)
                m = load_image(os.path.join(self.config_dir, self.views[v]["mask"]))[..., :3].mean(2) > 0.5
                if m.shape == self.crop(v).shape[:2]: m = resize(m, c.shape[1], c.shape[0])
                if m.shape != c.shape[:2]: raise ValueError(f"Mask {v} must match crop or registered resolution")
            else:
                c, strict = self.cut(v, self.thr * 1.6); _, loose = self.cut(v, self.thr)
                m = strict | morph(loose, max(1, round(1.5 * k)), False)
                minpx = self.cfg.get("min_component_px", 0) * k * k
                if minpx: m = largest(m, minpx)
            if not m.any() or m.all(): raise ValueError("Invalid empty or full mask for view %s: check crop, threshold or manual mask" % v)
            self.masks[v] = m; np.save(os.path.join(self.study, "mask_%s.npy" % v), m)
            edge = m & ~morph(m, 1, False); o = np.clip(c, 0, 1) ** 0.6; o[~m] *= 0.35; o[edge] = (0.1, 1.0, 1.0); shown.append(o)
            save(os.path.join(self.study, "grid_%s.png" % v), self.grid(v, c, m))
            ys, xs = np.nonzero(m)
            print("MASK %s height %.3f m  width %.3f m" % (v, self.z_of_row(v, ys.min()) - self.z_of_row(v, ys.max() + 1),
                                                         self.h_of_col(v, xs.max() + 1) - self.h_of_col(v, xs.min())), flush=True)
        save(os.path.join(self.study, "mask_check.png"), hstack(shown))
        return self.consistency()

    def grid(self, v, c, m, step=0.1):
        """measuring overlay: lines every `step` m registered to the floor and the body axis (red = floor / axis)"""
        o = np.clip(c, 0, 1).copy(); o[~m] = o[~m] * 0.5 + 0.5
        z = self.z_of_row(v, np.arange(o.shape[0])); h = self.h_of_col(v, np.arange(o.shape[1]))
        rz = np.abs(z / step - np.round(z / step)) * step < self.px / self.k * 0.6
        rh = np.abs(h / step - np.round(h / step)) * step < self.px / self.k * 0.6
        o[rz] = o[rz] * 0.4 + np.array((0.1, 0.4, 0.9)) * 0.6; o[:, rh] = o[:, rh] * 0.4 + np.array((0.1, 0.4, 0.9)) * 0.6
        o[np.abs(z) < self.px / self.k * 0.6] = (0.9, 0.1, 0.1); o[:, np.abs(h) < self.px / self.k * 0.6] = (0.9, 0.1, 0.1)
        return o

    def consistency(self):
        """how well the sheet agrees with itself. A symmetric model cannot beat these numbers: report them as the cap"""
        out = {}; types = {self.cam_type(v): v for v in self.views}
        if "front" in types:
            f = self.masks[types["front"]]; out["front_vs_own_mirror"] = round(align(f, f[:, ::-1])[0], 3)
            if "back" in types: out["front_vs_mirrored_back"] = round(align(f, self.masks[types["back"]][:, ::-1])[0], 3)
        print("CONSISTENCY", out, flush=True); return out

    def mask(self, v):
        if v not in self.masks: self.masks[v] = np.load(os.path.join(self.study, "mask_%s.npy" % v))
        return self.masks[v]

    def view_cam(self, v, elev=None):
        c = self.views[v]; x0, y0, x1, y1 = c["box"]; e = math.radians(self.elev if elev is None else elev)
        hc = ((x0 + x1) / 2 - c["centre"]) * self.px; zc = (c["floor"] - (y0 + y1) / 2) * self.px; t = self.cam_type(v)
        tgt, d = {"front": ((hc, 0, zc), (0, -1)), "back": ((-hc, 0, zc), (0, 1)), "side": ((0, hc, zc), (1, 0)), "side_r": ((0, -hc, zc), (-1, 0))}[t]
        return (tgt[0] + 8 * d[0] * math.cos(e), tgt[1] + 8 * d[1] * math.cos(e), tgt[2] + 8 * math.sin(e)), tgt

    def shot(self, v, flat=True, scale=1.0):
        """registered render of view v: bool mask (flat) or RGB over the paper colour"""
        H, W = self.shape(v); loc, tgt = self.view_cam(v)
        a = render(self.renders, loc, tgt, (int(W * scale), int(H * scale)), ortho=max(W, H) * self.px / self.k, flat=flat)
        return a[..., 3] > 0.5 if flat else over(a)


# ---------- rendering ----------
def setup_scene():
    sc = bpy.context.scene
    if sc.camera is None:
        cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam); sc.camera = cam
    for n, loc, e, col in (("Key", (2.0, -3.0, 3.5), 3.4, (1, .95, .85)), ("Fill", (-3.5, -1.5, 1.2), 1.3, (1, .95, .88)),
                           ("Rim", (-1.0, 3.0, 2.2), 2.0, (1, .92, .80))):
        o = bpy.data.objects.new(n, bpy.data.lights.new(n, "SUN")); sc.collection.objects.link(o); o.data.energy = e; o.data.color = col; o.data.angle = 0.25
        o.rotation_mode = "QUATERNION"; o.rotation_quaternion = (-Vector(loc)).to_track_quat("-Z", "Y")
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.85, 0.80, 0.70, 1); bg.inputs[1].default_value = 0.9
    sc.view_settings.view_transform = "Standard"; sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"


ENGINE = "eevee"


def _shaded_engine():
    items = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys()
    if ENGINE == "workbench": return "BLENDER_WORKBENCH"
    return "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in items else "BLENDER_EEVEE"      # 4.2-4.x vs 5.x name


def render(folder, loc, tgt, res, ortho=None, lens=70, flat=False):
    sc = bpy.context.scene; cam = sc.camera
    cam.location = loc; cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y")
    if ortho: cam.data.type = "ORTHO"; cam.data.ortho_scale = ortho
    else: cam.data.type = "PERSP"; cam.data.lens = lens
    cam.data.clip_start = 0.001; cam.data.clip_end = max(100.0, (Vector(loc)-Vector(tgt)).length * 10); sc.render.pixel_aspect_x = sc.render.pixel_aspect_y = 1; sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    if flat:
        sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading; sh.light = "FLAT"; sh.color_type = "SINGLE"; sh.single_color = (0, 0, 0); sh.show_shadows = False; sh.show_cavity = False; sh.show_object_outline = False
    else:
        sc.render.engine = _shaded_engine()
        if sc.render.engine == "BLENDER_WORKBENCH": sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "MATERIAL"
    p = os.path.join(folder, "_tmp_%d.png" % os.getpid()); sc.render.filepath = p      # per-process temp: parallel runs never share frames
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(p, check_existing=False); a = np.empty(res[0] * res[1] * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
    os.remove(p); return a.reshape(res[1], res[0], 4)[::-1].copy()


def over(a, bg=BG): return a[..., :3] * a[..., 3:] + np.array(bg, np.float32) * (1 - a[..., 3:])


def bounds(objs):
    pts = np.concatenate([np.array([o.matrix_world @ Vector(c) for c in o.bound_box]) for o in objs])
    return pts.min(0), pts.max(0)


def orbit(folder, objs, az, el, res, lens=55, pad=1.25):
    """perspective view around the model's bounding box, az/el in degrees, 0 = front"""
    lo, hi = bounds(objs); c = (lo + hi) / 2; size = float(max(hi - lo)) * pad
    d = size * lens / 36.0 * 1.0; a = math.radians(az); e = math.radians(el)
    loc = (c[0] + d * math.sin(a) * math.cos(e), c[1] - d * math.cos(a) * math.cos(e), c[2] + d * math.sin(e))
    return over(render(folder, loc, tuple(c), res, lens=lens))


def board(sh, objs, path, H=480):
    """sheet views on top, registered shaded renders of the model below (same framing), plus hero crop vs hero render"""
    top = [fit_h(sh.crop(v), H) for v in sh.views]; bot = [fit_h(sh.shot(v, flat=False), H) for v in sh.views]
    if sh.hero:
        x0, y0, x1, y1 = sh.hero; top.append(fit_h(np.clip(sh.img[y0:y1, x0:x1], 0, 1), H))
    bot.append(fit_h(orbit(sh.renders, objs, 30, 12, (480, 560)), H))
    save(path, vstack([hstack(top), hstack(bot)]))


def turn(sh, objs, path, H=640):
    """presentation strip: 3/4 front, side, 3/4 back, low hero"""
    save(path, hstack([orbit(sh.renders, objs, az, el, (int(H * 0.8), H)) for az, el in ((30, 12), (90, 5), (150, 15), (-25, -4))]))


def silhouettes(sh, objs, tag):
    """registered IoU per view (the score), aligned IoU (diagnostic), overlay image and per-band text"""
    hidden = []
    for o in objs:                                     # score geometry, not the outline shell
        for md in o.modifiers:
            if md.show_render: md.show_render = False; hidden.append(md)
    out = {}; rows = []; lines = []
    for v in sh.views:
        ref = sh.mask(v); m = sh.shot(v)
        from silhouette import iou, bands
        out[v] = round(iou(ref, m), 6); out[v + "_aligned"] = round(align(ref, m)[0], 3)
        rows.append(hstack([resize(sh.crop(v), ref.shape[1], ref.shape[0]), overlay(ref, m)]))
        lines += ["[%s] IoU %.3f" % (v, out[v])] + bands(ref, m, lambda r, v=v: sh.z_of_row(v, r), lambda c, v=v: sh.h_of_col(v, c))
    for md in hidden: md.show_render = True
    save(os.path.join(sh.renders, "sil_%s.png" % tag), hstack(rows))
    open(os.path.join(sh.study, "bands_%s.txt" % tag), "w").write("\n".join(lines) + "\n")
    return out
