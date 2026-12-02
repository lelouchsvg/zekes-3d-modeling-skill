"""Sheet -> stylized game-ready character, headless in stock Blender 4.2+ / 5.x.

blender -b --factory-startup --python-exit-code 1 -P scripts/pipeline.py -- \
    --sheet sheet.png --views views.json --character character.py --out out [--tag p1] [--param-fit 2]
    [--no-group-fit] [--style painted|smart] [--budget 8000] [--part-max 2000] [--no-optimize]
    [--export out/model.fbx|.glb] [--engine eevee|workbench]

Steps: masks + grid overlays + sheet consistency -> build parts from the character module -> optional parameter
descent -> bounded group fit -> silhouette scores -> stylized shading -> board + turn renders -> optimization
pass -> re-score -> save .blend, scores.json, optional export. Every number printed here is measured."""
import argparse, importlib.util, json, os, sys, time, re, math
from pathlib import Path
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import bpy
import sheet as S, fit, shade, optimize

ap = argparse.ArgumentParser()
ap.add_argument("--sheet", required=True); ap.add_argument("--views", required=True); ap.add_argument("--character", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--tag", default="p1"); ap.add_argument("--param-fit", type=int, default=0)
ap.add_argument("--no-group-fit", action="store_true"); ap.add_argument("--style", default="painted", choices=("painted", "smart"))
ap.add_argument("--budget", type=int, default=8000); ap.add_argument("--part-max", type=int, default=2000); ap.add_argument("--no-optimize", action="store_true")
ap.add_argument("--resume-params", action="store_true"); ap.add_argument("--remove-buried", action="store_true"); ap.add_argument("--export"); ap.add_argument("--engine", default="eevee", choices=("eevee", "workbench"))
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
if not re.fullmatch(r'[A-Za-z0-9_-]+', a.tag): ap.error('tag must use letters, digits, hyphens or underscores')
if a.param_fit < 0 or a.budget < 4 or a.part_max < 4: ap.error('invalid fit rounds or triangle budget')
for path in (a.sheet, a.views, a.character):
    if not os.path.isfile(path): ap.error('input not found: ' + path)
if a.export and Path(a.export).suffix.lower() not in ('.glb', '.fbx'): ap.error('export must end in .glb or .fbx')
if bpy.app.version < (4, 2, 0): ap.error('Blender 4.2 or newer is required')
t0 = time.time(); S.ENGINE = a.engine; out = os.path.abspath(a.out); os.makedirs(out, exist_ok=True)

for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)      # factory scene has a cube, camera and light
S.setup_scene()
sh = S.Sheet(a.sheet, a.views, out)
consistency = sh.prep()

spec = importlib.util.spec_from_file_location("character", os.path.abspath(a.character)); ch = importlib.util.module_from_spec(spec)
sys.path.insert(0, os.path.dirname(os.path.abspath(a.character))); spec.loader.exec_module(ch)
P = dict(getattr(ch, "PARAMS", {})); ppath = os.path.join(out, "study", "params.json")
if a.resume_params:
    with open(ppath) as f: saved = json.load(f)
    if set(saved) != set(P): raise ValueError('Saved parameters do not match this character module')
    P.update(saved)
if a.param_fit and (not callable(getattr(ch, 'valid', None)) or not getattr(ch, 'STEPS', None)):
    raise ValueError('--param-fit requires valid(P) and nonempty STEPS')
if a.param_fit and any(k not in P or not isinstance(v,(float,int)) or not math.isfinite(v) or v <= 0 for k,v in ch.STEPS.items()):
    raise ValueError('STEPS must contain known parameters with positive finite increments')
if callable(getattr(ch,'valid',None)) and not ch.valid(P): raise ValueError('Initial character parameters fail valid(P)')
col = bpy.data.collections.new(getattr(ch, "NAME", "Character")); bpy.context.scene.collection.children.link(col)
objs = {}


def rebuild(P, lite=False):
    for o in list(col.objects):
        me = o.data; bpy.data.objects.remove(o, do_unlink=True); bpy.data.meshes.remove(me)
    objs.clear()
    parts = ch.build(P, lite)
    if not parts or any(not len(m.f) for m in parts.values()): raise ValueError('Character build returned no geometry or an empty part')
    for n,m in parts.items():
        if n != m.name: raise ValueError('Part key must match Mesh.name: ' + n)
        if any(i not in ch.PALETTE for i in m.m): raise ValueError('Unknown material ID in ' + n)
        objs[n] = m.to_object(col)


def score():
    from silhouette import iou
    r = {v: round(iou(sh.mask(v), sh.shot(v)), 4) for v in sh.views}; return sum(r.values()) / len(r), r


if a.param_fit:
    initial = dict(P)
    rebuild(initial); baseline, _ = score()
    with open(os.path.join(out, "study", "fit_log.txt"), "a") as log:
        def say(t): print(t, flush=True); log.write(t + "\n"); log.flush()
        P, best, _ = fit.descend(P, ch.STEPS, lambda Q: rebuild(Q, True), score, ch.valid, a.param_fit, say)
    rebuild(P); full_score, _ = score()
    if full_score < baseline: P = initial; print('Parameter fit rejected at full resolution', flush=True)
    with open(ppath, 'w') as f: json.dump(P, f, indent=1)
rebuild(P)
print("GEOM %.1f s" % (time.time() - t0), flush=True)
scores = {"sheet_consistency_cap": consistency, "build": S.silhouettes(sh, objs.values(), a.tag + "_build")}
if not a.no_group_fit and getattr(ch, "GROUPS", None):
    from validation import acceptable
    old = {n: fit._coords(o) for n,o in objs.items()}
    path = os.path.join(out, "study", "fit_%s.json" % a.tag)
    fit.group_fit(sh, objs, ch.GROUPS, getattr(ch, "LIMITS", {}), path)
    candidate = S.silhouettes(sh, objs.values(), a.tag + '_fit_candidate')
    scores['fit_candidate'] = candidate
    baseline = scores['build']
    if not acceptable(baseline, candidate, sh.views) or sum(candidate[v] for v in sh.views) < sum(baseline[v] for v in sh.views):
        for n,o in objs.items(): fit._put(o,old[n])
        os.replace(path, path + '.rejected')
        scores['group_fit_accepted'] = False
    else: scores['group_fit_accepted'] = True
    scores['fit'] = S.silhouettes(sh, objs.values(), a.tag)
print("SCORES", json.dumps(scores), flush=True)

for n, o in objs.items():
    if n in getattr(ch, "FLAT_SHADED", ()): o.data.polygons.foreach_set("use_smooth", [False] * len(o.data.polygons))
shade.assign(objs.values(), ch.PALETTE, a.style, getattr(ch, "OUTLINE", 0.0035), getattr(ch, "NO_OUTLINE", ()))
S.board(sh, list(objs.values()), os.path.join(sh.renders, "board_%s.png" % a.tag))
S.turn(sh, list(objs.values()), os.path.join(sh.renders, "turn_%s.png" % a.tag))

if not a.no_optimize:
    backup = {n:o.data.copy() for n,o in objs.items()}
    scores["optimize"] = optimize.run(list(objs.values()), a.budget, a.part_max, margin=.002 if a.remove_buried else None)
    for o in objs.values(): shade.curvature(o)                        # decimation moved vertices: recompute the edge map
    scores["optimized"] = S.silhouettes(sh, objs.values(), a.tag + "_opt")
    ref = scores.get("fit", scores["build"])
    drop = max(ref[v] - scores["optimized"][v] for v in sh.views)
    scores["optimized_max_iou_drop"] = round(drop, 4)
    print("OPTIMIZED SCORES", json.dumps(scores["optimized"]), "max IoU drop %.4f" % drop, "(limit 0.01: %s)" % ("OK" if drop <= 0.01 else "TOO MUCH, raise the budget"), flush=True)
    counts = [optimize.tris(o) for o in objs.values()]
    accepted = drop <= .01 + 1e-9 and all(counts) and sum(counts) <= a.budget and max(counts) <= a.part_max
    scores['optimization_accepted'] = accepted
    if not accepted:
        for n,o in objs.items():
            failed=o.data; o.data=backup[n]; bpy.data.meshes.remove(failed)
        print('Optimization rejected; restored original meshes. Increase budget or revise parts.', flush=True)
    else:
        for me in backup.values(): bpy.data.meshes.remove(me)
        S.turn(sh, list(objs.values()), os.path.join(sh.renders, "turn_%s_opt.png" % a.tag))

scores["tris"] = {n: optimize.tris(o) for n, o in objs.items()}; scores["tris_total"] = sum(scores["tris"].values())
scores['budget_met'] = scores['tris_total'] <= a.budget and max(scores['tris'].values()) <= a.part_max
scores['final'] = (scores['optimized'] if scores.get('optimization_accepted') else scores.get('fit',scores['build']))
print("TRIS", scores["tris_total"], scores["tris"], flush=True)
json.dump(scores, open(os.path.join(out, "scores_%s.json" % a.tag), "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "model_%s.blend" % a.tag))
if a.export and not a.no_optimize and not scores.get('optimization_accepted'):
    raise RuntimeError('Export blocked: optimization failed quality or budget checks. Unoptimized .blend and diagnostics saved.')
if a.export:
    print('EXPORT WARNING: procedural materials are Blender-only; exporting simplified palette PBR materials without baked textures.', flush=True)
    # Replace materials for export only; the .blend above keeps the procedural look.
    for i, (name, hexcol, rough, metal) in ch.PALETTE.items():
        m = bpy.data.materials.new(name + '_Export'); m.use_nodes=True; m.diffuse_color=shade.HEX(hexcol)
        bsdf=m.node_tree.nodes.get('Principled BSDF'); bsdf.inputs['Base Color'].default_value=m.diffuse_color
        bsdf.inputs['Roughness'].default_value=rough; bsdf.inputs['Metallic'].default_value=metal
        for o in objs.values(): o.data.materials[i]=m
    for o in bpy.data.objects: o.select_set(False)
    for o in objs.values(): o.select_set(True)
    p = os.path.abspath(a.export)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if p.lower().endswith(".fbx"): result = bpy.ops.export_scene.fbx(filepath=p, use_selection=True, use_mesh_modifiers=False, object_types={"MESH"})
    else: result = bpy.ops.export_scene.gltf(filepath=p, use_selection=True, export_apply=False, export_format="GLB", export_animations=False)
    if "FINISHED" not in result or not os.path.isfile(p) or os.path.getsize(p) == 0: raise RuntimeError("Export failed: " + p)
    print("EXPORTED", p, flush=True)
print("DONE %.1f s" % (time.time() - t0), flush=True)
