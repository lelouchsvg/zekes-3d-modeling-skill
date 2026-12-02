"""Sheet -> stylized game-ready character, headless in stock Blender 4.2+ / 5.x.

blender -b --factory-startup --python-exit-code 1 -P scripts/pipeline.py -- \
    --sheet sheet.png --views views.json --character character.py --out out [--tag p1] [--param-fit 2]
    [--no-group-fit] [--style painted|smart] [--budget 8000] [--part-max 2000] [--no-optimize]
    [--export out/model.fbx|.glb] [--engine eevee|workbench]

Steps: masks + grid overlays + sheet consistency -> build parts from the character module -> optional parameter
descent -> bounded group fit -> silhouette scores -> stylized shading -> board + turn renders -> optimization
pass -> re-score -> save .blend, scores.json, optional export. Every number printed here is measured."""
import argparse, importlib.util, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import bpy
import sheet as S, fit, shade, optimize

ap = argparse.ArgumentParser()
ap.add_argument("--sheet", required=True); ap.add_argument("--views", required=True); ap.add_argument("--character", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--tag", default="p1"); ap.add_argument("--param-fit", type=int, default=0)
ap.add_argument("--no-group-fit", action="store_true"); ap.add_argument("--style", default="painted", choices=("painted", "smart"))
ap.add_argument("--budget", type=int, default=8000); ap.add_argument("--part-max", type=int, default=2000); ap.add_argument("--no-optimize", action="store_true")
ap.add_argument("--export"); ap.add_argument("--engine", default="eevee", choices=("eevee", "workbench"))
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
t0 = time.time(); S.ENGINE = a.engine; out = os.path.abspath(a.out); os.makedirs(out, exist_ok=True)

for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)      # factory scene has a cube, camera and light
S.setup_scene()
sh = S.Sheet(a.sheet, a.views, out)
consistency = sh.prep()

spec = importlib.util.spec_from_file_location("character", os.path.abspath(a.character)); ch = importlib.util.module_from_spec(spec)
sys.path.insert(0, os.path.dirname(os.path.abspath(a.character))); spec.loader.exec_module(ch)
P = dict(getattr(ch, "PARAMS", {})); ppath = os.path.join(out, "study", "params.json")
if os.path.exists(ppath): P.update(json.load(open(ppath)))
col = bpy.data.collections.new(getattr(ch, "NAME", "Character")); bpy.context.scene.collection.children.link(col)
objs = {}


def rebuild(P, lite=False):
    for o in list(col.objects):
        me = o.data; bpy.data.objects.remove(o, do_unlink=True); bpy.data.meshes.remove(me)
    objs.clear(); objs.update({n: m.to_object(col) for n, m in ch.build(P, lite).items() if len(m.f)})


def score():
    from silhouette import iou
    r = {v: round(iou(sh.mask(v), sh.shot(v)), 4) for v in sh.views}; return sum(r.values()) / len(r), r


if a.param_fit:
    log = open(os.path.join(out, "study", "fit_log.txt"), "a")
    def say(t): print(t, flush=True); log.write(t + "\n"); log.flush()
    P, best, _ = fit.descend(P, ch.STEPS, lambda Q: rebuild(Q, True), score, getattr(ch, "valid", lambda Q: True), a.param_fit, say)
    json.dump(P, open(ppath, "w"), indent=1)
rebuild(P)
print("GEOM %.1f s" % (time.time() - t0), flush=True)
scores = {"sheet_consistency_cap": consistency, "build": S.silhouettes(sh, objs.values(), a.tag + "_build")}
if not a.no_group_fit and getattr(ch, "GROUPS", None):
    fit.group_fit(sh, objs, ch.GROUPS, getattr(ch, "LIMITS", {}), os.path.join(out, "study", "fit_%s.json" % a.tag))
    scores["fit"] = S.silhouettes(sh, objs.values(), a.tag)
print("SCORES", json.dumps(scores), flush=True)

for n, o in objs.items():
    if n in getattr(ch, "FLAT_SHADED", ()): o.data.polygons.foreach_set("use_smooth", [False] * len(o.data.polygons))
shade.assign(objs.values(), ch.PALETTE, a.style, getattr(ch, "OUTLINE", 0.0035), getattr(ch, "NO_OUTLINE", ()))
S.board(sh, list(objs.values()), os.path.join(sh.renders, "board_%s.png" % a.tag))
S.turn(sh, list(objs.values()), os.path.join(sh.renders, "turn_%s.png" % a.tag))

if not a.no_optimize:
    scores["optimize"] = optimize.run(list(objs.values()), a.budget, a.part_max)
    for o in objs.values(): shade.curvature(o)                        # decimation moved vertices: recompute the edge map
    scores["optimized"] = S.silhouettes(sh, objs.values(), a.tag + "_opt")
    ref = scores.get("fit", scores["build"])
    drop = max(ref[v] - scores["optimized"][v] for v in sh.views)
    scores["optimized_max_iou_drop"] = round(drop, 4)
    print("OPTIMIZED SCORES", json.dumps(scores["optimized"]), "max IoU drop %.4f" % drop, "(limit 0.01: %s)" % ("OK" if drop <= 0.01 else "TOO MUCH, raise the budget"), flush=True)
    S.turn(sh, list(objs.values()), os.path.join(sh.renders, "turn_%s_opt.png" % a.tag))

scores["tris"] = {n: optimize.tris(o) for n, o in objs.items()}; scores["tris_total"] = sum(scores["tris"].values())
print("TRIS", scores["tris_total"], scores["tris"], flush=True)
json.dump(scores, open(os.path.join(out, "scores_%s.json" % a.tag), "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "model_%s.blend" % a.tag))
if a.export:
    for o in bpy.data.objects: o.select_set(o.name in objs)
    p = os.path.abspath(a.export)
    if p.lower().endswith(".fbx"): bpy.ops.export_scene.fbx(filepath=p, use_selection=True, use_mesh_modifiers=False, object_types={"MESH"})
    else: bpy.ops.export_scene.gltf(filepath=p, use_selection=True, export_apply=False)
    print("EXPORTED", p, flush=True)
print("DONE %.1f s" % (time.time() - t0), flush=True)
