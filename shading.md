# Stylized shading

`shade.assign(objs, PALETTE, style, outline)` builds one material per palette id; faces pick theirs from the
`mat` attribute. No UVs are needed for previews (noise uses object coordinates).

## Styles
- `painted` (hand-painted): base colour x brushed value noise (under 10% swing) x cavity AO x top-light height
  gradient, plus a painted edge highlight driven by the `curv` attribute.
- `smart` (Substance-like): base -> grunge -> cavity dirt -> edge wear -> height gradient, roughness from grunge.
- `curvature(o)`: per-vertex convexity, high-passed so only real creases and edges light up. Re-run it after
  decimation.
- Outline: inverted hull (Solidify, flipped normals, backface-culled dark material). In an engine, export it as
  a separate flipped, slightly larger mesh or use the engine's outline feature.

## Painting rules that held up
- Hand-painted means the light lives in the texture: form light, cavity dark, edge highlight, ink line, colour
  variation. Roughness 0.8-0.95, low specular.
- Fine detail under 3% value change; keep noise off white areas (it reads as dirt).
- Measure colours from the sheet (median of a region) instead of guessing hex.
- Keep emission around 1.2 in previews under the Standard view transform; higher clips toward white.
- Per-part random jitter of hue/value stops repeated parts looking cloned.
- Plain colour on a sheet often hides a pattern in the callouts: check close-ups for scripts, stitches, runes.

## Baking for an engine
Engines do not run Blender node trees. Per part: smart-UV project -> Cycles DIFFUSE colour-only bake of the
material into an image -> optional tangent NORMAL bake for fine relief -> swap to one image material -> render
to verify. Texture size per part by screen size (for a small character: 512 for big parts, 256 for the rest).
Glow parts skip the bake and use the engine's emissive or Neon material.
