# Reproduce the sculpt workflow

Use PowerShell with `$b` set to the Blender executable, `$K` to the main skill root and `$d` to a fresh working directory. The example targets Blender 5.2.3 and its bundled Python. Run background operations in fresh processes, away from unsaved user scenes.

```powershell
$b = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$Carve = Join-Path $K 'modules/sculpt'
$d = Join-Path $PWD 'panel-sample'
New-Item -ItemType Directory -Path $d -ErrorAction Stop | Out-Null
& $b -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$Carve/scripts/sample_panel.py" -- "$d"
& $b -b --factory-startup --disable-autoexec "$d/blockout.blend" --python-exit-code 1 -P "$Carve/scripts/run_sculpt.py" -- "$Carve/references/actions.json" "$d/high.blend"
& $b -b --factory-startup --disable-autoexec "$d/high.blend" --python-exit-code 1 -P "$Carve/scripts/clay_review.py" -- "$Carve/references/view.json" "$d/clay"
& $b -b --factory-startup --disable-autoexec "$d/high.blend" --python-exit-code 1 -P "$Carve/scripts/check_relief.py" -- "$Carve/references/sections.json" "$d/check.json"
```

Check `$LASTEXITCODE` after each step. Stop on nonzero and inspect the log. The sample Panel top lies at Z = 0.01 m and the example cuts a 2 mm groove. Copy the three JSON files to the project for other meshes and replace all dimensions with measured targets. Open only trusted .blend files. Keep a separate backup and write to unused paths.

Use [layered measurements and local refinement](detail-scales.md) where appropriate. These examples demonstrate individual operations. For joint reconstruction register layer targets first.

## Combine preparation and strokes

[actions.json](actions.json) addresses `objects` by name. Use independent, visible, local mesh copies with applied scale. Remove rigging, shape keys, constraints and unapplied modifiers from these copies only. Preserve source UVs, rigging and subdivision history.

- EL4CTEO sculpt_ops handles `prep`. Select `remesh=size`, `symmetrize=+X`, `inflate=distance`, `smooth=iterations`, `detail=strength,scale`, `apply` and `multires=levels` as needed. These geometric arguments use local Blender units. Put multires last. Generic detail displacement requires supporting evidence.
- Optional positive integer `simple_levels` increases planar sampling. Requesting it or `strokes` evaluates preparation modifiers into an editable dense copy. To keep multires levels, run prep alone and save separately. Resume repeated work from the correct checkpoint to avoid stacking changes.
- Scenario Sculptor handles `strokes`. Each needs `type`, `points_m` and `radius_m`. Points are world-space and all `_m` fields are meters. `ray` points from observer to surface. `reach_m` limits capture distance and defaults to the radius. Omitting ray uses nearest points. On thin or layered targets supply a direction, constrain radius or isolate the part. `symmetry_x` defaults off and mirrors in object-local X.
- [Profile strokes](profile.md) vary radius, depth, lips and taper along a path. Use [profile.json](profile.json) as a sample. Checks include density, masks, back faces, thin layers and actual width and height. After the batch, objects with profile strokes are checked for intersections between triangles without shared vertices.
- `crease` takes multiple anchors and `depth_m`, positive cutting in, negative raising. `pinch` controls gathering. `draw`, `clay`, `inflate`, `scrape`, `flatten`, `pinch`, `fill` and `layer` support optional `strength`, `height_m` and `spacing`. Single-point tools include `mask` with `value`, `grab` with `delta_m`, `smooth` with `iterations` and `strength` and `plane` with `normal`, `offset_m` and optional `hardness` and `strength`. Masks last only for this object's processing. Measure actual deformation.
- Output includes a new project and corresponding `.sculpt.json` with source and action digests, changed vertices and maximum displacement. Image interpretation, retopology and baking remain separate. Optional upstream GUI operations and their additional dependencies are inactive in background mode.

## Check the shape

[view.json](view.json) supplies `objects`, `center_m`, target-to-camera `view`, `up`, `span_m` and `pixels`. Inspect `front.png`, `left.png`, `right.png` and `oblique.png`. The first three use the same camera with frontal and opposing grazing lights. The fourth changes viewpoint. `clay.json` records rendering and framing only.

In [sections.json](sections.json) each ID addresses one mesh. Supply outward unit `normal`, transverse `across` and at least three separate `centers_m`. For curved paths override `center_m`, `normal`, `across` and local limits at each station. `span_m` must include both stable banks. `reach_m` must encompass relief and exclude other layers. `height_m` is an ordered signed interval, negative for recess, positive for ridge, never crossing zero. `width_m` bounds full width at half height. `samples` is odd, default 129. Resolve the narrowest mark and limit `max_offset_m` to exclude nearby grooves. For curved surfaces align an uncut `reference_object` on the high model or use shorter sections. For holes, overhangs and multiple layers use multi-view outlines and explicit 3D dimensions.

For GLB readback use an empty scene and append the GLB path. Preserve object names and world coordinates.

```powershell
& $b -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$Carve/scripts/check_relief.py" -- "$d/retained.json" "$d/glb-check.json" "$d/asset.glb"
```
