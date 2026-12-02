"""Blender mesh builder. A Mesh collects pieces (SDF solids, lathes, tubes, sheets) for ONE game part.
Each face carries a material id (`mat` face attribute -> material_index); each vertex keeps a `loc`
paint coordinate and its `rest` sculpt position (the silhouette fit moves `co`, never `rest`)."""
import math
import numpy as np
import bpy
from sdf import frame, unit


class Mesh:
    def __init__(self, name):
        self.name = name; self.v = []; self.loc = []; self.f = []; self.m = []

    def add(self, verts, faces, mat, local=None):
        base = len(self.v); verts = np.asarray(verts, np.float32)
        self.v.extend(verts.tolist())
        self.loc.extend((np.zeros_like(verts) if local is None else np.asarray(local, np.float32)).tolist())
        for fc in faces:
            self.f.append([base + int(i) for i in fc]); self.m.append(int(mat))

    def solid(self, field, voxel, mat, target, smooth=3):
        """mesh an sdf.Field with surface nets, relax, decimate to about `target` triangles"""
        verts, faces = field.mesh(voxel)
        if not len(faces): raise ValueError(f"{self.name}: SDF produced no faces; check voxel size and field")
        me = bpy.data.meshes.new("tmp"); me.from_pydata(verts.tolist(), [], faces.tolist()); me.update()
        o = bpy.data.objects.new("tmp", me); bpy.context.scene.collection.objects.link(o)
        s = o.modifiers.new("s", "SMOOTH"); s.factor = 0.5; s.iterations = smooth
        d = o.modifiers.new("d", "DECIMATE"); d.ratio = min(1.0, target / (2.0 * len(faces)))
        out = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        out.validate()                                   # decimate can leave a duplicate face
        co = np.zeros(len(out.vertices) * 3, np.float32); out.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        self.add(co, [list(p.vertices) for p in out.polygons], mat)
        bpy.data.objects.remove(o); bpy.data.meshes.remove(me); bpy.data.meshes.remove(out)

    def lathe(self, c, axis, profile, segs, mat):
        """surface of revolution: profile = [(radius, height), ...] along `axis` from centre `c`"""
        R = frame(axis); verts = []; loc = []; c = np.asarray(c, np.float32)
        for r, h in profile:
            for k in range(segs):
                a = 2 * math.pi * k / segs
                verts.append(c + R[:, 0] * (r * math.cos(a)) + R[:, 1] * (r * math.sin(a)) + R[:, 2] * h); loc.append((r * math.cos(a), r * math.sin(a), h))
        faces = [[i * segs + k, i * segs + (k + 1) % segs, (i + 1) * segs + (k + 1) % segs, (i + 1) * segs + k][::-1]
                 for i in range(len(profile) - 1) for k in range(segs)]
        self.add(verts, faces, mat, loc)

    def tube(self, pts, radii, segs, mat):
        """capped tube along a polyline (straps, cables, trims)"""
        pts = np.asarray(pts, np.float32); verts = []; loc = []; n = len(pts)
        for i, p in enumerate(pts):
            R = frame(unit(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]))
            for k in range(segs):
                a = 2 * math.pi * k / segs
                verts.append(p + (R[:, 0] * math.cos(a) + R[:, 1] * math.sin(a)) * radii[i]); loc.append((i, a, 0))
        faces = [[i * segs + k, i * segs + (k + 1) % segs, (i + 1) * segs + (k + 1) % segs, (i + 1) * segs + k] for i in range(n - 1) for k in range(segs)]
        faces.append(list(range(segs))[::-1]); faces.append([(n - 1) * segs + k for k in range(segs)])
        self.add(verts, faces, mat, loc)

    def sheet(self, rows, mat, thick):
        """grid of points (rows x cols x 3) -> closed slab of given thickness (cloth, capes, straps)"""
        P = np.array(rows, np.float32); nr, nc = P.shape[:2]
        N = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)); N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
        verts = np.concatenate([(P + N * thick / 2).reshape(-1, 3), (P - N * thick / 2).reshape(-1, 3)]); n = nr * nc; faces = []
        for j in range(nr - 1):
            for i in range(nc - 1):
                a, b, c, d = j * nc + i, j * nc + i + 1, (j + 1) * nc + i + 1, (j + 1) * nc + i
                faces += [[a, b, c, d], [n + d, n + c, n + b, n + a]]
                for (p, q), edge in (((a, b), j == 0), ((b, c), i == nc - 2), ((c, d), j == nr - 2), ((d, a), i == 0)):
                    if edge: faces.append([q, p, n + p, n + q])           # rim wall
        self.add(verts, faces, mat)

    def to_object(self, collection, sharp_deg=48):
        me = bpy.data.meshes.new(self.name); me.from_pydata(self.v, [], self.f); me.update(); me.validate()
        assert len(me.polygons) == len(self.m), (self.name, "degenerate faces removed", len(self.m) - len(me.polygons))
        me.attributes.new("mat", "FLOAT", "FACE").data.foreach_set("value", np.array(self.m, np.float32))
        me.attributes.new("loc", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.array(self.loc, np.float32).ravel())
        me.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.array(self.v, np.float32).ravel())
        import bmesh
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        # Material slots are assigned by shade.assign; keep IDs in the mat attribute.
        if hasattr(me, "set_sharp_from_angle"):
            me.set_sharp_from_angle(angle=math.radians(sharp_deg))
        o = bpy.data.objects.new(self.name, me); collection.objects.link(o); return o
