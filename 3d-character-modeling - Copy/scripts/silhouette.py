"""Silhouette metrics: IoU, best similarity alignment, red/blue overlays and per-height-band diagnostics. numpy only."""
import numpy as np


def iou(a, b): return float((a & b).sum() / max(1, (a | b).sum()))


def warp(m, s, tx, ty, shape):
    """sample mask m at ((x - tx) / s, (y - ty) / s)"""
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]]
    x = np.round((xx - tx) / s).astype(int); y = np.round((yy - ty) / s).astype(int)
    ok = (x >= 0) & (x < m.shape[1]) & (y >= 0) & (y < m.shape[0])
    out = np.zeros(shape, bool); out[ok] = m[y[ok], x[ok]]; return out


def box(m):
    ys, xs = np.nonzero(m); return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def align(ref, m, step=2):
    """best uniform scale + shift of m onto ref -> (iou, s, tx, ty).
    Diagnostic only: it hides absolute size errors. Report the registered (raw) IoU as the score."""
    if not m.any() or not ref.any(): return 0.0, 1.0, 0.0, 0.0
    r = ref[::step, ::step]; bx = box(ref); bm = box(m)
    s = (bx[3] - bx[1]) / (bm[3] - bm[1]); tx = (bx[0] + bx[2]) / 2 - s * (bm[0] + bm[2]) / 2; ty = bx[3] - s * bm[3]
    score = lambda p: _score(r, m, p, step)
    p = [s, tx, ty]; best = score(p); d = [s * 0.03, 12.0, 12.0]
    while d[1] > 0.7:
        moved = False
        for i in range(3):
            for sg in (1, -1):
                q = list(p); q[i] += sg * d[i]
                if i == 0:                                   # scale about the figure centre
                    cx, cy = (bm[0] + bm[2]) / 2, (bm[1] + bm[3]) / 2; q[1] -= sg * d[0] * cx; q[2] -= sg * d[0] * cy
                v = score(q)
                if v > best: p, best, moved = q, v, True; break
        if not moved: d = [x / 2 for x in d]
    return iou(ref, warp(m, p[0], p[1], p[2], ref.shape)), p[0], p[1], p[2]


def _score(r, m, p, step):
    """IoU at the coarse grid: model mask warped straight onto the subsampled reference"""
    yy, xx = np.mgrid[0:r.shape[0], 0:r.shape[1]] * step
    x = np.round((xx - p[1]) / p[0]).astype(int); y = np.round((yy - p[2]) / p[0]).astype(int)
    ok = (x >= 0) & (x < m.shape[1]) & (y >= 0) & (y < m.shape[0])
    w = np.zeros(r.shape, bool); w[ok] = m[y[ok], x[ok]]; return iou(r, w)


def overlay(ref, m):
    """grey = match, red = sheet has it and the model misses it, blue = model has extra"""
    d = np.ones(ref.shape + (3,), np.float32)
    d[ref & m] = (.15, .15, .15); d[ref & ~m] = (.95, .2, .2); d[~ref & m] = (.2, .45, .95); return d


def bands(ref, m, z_of_row, h_of_col, step=0.05):
    """per-height diagnostics: sheet vs model extents and miss/over pixel counts for each band of `step` metres.
    z_of_row / h_of_col map mask rows / columns to metres. Fix the band with the biggest error first."""
    rows = np.arange(ref.shape[0]); z = z_of_row(rows); out = []
    def ext(a, r):
        cols = np.nonzero(a[r])[0]
        return "%+.3f..%+.3f" % (h_of_col(cols[0]), h_of_col(cols[-1] + 1)) if len(cols) else "-"
    top = np.ceil(z.max() / step) * step
    while top > z.min():
        band = (z <= top) & (z > top - step)
        if (ref[band] | m[band]).any():
            r = rows[band][len(rows[band]) // 2]
            miss = int((ref[band] & ~m[band]).sum()); over = int((~ref[band] & m[band]).sum())
            out.append("z %.2f-%.2f  sheet %-16s model %-16s miss %6d over %6d" % (top - step, top, ext(ref, r), ext(m, r), miss, over))
        top = round(top - step, 6)
    return out


if __name__ == "__main__":          # self-check: shifted and scaled square is recovered
    a = np.zeros((120, 120), bool); a[30:90, 40:80] = True
    b = np.zeros((120, 120), bool); b[20:50, 10:30] = True
    assert iou(a, a) == 1.0 and iou(a, b) == 0.0
    v, s, tx, ty = align(a, b); assert v > 0.9, (v, s, tx, ty); print("silhouette self-check OK", round(v, 3))
