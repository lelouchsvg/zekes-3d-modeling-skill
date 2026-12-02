# Building parts

## Construction by part type

| Part | Method |
|---|---|
| Organic body, heads, limbs | SDF ellipsoids and round cones, smooth union (k 0.02-0.1), surface nets, relax, decimate |
| Two legs | Blend each leg into the pelvis only (smooth min k ~0.1), then combine the sides with a HARD min: a crease between the legs, never one welded blob |
| Tight clothing | The body field inflated by an offset (6-16 mm), cut straight across the limb; a separate crisp cuff band conformed to that limb only |
| Baggy clothing | Body/leg field minus a larger inflation with a lantern profile, so the body can never poke through |
| Skirts, capes, aprons, straps | Grid sheets conformed onto the union of everything underneath (`sdf.project` rays aimed so the hit lands where intended), given thickness with `Mesh.sheet` |
| Folded paper, crystals, faceted armour | SDF = max of planes of a convex hull (rings offset half a step make triangular folds), flat shaded |
| Round hard parts (barrels, rings, lanterns, pods) | Lathe from the per-row or per-column extent of the side mask |
| Blades, flat organic slabs, emblems, flames, leaves | Trace the outline from the mask, inflate with thickness from the end view at that row (elliptic profile from the distance to the edge) |
| Hard-surface blocks and limbs | Bevelled profile extrusions with notches, inset panels, chamfered edges (chamfer faces tagged for edge highlights) |
| Glow, eyes that emit | Separate parts with their own material (engine glow: Neon / emissive) |
| VFX (fire, sparks, smoke) | Not geometry: sprites or particles in the engine |

## Shape lessons that generalise
- Measure ratios (length : height, span : body) from the turnaround before building; eyeballed ratios were off
  by 30-50% in practice.
- Model in the most open pose the sheet allows (wings spread, arms clear of the body); folding is the rig's job.
- Ribbons and thin cards oriented flat vanish from the side: give them width in the direction the views see.
- Planar curls (whiskers, cloud swirls) need a fixed side vector; an automatic tangent frame flips.
- Tapers read better than blobs: a thigh is widest high and tapers to the knee; no stray knee or calf bulbs
  unless the art shows them.
- When the user switches which reference leads a region, map its landmarks with a scale from a feature both
  references share, and drop the sheet fit for that region.
- Guessing what a user's word means ("arc", "bulky") twice costs passes: render two variants and ask.
- Hunt for thin trim lines, accent stripes and small appendages: they are easy to miss and users notice.
