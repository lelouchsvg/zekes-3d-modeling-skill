"""Automatic silhouette fitting against the sheet orthos. Two tools:

1. descend(): coordinate descent over the character's build parameters (radii, joint positions...). Every step
   rebuilds the model, renders flat registered shots and keeps the change only if the registered IoU rises.
   `valid(P)` is mandatory: an unbounded fitter cheats (it shrinks a part to zero to win pixels).
2. group_fit(): fast, bounded per-part-group scale + shift on the finished mesh. Front-type views fit x-scale
   (symmetric about x = 0), z-scale and z-shift (scored on the back view too); side views fit y-scale and y-shift.
   Group masks are rendered once and moved in 2D, so it is cheap. Results are written to JSON and can be re-applied."""
import json
import numpy as np
from silhouette import iou


# ---------- 1. parameter descent ----------
def descend(P, steps, rebuild, score, valid=lambda P: True, rounds=3, log=print):
    """P: dict of floats. steps: dict key -> step size. rebuild(P) builds the model, score() -> (mean, per-view)."""
    if not valid(P): raise ValueError("Initial parameters fail valid(P)")
    rebuild(P); best, det = score(); log("START %.4f %s" % (best, det)); scale = 1.0
    for r in range(rounds):
        improved = 0
        for k in steps:
            for sg in (1, -1):
                Q = dict(P); Q[k] = P[k] + sg * steps[k] * scale
                if not valid(Q): continue
                rebuild(Q); s, d = score()
                if s > best + 1e-4:
                    P, best, det = Q, s, d; improved += 1; log("  %s -> %.4f  score %.4f %s" % (k, Q[k], s, d)); break
        rebuild(P); log("ROUND %d step x%.2f best %.4f improved %d" % (r, scale, best, improved))
        if improved < max(1, len(steps) // 4): scale *= 0.5
    return P, best, det


# ---------- 2. bounded group fit ----------
def _coords(o):
    a = np.zeros(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", a); return a.reshape(-1, 3)


def _put(o, c): o.data.vertices.foreach_set("co", c.astype(np.float32).ravel()); o.data.update()


def _only(objs, names):
    for n, o in objs.items(): o.hide_render = n not in names


def _moved(m, c, p):
    sx, sy, tx, ty = p; yy, xx = np.mgrid[0:m.shape[0], 0:m.shape[1]]
    x = np.round((xx - tx - c[0]) / sx + c[0]).astype(int); y = np.round((yy - ty - c[1]) / sy + c[1]).astype(int)
    ok = (x >= 0) & (x < m.shape[1]) & (y >= 0) & (y < m.shape[0]); out = np.zeros_like(m); out[ok] = m[y[ok], x[ok]]; return out


def _apply(objs, groups, kind, g, p, centre):
    """kind: 'front' (x/z) or 'side' / 'side_r' (y). p in half-resolution mask pixels; centre in world metres"""
    sx, sy, tx, ty = p; cu, cz = centre; px = _apply.px; sgn = -1.0 if kind == "side_r" else 1.0
    for n in groups[g]:
        if n not in objs: continue
        c = _coords(objs[n])
        if kind == "front": c[:, 0] *= sx; c[:, 2] = (c[:, 2] - cz) * sy + cz - ty * px
        else: c[:, 1] = (c[:, 1] - cu) * sx + cu + sgn * tx * px
        _put(objs[n], c)


def _fit_view(sh, objs, groups, limits, view):
    kind = "front" if sh.cam_type(view) == "front" else sh.cam_type(view)
    vs = [view] + [v for v in sh.views if kind == "front" and sh.cam_type(v) == "back"]
    groups = {g: [n for n in ns if n in objs] for g, ns in groups.items()}
    refs, masks, centre, cur, fixed = {}, {}, {}, {}, {}
    ungrouped = set(objs) - {n for ns in groups.values() for n in ns}
    for v in vs:
        refs[v] = sh.mask(v)[::2, ::2].copy()
        _only(objs, ungrouped)
        fixed[v] = sh.shot(v)[::2, ::2].copy() if ungrouped else np.zeros_like(refs[v])
        for g, ns in groups.items():
            _only(objs, ns); masks[v, g] = sh.shot(v)[::2, ::2].copy()
            ys, xs = np.nonzero(masks[v, g]); centre[v, g] = (xs.mean(), ys.mean()) if len(xs) else (0, 0)
            if kind == "front":
                centre[v, g] = ((sh.views[v]["centre"] - sh.views[v]["box"][0]) * sh.k / 2, centre[v, g][1])
            cur[v, g] = masks[v, g]
    for o in objs.values(): o.hide_render = False
    par = {g: [1.0, 1.0, 0.0, 0.0] for g in groups}; px = 2 * sh.px / sh.k; _apply.px = px
    free = (0, 1, 3) if kind == "front" else (0, 2)
    for ds, dt in ((0.04, 6), (0.02, 3), (0.01, 2), (0.005, 1)):
        for _ in range(3):
            for g in groups:
                ms, mt = limits.get(g, (0.05, 0.02))
                rest = {v: fixed[v].copy() for v in vs}
                for v in vs:
                    for h in groups:
                        if h != g: rest[v] |= cur[v, h]
                best = sum(iou(refs[v], rest[v] | cur[v, g]) for v in vs)
                for i in free:
                    for sg in (1, -1):
                        q = list(par[g]); q[i] += sg * (ds if i < 2 else dt)
                        if (i < 2 and abs(q[i] - 1) > ms) or (i >= 2 and abs(q[i]) * px > mt): continue
                        mm = {v: _moved(masks[v, g], centre[v, g], q) for v in vs}; s = sum(iou(refs[v], rest[v] | mm[v]) for v in vs)
                        if s > best + 1e-5:
                            best, par[g] = s, q
                            for v in vs: cur[v, g] = mm[v]
    c = sh.views[view]; x0, y0 = c["box"][:2]; res = {}; sgn = -1.0 if kind == "side_r" else 1.0
    for g in groups:
        cu = sgn * (x0 + centre[view, g][0] * 2 / sh.k - c["centre"]) * sh.px
        cz = (c["floor"] - (y0 + centre[view, g][1] * 2 / sh.k)) * sh.px
        res[g] = (par[g], [cu, cz]); _apply(objs, groups, kind, g, par[g], (cu, cz))
    print("FIT", view, {g: [round(float(x), 3) for x in p] for g, (p, _) in res.items() if p != [1.0, 1.0, 0.0, 0.0]}, flush=True)
    return kind, res


def group_fit(sh, objs, groups, limits, path):
    """groups: name -> part names (attachments share the group of what they hang on). limits: name -> (max scale
    change, max shift in metres). Front view first (x, z), then side (y only)."""
    out = {}
    from validation import validate_groups
    validate_groups(groups, limits, objs)
    order = [v for v in sh.views if sh.cam_type(v) == "front"] + [v for v in sh.views if sh.cam_type(v) in ("side", "side_r")]
    for v in order:
        kind, res = _fit_view(sh, objs, groups, limits, v); out[v] = {"kind": kind, "groups": res}
    _apply.px = 2 * sh.px / sh.k; out["_px"] = _apply.px
    json.dump(out, open(path, "w"), indent=1); return out


def reapply(objs, groups, path):
    d = json.load(open(path)); _apply.px = d.pop("_px")
    for v, r in d.items():
        for g, (p, c) in r["groups"].items(): _apply(objs, groups, r["kind"], g, p, c)
