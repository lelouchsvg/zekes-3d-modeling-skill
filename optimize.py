"""Game optimization pass: remove buried faces, decimate each part to a budget, report triangles.
Always re-score the silhouettes afterwards: an optimization that changes the shape is a regression."""
import numpy as np
import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def tris(o):
    o.data.calc_loop_triangles(); return len(o.data.loop_triangles)


def _tree(o):
    me = o.data; co = [o.matrix_world @ v.co for v in me.vertices]
    return BVHTree.FromPolygons(co, [tuple(p.vertices) for p in me.polygons])


def remove_buried(objs, margin=0.002):
    """delete faces whose vertices all sit deeper than `margin` inside another part (body under a coat, hidden
    layers). Inside test = nearest surface point + its normal, so the other part must be a closed, outward shell."""
    trees = {}
    for o in objs:
        bm = bmesh.new(); bm.from_mesh(o.data)
        closed = bool(bm.faces) and all(e.is_manifold and e.is_contiguous for e in bm.edges) and bm.calc_volume(signed=True) > 0
        bm.free()
        if closed: trees[o.name] = _tree(o)
    removed = {}
    for o in objs:
        me = o.data; inside = np.zeros(len(me.vertices), bool)
        for v in me.vertices:
            p = o.matrix_world @ v.co
            for n, t in trees.items():
                if n == o.name: continue
                hit = t.find_nearest(p)
                if hit[0] is not None and (p - hit[0]).dot(hit[1]) < -margin: inside[v.index] = True; break
        if not inside.any(): continue
        bm = bmesh.new(); bm.from_mesh(me)
        dead = [f for f in bm.faces if all(inside[v.index] for v in f.verts)]
        count = len(dead)
        if count == len(bm.faces): bm.free(); continue  # preserve separate parts
        bmesh.ops.delete(bm, geom=dead, context="FACES"); bm.to_mesh(me); bm.free(); me.update()
        removed[o.name] = count
    return removed


def decimate(o, target):
    """collapse-decimate one part to about `target` triangles; other modifiers (outline) stay live and untouched"""
    n = tris(o)
    if n <= target: return n
    off = [m for m in o.modifiers if m.show_viewport]
    for m in off: m.show_viewport = False
    d = o.modifiers.new("Decimate", "DECIMATE"); d.ratio = target / n
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    o.modifiers.remove(d)
    for m in off: m.show_viewport = True
    old = o.data; name = old.name; o.data = me; bpy.data.meshes.remove(old); me.name = name
    return tris(o)


def run(objs, budget, part_max, margin=None):
    """budget: whole-character triangles, part_max: per-part cap (e.g. Roblox MeshPart limit 20k, or tighter)"""
    before = {o.name: tris(o) for o in objs}
    removed = remove_buried(objs, margin) if margin is not None else {}
    mid = {o.name: tris(o) for o in objs}; ratio = min(1.0, budget / max(1, sum(mid.values())))
    after = {o.name: decimate(o, max(4, int(min(part_max, mid[o.name] * ratio)))) for o in objs}
    print("OPTIMIZE buried faces removed", removed, flush=True)
    print("TRIS before %d after %d (budget %d, part max %d)" % (sum(before.values()), sum(after.values()), budget, part_max), flush=True)
    return {"before": before, "after": after, "buried_faces_removed": removed}
