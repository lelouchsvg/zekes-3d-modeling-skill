"""Sculpting with signed distance fields: smooth-blended anatomy volumes -> surface-nets mesh. numpy only."""
import numpy as np

V = lambda *a: np.array(a, np.float32)
def unit(v):
    v = np.asarray(v, dtype=np.float32)
    n = float(np.linalg.norm(v))
    if not np.isfinite(n) or n <= 1e-12: raise ValueError("Direction must be finite and nonzero")
    return v / n


def frame(forward, up=(0, 0, 1)):
    """3x3 whose COLUMNS are local x, y, z axes; z along `forward`"""
    z = unit(np.array(forward, np.float32)); u = np.array(up, np.float32)
    if abs(float(z @ unit(u))) > 0.98: u = V(0, 1, 0)
    x = unit(np.cross(u, z)); return np.stack([x, np.cross(z, x), z], 1).astype(np.float32)


class Prim:
    def __init__(self, fn, lo, hi): self.fn, self.lo, self.hi = fn, np.array(lo, np.float32), np.array(hi, np.float32)


def ell(c, r, rot=None):
    c, r = V(*c), V(*r)
    if not np.isfinite(r).all() or (r <= 0).any(): raise ValueError("Ellipsoid radii must be positive and finite")
    def fn(P):
        q = P - c
        if rot is not None: q = q @ rot
        k0 = np.linalg.norm(q / r, axis=-1); k1 = np.linalg.norm(q / (r * r), axis=-1)
        return np.where(k1 > 1e-9, k0 * (k0 - 1.0) / np.maximum(k1, 1e-9), -float(r.min()))
    m = float(r.max()); return Prim(fn, c - m, c + m)


def cone(a, b, ra, rb):
    """round cone: capsule with different radii at the ends"""
    a, b = V(*a), V(*b); ba = b - a; l2 = float(ba @ ba); rr = ra - rb; a2 = l2 - rr * rr
    if min(ra, rb) <= 0 or a2 <= 0: raise ValueError("Cone requires positive radii and length greater than their difference")
    il2 = 1.0 / l2
    def fn(P):
        pa = P - a; y = pa @ ba; z = y - l2
        q = pa * l2 - ba * y[..., None]; x2 = np.sum(q * q, -1); y2 = y * y * l2; z2 = z * z * l2
        k = np.sign(rr) * rr * rr * x2
        mid = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + y * rr) * il2 - ra
        return np.where(np.sign(z) * a2 * z2 > k, np.sqrt(x2 + z2) * il2 - rb, np.where(np.sign(y) * a2 * y2 < k, np.sqrt(x2 + y2) * il2 - ra, mid))
    m = max(ra, rb); return Prim(fn, np.minimum(a, b) - m, np.maximum(a, b) + m)


def torus(c, axis, R, r):
    c = V(*c); n = unit(V(*axis))
    def fn(P):
        q = P - c; h = q @ n; radial = np.linalg.norm(q - n * h[..., None], axis=-1)
        return np.hypot(radial - R, h) - r
    return Prim(fn, c - (R + r), c + (R + r))


def cyl(c, axis, R, half, round_=0.0):
    c = V(*c); n = unit(V(*axis))
    def fn(P):
        q = P - c; h = q @ n; radial = np.linalg.norm(q - n * h[..., None], axis=-1)
        dx = radial - R + round_; dy = np.abs(h) - half + round_
        return np.minimum(np.maximum(dx, dy), 0) + np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) - round_
    m = float(np.hypot(R, half)); return Prim(fn, c - m, c + m)


def custom(fn, lo, hi): return Prim(fn, lo, hi)


def smin(a, b, k):
    if k <= 0: return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


class Field:
    def __init__(self): self.ops = []
    def add(self, prim, k=0.03): self.ops.append(("add", prim, k)); return self
    def sub(self, prim, k=0.01): self.ops.append(("sub", prim, k)); return self
    def cut_below(self, z): self.ops.append(("floor", z, 0)); return self
    def merge(self, other, k):
        """smooth-union a whole other field"""
        self.ops.append(("field", other, k)); return self

    def __call__(self, P):
        F = np.full(P.shape[:-1], 1.0, np.float32)
        for op, prim, k in self.ops:
            if op == "add": F = smin(F, prim.fn(P), k)
            elif op == "sub": F = -smin(-F, prim.fn(P), k)
            elif op == "field": F = smin(F, prim(P), k)
            else: F = np.maximum(F, prim - P[..., 2])
        return F.astype(np.float32)

    def bounds(self):
        lo = np.full(3, 1e9); hi = np.full(3, -1e9)
        for op, prim, _ in self.ops:
            if op == "add": lo = np.minimum(lo, prim.lo); hi = np.maximum(hi, prim.hi)
            elif op == "field": l, h = prim.bounds(); lo = np.minimum(lo, l); hi = np.maximum(hi, h)
        return lo, hi

    def _apply(self, F, axes, voxel):
        def box(prim, k):
            pad = k + 4 * voxel; s = []
            for d in range(3):
                i0 = int(np.searchsorted(axes[d], prim.lo[d] - pad)); i1 = int(np.searchsorted(axes[d], prim.hi[d] + pad))
                if i1 <= i0: return None
                s.append(slice(i0, i1))
            return tuple(s)
        for op, prim, k in self.ops:
            if op == "floor":
                F[:] = np.maximum(F, (prim - axes[2]).astype(np.float32)[None, None, :]); continue
            if op == "field":
                G = np.full(F.shape, 1.0, np.float32); prim._apply(G, axes, voxel)
                F[:] = smin(F, G, k); continue
            s = box(prim, k)
            if s is None: continue
            for i0 in range(s[0].start, s[0].stop, 32):        # slab by slab keeps memory low
                sx = slice(i0, min(i0 + 32, s[0].stop))
                P = np.stack(np.meshgrid(axes[0][sx], axes[1][s[1]], axes[2][s[2]], indexing="ij"), -1)
                d = prim.fn(P).astype(np.float32); t = F[(sx, s[1], s[2])]
                F[(sx, s[1], s[2])] = smin(t, d, k) if op == "add" else -smin(-t, d, k)

    def mesh(self, voxel, pad=0.04):
        lo, hi = self.bounds()
        if not np.isfinite(voxel) or voxel <= 0: raise ValueError("voxel must be positive and finite")
        if not np.isfinite(lo).all() or not np.isfinite(hi).all() or (hi <= lo).any(): raise ValueError("Field has no valid additive bounds")
        pad = max(pad, 4 * voxel + sum(max(0, k) for op, _, k in self.ops if op in ("add", "field")))
        lo = lo - pad; hi = hi + pad
        counts = np.ceil((hi.astype(float) - lo) / voxel) + 2
        if np.prod(counts) > 20_000_000: raise ValueError("SDF grid exceeds 20 million samples; increase voxel size or split the part")
        axes = [np.arange(lo[d], hi[d] + voxel, voxel, dtype=np.float32) for d in range(3)]
        F = np.full([len(a) for a in axes], 1.0, np.float32)
        self._apply(F, axes, voxel)
        if not np.isfinite(F).all(): raise ValueError("Non-finite SDF values")
        if any((np.take(F, i, axis=d) < 0).any() for d in range(3) for i in (0, -1)): raise ValueError("SDF touches grid boundary; increase padding")
        return surface_nets(F, np.array([a[0] for a in axes], np.float32), voxel)


def surface_nets(F, origin, voxel):
    inside = F < 0
    count = np.zeros(tuple(n - 1 for n in F.shape), np.uint8)
    offs = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    for i, j, k in offs:
        count += inside[i:F.shape[0] - 1 + i, j:F.shape[1] - 1 + j, k:F.shape[2] - 1 + k]
    active = (count > 0) & (count < 8)
    idx = np.argwhere(active)
    vals = np.stack([F[idx[:, 0] + i, idx[:, 1] + j, idx[:, 2] + k] for i, j, k in offs], 1)
    acc = np.zeros((len(idx), 3), np.float32); n = np.zeros(len(idx), np.float32)
    for a in range(8):
        for b in range(a + 1, 8):
            if sum(x != y for x, y in zip(offs[a], offs[b])) != 1: continue
            fa, fb = vals[:, a], vals[:, b]; m = (fa < 0) != (fb < 0)
            t = np.where(m, fa / np.where(m, fa - fb, 1), 0)
            p = np.array(offs[a], np.float32) + t[:, None] * (np.array(offs[b], np.float32) - np.array(offs[a], np.float32))
            acc += p * m[:, None]; n += m
    verts = origin + (idx + acc / n[:, None]) * voxel
    vid = np.full(active.shape, -1, np.int32); vid[tuple(idx.T)] = np.arange(len(idx))
    faces = []
    for d in range(3):
        u, v = (d + 1) % 3, (d + 2) % 3
        s0 = [slice(None)] * 3; s1 = [slice(None)] * 3; s0[d] = slice(0, -1); s1[d] = slice(1, None)
        a = inside[tuple(s0)]; change = a != inside[tuple(s1)]
        p = np.argwhere(change)
        keep = (p[:, u] >= 1) & (p[:, v] >= 1) & (p[:, u] <= F.shape[u] - 2) & (p[:, v] <= F.shape[v] - 2)
        p = p[keep]
        eu = np.eye(3, dtype=np.int64)[u]; ev = np.eye(3, dtype=np.int64)[v]
        quad = np.stack([vid[tuple((p - eu - ev).T)], vid[tuple((p - ev).T)], vid[tuple(p.T)], vid[tuple((p - eu).T)]], 1)
        flip = ~a[tuple(p.T)]
        quad[flip] = quad[flip][:, ::-1]
        faces.append(quad)
    faces = np.concatenate(faces)
    assert (faces >= 0).all(), "open surface: the field touches the grid border"
    return verts.astype(np.float32), faces


def project(field, centres, dirs, rmax, offset=0.0, samples=90):
    """for each centre+direction find the outermost point where field == offset (ray marched from rmax inward)"""
    t = np.linspace(rmax, 0.0, samples, dtype=np.float32)
    P = centres[:, None, :] + dirs[:, None, :] * t[None, :, None]
    d = field(P.astype(np.float32)) - offset
    first = np.argmax(d < 0, axis=1); hit = (d < 0).any(1)
    lo = np.where(hit, t[np.maximum(first, 0)], 0.0); hi = np.where(hit, t[np.maximum(first - 1, 0)], rmax * 0.35)
    for _ in range(12):
        mid = (lo + hi) / 2
        inside = field((centres + dirs * mid[:, None]).astype(np.float32)) - offset < 0
        lo = np.where(inside & hit, mid, lo); hi = np.where(~inside & hit, mid, hi)
    r = np.where(hit, (lo + hi) / 2, rmax * 0.5)
    return centres + dirs * r[:, None], hit


def normal(field, P, e=0.003):
    g = np.stack([field((P + V(*(e if i == a else 0 for i in range(3)))).astype(np.float32)) - field((P - V(*(e if i == a else 0 for i in range(3)))).astype(np.float32)) for a in range(3)], -1)
    return g / np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-9)
