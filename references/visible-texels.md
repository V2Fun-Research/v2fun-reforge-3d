# Measure visible texture density

Use with [close-up checks](closeups.md) and [surface readback](relief-review.md) for blur, uniform roughness, blocky wear or scale drift. Separate clay diagnostics, intended close-ups and extreme magnification.

## Find the actual bottleneck

1. Fix camera, zoom, lighting and output size across artwork, V2Fun, prior and candidate versions. Inspect silhouette, major folds, metal turns and deep recesses in grazing light with materials disabled. Resolve flat clay through shape and stress first.
2. Measure native color, roughness, normal and AO coverage on frontmost visible parts and individual slots. Whole-frame medians may hide a thin undersampled edge. When density is adequate compare low, medium and high frequency content, direction, occlusion, roughness response and normal slopes against matching [material sources](material-choice.md).
3. For adequate nominal density inspect source resolution and period, available image signal, kernels, normal direction, UV stretch, drawing buffer and oblique filtering. Avoid sharpening, disabling mipmaps, adding indiscriminate noise or moving one camera.
4. Allocate more pixels to deficient visible parts at intended framing. Preserve location, physical scale, medians and loading logic. With fixed layout increase the affected atlas and rebake from original inputs. If repacking is approved allocate additional area locally. Recheck tangent space, margins, island continuity, near and far occlusion, maps, AO gains and independent roughness controls.
5. Document subpixel limits. For extreme close-ups that are actual delivery targets evaluate local high-resolution splits, additional maps or supported physical-scale tiling. Disclose size, compatibility and preview enhancements separately.

## Measure

Use Python, NumPy and Pillow. Read a static GLB and write a fresh output. Measure an approved UV and routing sample at planned dimensions before baking, then repeat on the export.

~~~powershell
python -B "$K/scripts/visible_texels.py" "$Model" "$CamerasJson" "$MeasurementJson"
~~~

Choose camera names freely and supply actual effective dimensions.

~~~json
{
  "studio": {
    "projection": "perspective", "eye": [0.48, 0.38, 1.8], "target": [0, 0.32, 0],
    "up": [0, 1, 0], "width_px": 1280, "height_px": 1024, "fov_y_deg": 26
  },
  "detail": {
    "projection": "orthographic", "eye": [0, 0.27, 1.2], "target": [0, 0.27, 0],
    "up": [0, 1, 0], "width_px": 1024, "height_px": 768, "height_m": 0.18, "grid": [61, 45]
  }
}
~~~

- Use glTF meters, Y up, mapping Blender coordinates to `(x,z,-y)`. For viewer normalization, rotation or scale supply viewer eye, target and up plus `model_to_viewer` as four rows of a 4×4 affine matrix. Use column vectors with translation in column four. Transpose reshaped Three.js column-major data. Apply the transform only once.
- Use actual vertical field of view for perspective and visible height for orthographic, multiplying width by height/width if needed. Derive effective projection after cropping or zoom. Handle lens shift, distortion, composite views, alpha, animation, skinning and undecoded compressed meshes separately. Supported inputs include opaque triangles, embedded PNG/JPEG, standard indices, multiple UV sets and KHR_texture_transform.
- Default sampling is 37 × 29 cell centers. Use a local camera or odd grids up to 129 × 129 for narrow parts. Record misses and absent maps. Treat `no_hits`, `no_mapped_hits` and `n=0` as missing evidence. Distinguish namesakes by node and material index.
- The front triangle per ray supplies local pixel-to-texel derivatives with perspective correction. Report the weaker principal direction. `channels` and `parts` give frame and part counts, missing samples, quantiles and fraction below 1. Each channel uses its own dimensions and UVs. This estimates geometric capacity only.
- At median 0.75, the weak direction supplies about 0.75 texels per pixel. `to_one` estimates a uniform linear scale of about 1.33 to reach median 1, or 1.78 times the area. Fix degenerate UVs first. Check low quantiles, small parts and memory. Compare revisions at matched projection or physical scale rather than adjacent texels at different resolutions. Report camera, resolution, first-hit part and measured change.
