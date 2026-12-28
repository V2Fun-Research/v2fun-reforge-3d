# Material provenance and usage

## Separate source assets from tools

The [CC0 texture catalog](../assets/cc0/index.html) uses the publisher's IDs. Each JPEG retains the original channel bytes from a 1K-JPG archive listed in the [ambientCG download index](https://docs.ambientcg.com/api/v2/downloads_csv/). This collection excludes the publisher's interface, site text, example projects and scripts.

- The [publisher's statement](https://docs.ambientcg.com/license/) identifies downloaded assets as [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), including copying, adaptation and redistribution for commercial uses. See the [local text](../assets/cc0/CC0-1.0.txt). Review logos, likenesses, trademarks and other rights separately.
- The [file manifest](../assets/cc0/licenses.csv) records publisher, asset ID, official page, download and license links, archive and individual SHA-256 values, channel and dimensions. Hashes identify changes. The publisher's statement establishes the license record. Exclude files with incomplete provenance.
- The [500 substrate recipes](../assets/Material-Library.html) and [512 procedural details](../assets/Surface-Library.html) are project tools computed on demand from recipes and code. They do not contribute to the downloaded asset count. Never label presets, code, generated output or user artwork and models as ambientCG CC0. The [Three.js license](../assets/THREE-LICENSE.txt) covers the corresponding viewer code only.
- Keep project references within their authorized scope. Exclude customer references, bundled V2Fun textures, unknown sources and runtime caches from the library. When only licensed source textures are allowed, use verified CC0 files and record authored or baked channels separately.

## Missing maps and catalog updates

Open the [offline entry point](../assets/cc0/%E6%9D%90%E8%B4%A8%E5%9B%BE%E9%89%B4.html) for the current release. Use the full texture check to decode images and verify dimensions. Failed reads retry. A repeated failure temporarily hides the entire set and displays its path. Recheck after complete extraction. Compare the disk manifest first if browser restrictions or a stale tab may be responsible. The catalog leaves user files intact. Unlisted optional channels are allowed to be absent.

Run `verify` before production. Filtered listings validate matching sets and skip incomplete or damaged ones. Never substitute a renamed file. Exclude whole sets with missing files, decode failures, mismatched digests or uncertain provenance. Add only verified official CC0 assets. Verify archive and file records, resolution and channels. Choose by direction, detail scale, roughness, dimensions and similarity to existing materials. Keep channels together. Update `catalog.js`, `catalog.sha256`, `licenses.csv` and both entry page versions together. Recheck all channels and browsing and selection in the installed and extracted copies.

## Select and verify

Run from `modules/materials` with Python 3.10+ and set `$R` to the project directory. Inspection is local and read-only. `list` verifies matching sets. `show`, `copy` and `record` recompute each selected digest. `verify` checks all assets, license text, index and unregistered files. Isolate and investigate failures.

```powershell
python -B scripts/cc0_library.py list Leather --kind pbr
python -B scripts/cc0_library.py list --kind effect
python -B scripts/cc0_library.py show Metal007
python -B scripts/cc0_library.py copy Wood005 "$R/inputs/Wood005"
python -B scripts/cc0_library.py verify
```

Determine material, coating, grain direction, pattern spacing and wear location from artwork and geometry. Filter previews by channel. A `pbr` set includes at least Color, NormalGL and Roughness at matching dimensions. An `effect` is a local overlay, mask, stain or single-channel reference only. The 1K label indicates image resolution. Map aspect ratios according to measurements.

| Channel | Binding and limits |
| --- | --- |
| Color | sRGB. Calibrate clean patches first and layer to match artwork. Exclude illumination and shadows. |
| NormalGL | Non-color tangent-space +Y. Recalculate tangents after fixing UV direction and inspect relief polarity. |
| Roughness, Metalness | Linear non-color data. If metalness is absent, use a constant based on the outermost finish. Color brightness cannot determine metalness. |
| Opacity | Confirm cutouts, coverage and layer order before binding alpha. |
| Displacement, AmbientOcclusion | Preserve the sources. Calibrate displacement separately in physical units. Use measured assembly AO for the model. |

## Overlay detail by region

With `fit_surface.py` preserve each reviewed `choice`, protected region and reference evidence. For licensed PBR detail add `cc0_id`, `cc0_reason` and `period_mm` to the region. Pass `--project "$R"` with `--apply`. For example, `"cc0_id":"Wood005","cc0_reason":"Longitudinal grain spacing matches the handle reference","period_mm":320`. Measure one rotated tile width in millimeters for this asset. Derive height from original pixel aspect.

This mode overlays value variation, roughness differences and tangent normals by region while retaining approved dominant color, metalness and object AO. Tune `base_variation` and `base_normal_gain`. Stop on a missing ID, failed verification or effect-only set. Never substitute silently. Use Blender to bind the full original material.

## Blender integration

Add this module's scripts directory to Python search paths in the project's `finish.py`. Use an approved ID. The helper returns a separate material and preserves original slots. For local use assign only to confirmed faces or merge nodes into layered shading. Avoid wholesale replacement of coated or mixed slots.

```python
from cc0_nodes import make_material

mat = make_material("Wood005", project_root, uv_name="UVMap",
                    repeats=(1.0, 1.0), metallic_if_absent=0.0, normal_strength=0.65)
```

`project_root` contains evidence. Maps are packed by default and logged to `evidence/cc0-usage.json`. Supply `metallic_if_absent` explicitly where needed. Displacement and AO remain disconnected. Rotate via UVs and recheck tangents. Bake multilayer results before GLB export and read back normals, metalness, roughness and AO.

Log manually imported assets and auxiliary masks by their actual IDs. Record only assets used. Keep the receipt with every project using these assets. `finalize.py` verifies and delivers existing receipts. Describe locations, changes, substituted channels and procedural work in `evidence/materials.md`. The manifest validates declared sources only.

```powershell
python -B scripts/cc0_library.py record "$R" Metal007 Wood005
python -B scripts/cc0_library.py check-receipt "$R"
```

## Admission criteria

Before adding assets check the direct publisher, ownership of the specific files and terms for adaptation and bundled redistribution. This offline collection accepts only listed ambientCG CC0 items. Review other authorized sources separately. Pin archives, digests and license text, refresh the catalog, manifest and checks and verify every channel. Exclude free-download-only, display-only, redistribution-restricted, unattributed or unverifiable material.
