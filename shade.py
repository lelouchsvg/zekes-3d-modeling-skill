"""Stylized materials emulated in Blender nodes (no UVs needed for previews).

style "painted": hand-painted look - soft brushed value noise, cavity darkening (AO), top-light gradient,
                 painted edge highlight from a curvature attribute.
style "smart":   Substance-style smart-material stack - base -> grunge -> cavity dirt -> edge wear -> height gradient.
Both read the per-vertex `curv` attribute computed by curvature(). Ink outline = inverted-hull Solidify shell
(the same trick works in Roblox as a flipped, slightly larger mesh).
For a real game build, bake the result to a texture per part (see references/optimization.md)."""
import numpy as np
import bpy

HEX = lambda h: tuple([(int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)] + [1.0])


class NB:
    """tiny node-builder helper"""
    def __init__(self, mat):
        mat.use_nodes = True; self.nt = mat.node_tree; self.nt.nodes.clear()
        self.out = self.n("ShaderNodeOutputMaterial"); self.bsdf = self.n("ShaderNodeBsdfPrincipled"); self.l(self.bsdf.outputs[0], self.out.inputs[0])
    def n(self, t, **kw):
        x = self.nt.nodes.new(t)
        for k, v in kw.items(): setattr(x, k, v)
        return x
    def l(self, a, b): self.nt.links.new(a, b)
    def math(self, op, a, b=None):
        m = self.n("ShaderNodeMath", operation=op)
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): m.inputs[i].default_value = v
            else: self.l(v, m.inputs[i])
        return m.outputs[0]
    def smooth(self, x, a, b):
        r = self.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); self.l(x, r.inputs[0]); r.inputs[1].default_value = a; r.inputs[2].default_value = b
        return r.outputs[0]
    def rng(self, x, a, b, lo, hi):
        r = self.n("ShaderNodeMapRange"); self.l(x, r.inputs[0])
        for i, v in zip((1, 2, 3, 4), (a, b, lo, hi)): r.inputs[i].default_value = v
        return r.outputs[0]
    def noise(self, scale, detail=3.0):
        t = self.n("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = scale; t.inputs["Detail"].default_value = detail
        self.l(self.n("ShaderNodeTexCoord").outputs["Object"], t.inputs["Vector"]); return t.outputs["Fac"]
    def mix(self, fac, a, b, blend="MIX"):
        m = self.n("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        for i, v in ((0, fac), (6, a), (7, b)):
            if isinstance(v, (int, float, tuple)):
                m.inputs[i].default_value = (v, v, v, 1.0) if i in (6, 7) and isinstance(v, (int, float)) else v
            else: self.l(v, m.inputs[i])
        return m.outputs[2]


def painted(nb, col, light):
    c = nb.mix(1.0, col, nb.rng(nb.noise(14.0, 4.0), 0.0, 1.0, 0.90, 1.08), "MULTIPLY")          # brushed value variation (<10%)
    ao = nb.n("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.04
    c = nb.mix(0.35, c, ao.outputs["AO"], "MULTIPLY")                                             # cavities painted darker
    z = nb.n("ShaderNodeSeparateXYZ"); nb.l(nb.n("ShaderNodeNewGeometry").outputs["Position"], z.inputs[0])
    c = nb.mix(1.0, c, nb.rng(z.outputs[2], 0.0, 1.0, 0.86, 1.04), "MULTIPLY")                   # top-light gradient
    edge = nb.smooth(nb.n("ShaderNodeAttribute", attribute_name="curv").outputs["Fac"], 0.72, 0.95)   # only real creases, not tessellation noise
    return nb.mix(nb.math("MULTIPLY", edge, 0.35), c, light)                                      # painted edge highlight


def smart(nb, col, light):
    g = nb.noise(9.0, 8.0); c = nb.mix(1.0, col, nb.rng(g, 0.3, 0.7, 0.84, 1.06), "MULTIPLY")     # grunge
    ao = nb.n("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.03
    dirt = nb.smooth(nb.math("SUBTRACT", 1.0, ao.outputs["AO"]), 0.15, 0.75)
    c = nb.mix(nb.math("MULTIPLY", dirt, 0.85), c, (0.30, 0.22, 0.16, 1), "MULTIPLY")             # cavity dirt
    edge = nb.smooth(nb.n("ShaderNodeAttribute", attribute_name="curv").outputs["Fac"], 0.60, 0.85)
    c = nb.mix(nb.math("MULTIPLY", edge, 0.7), c, light)                                          # edge wear
    z = nb.n("ShaderNodeSeparateXYZ"); nb.l(nb.n("ShaderNodeNewGeometry").outputs["Position"], z.inputs[0])
    c = nb.mix(1.0, c, nb.rng(z.outputs[2], 0.0, 0.5, 0.80, 1.0), "MULTIPLY")                    # height gradient
    nb.l(nb.rng(g, 0.0, 1.0, 0.72, 1.0), nb.bsdf.inputs["Roughness"]); return c


def lighten(h, k=0.35):
    c = HEX(h); return tuple([x + (1 - x) * k for x in c[:3]] + [1.0])


def make(name, hexcol, rough, metal, style):
    m = bpy.data.materials.new(name); nb = NB(m)
    col = HEX(hexcol); m.diffuse_color = col; c = (smart if style == "smart" else painted)(nb, col, lighten(hexcol))
    nb.l(c, nb.bsdf.inputs["Base Color"]); nb.bsdf.inputs["Metallic"].default_value = metal
    if style != "smart": nb.bsdf.inputs["Roughness"].default_value = rough
    return m


def outline_material(hexcol="2b2024"):
    m = bpy.data.materials.new("Outline"); nb = NB(m); nb.bsdf.inputs["Base Color"].default_value = HEX(hexcol); nb.bsdf.inputs["Roughness"].default_value = 1.0
    m.diffuse_color = HEX(hexcol)
    m.use_backface_culling = True                                  # inverted hull: only the far side of the shell shows, as a rim line
    return m


def curvature(o, iters=2):
    """baked-style convexity per vertex (0.5 = flat, >0.5 convex edge) -> point attribute `curv` (a curvature map)"""
    me = o.data; n = len(me.vertices)
    if not n: return
    co = np.zeros(n * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    nr = np.zeros(n * 3, np.float32); me.vertex_normals.foreach_get("vector", nr); nr = nr.reshape(-1, 3)
    e = np.zeros(len(me.edges) * 2, np.int32); me.edges.foreach_get("vertices", e); e = e.reshape(-1, 2)
    d = co[e[:, 1]] - co[e[:, 0]]; l = np.maximum(np.linalg.norm(d, axis=1), 1e-7)
    k = np.zeros(n, np.float32); c = np.zeros(n, np.float32)
    np.add.at(k, e[:, 0], -(nr[e[:, 0]] * d).sum(1) / l); np.add.at(k, e[:, 1], (nr[e[:, 1]] * d).sum(1) / l)
    np.add.at(c, e[:, 0], 1); np.add.at(c, e[:, 1], 1); k /= np.maximum(c, 1)
    def blur(x, it):
        for _ in range(it):
            a = np.zeros(n, np.float32); np.add.at(a, e[:, 0], x[e[:, 1]]); np.add.at(a, e[:, 1], x[e[:, 0]]); x = 0.5 * x + 0.5 * a / np.maximum(c, 1)
        return x
    k = blur(k, iters); k = k - blur(k, 25)                       # high-pass: real edges and creases, not overall roundness
    s_ = max(float(np.percentile(np.abs(k), 95)), 1e-6)
    at = me.attributes.get("curv") or me.attributes.new("curv", "FLOAT", "POINT")
    at.data.foreach_set("value", np.clip(0.5 + 0.5 * k / s_, 0, 1).astype(np.float32))


def assign(objs, palette, style="painted", outline=0.0035, no_outline=()):
    """palette: {id: (name, hex, roughness, metallic)} with ids 0..N-1 = the `mat` ids used by the build.
    Material slot N is the outline. Set material_index AFTER filling the slots (materials.clear() resets it)."""
    ids = sorted(palette); assert ids == list(range(len(ids))), "palette ids must be 0..N-1"
    mats = [make(palette[i][0], *palette[i][1:], style) for i in ids] + [outline_material()]
    for o in objs:
        curvature(o); o.data.materials.clear()
        for m in mats: o.data.materials.append(m)
        mm = np.zeros(len(o.data.polygons), np.float32); o.data.attributes["mat"].data.foreach_get("value", mm)
        o.data.polygons.foreach_set("material_index", np.round(mm).astype(np.int32)); o.data.update()
        if outline and o.name not in no_outline and "Outline" not in o.modifiers:
            s = o.modifiers.new("Outline", "SOLIDIFY"); s.thickness = outline; s.offset = 1.0; s.use_flip_normals = True
            s.use_rim = False; s.material_offset = len(ids); s.use_even_offset = False      # even offset spikes at thin tips
