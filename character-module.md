# Character module contract

`pipeline.py --character my_char.py` imports your module. The scripts folder and your module's folder are on
`sys.path`, so `import sdf` and `from mesh import Mesh` work.

| Name | Required | Meaning |
|---|---|---|
| `build(P, lite=False)` | yes | returns `{part_name: Mesh}`. `lite=True` is used inside the parameter fitter: coarser voxels and lower triangle targets, same shape |
| `PALETTE` | yes | `{id: (name, hex, roughness, metallic)}`, ids `0..N-1`, the `mat` values your faces use |
| `PARAMS` | no | `{name: float}` build parameters (measured from the grids). Saved fits in `<out>/study/params.json` override them only with `--resume-params` |
| `STEPS` | for `--param-fit` | `{name: step}` first step size per parameter (halves when progress stalls) |
| `valid(P)` | required for parameter fit | physical bounds; return False for any cheating shape |
| `GROUPS` | for group fit | `{group: (part names...)}`; attachments go with what they hang on |
| `LIMITS` | no | `{group: (max scale change, max shift metres)}`, default (0.05, 0.02) |
| `NAME` | no | collection name |
| `FLAT_SHADED` | no | part names rendered faceted (folded paper, crystal, hard stone) |
| `OUTLINE`, `NO_OUTLINE` | no | outline thickness in metres (0 = none) and parts without it (glow, eyes) |

## Mesh API (`scripts/mesh.py`)
- `Mesh(name).solid(field, voxel, mat, target)`: surface-nets an `sdf.Field`, relaxes, decimates to ~target tris.
  Voxel: about 1/100 of the part size; features need at least 2 voxels of width or they saw-tooth.
- `.lathe(c, axis, [(r, h), ...], segs, mat)`, `.tube(points, radii, segs, mat)`, `.sheet(grid, mat, thick)`.
- Several pieces can go in one Mesh (eyes inside the head part with their own `mat`).

## sdf API (`scripts/sdf.py`)
`ell(c, r, rot)`, `cone(a, b, ra, rb)` (round cone / capsule), `torus`, `cyl(c, axis, R, half, round_)`,
`custom(fn, lo, hi)`; `Field().add(prim, k)` smooth union with blend radius k, `.sub(prim, k)` smooth cut,
`.cut_below(z)` flat floor, `.merge(field, k)`; `project(field, centres, dirs, rmax)` ray-marches onto a
surface (conform straps, bands, garments); `normal(field, P)`. `frame(forward)` gives an orthonormal basis.
`rot` matrices hold the local axes as columns.
