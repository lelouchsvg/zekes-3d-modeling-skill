# Critic review loop

Run after every pass, before showing anything. Be the harshest neutral reviewer of your own model. If your
environment has a separate reviewer agent, give it the board, close-ups and the sheet; otherwise do it yourself.

## Inputs
- `renders/board_<tag>.png`: sheet views (top) over registered shaded renders (bottom), plus hero.
- `renders/sil_<tag>.png` and `study/bands_<tag>.txt`.
- Close-ups: render each region at the same framing as a zoomed sheet crop of that region (head, hands, feet,
  props, clothing edges). Whole-body boards hide problems.

## Checklist
1. Silhouette: which bands miss or overshoot, by how many centimetres.
2. Proportions: head : body : legs ratios against the grid measurements.
3. Every part present, counted and coloured as on the sheet (callouts, back view, small appendages, trims).
4. Construction: attachments buried at the root, no floating pieces, no welded legs, clean creases.
5. Shape language: tapers, arcs and flat planes as drawn; no blobs where the art has edges.
6. Surface: shading reads like the art (value range, edge highlights, ink lines), no noise on white areas.
7. Budget: triangles per part and total; anything over the cap.

## Output
A score out of 10 and a ranked fix list, each item measurable ("left boot 2 cm too narrow at z 0.05-0.10",
not "boots look off"). Fix the top items, re-run, re-review.

## Showing the user
After at most two passes: board, turn strip, silhouette overlay, scores with the sheet cap, triangle counts, and
the "not checked" list. Ask the one question that blocks the next pass, if any.
