"""Bind a completed per-project review to the files shown in an offline gallery.

This is a local consistency receipt, not a digital signature. Only finalize.py
issues receipts. The gallery recomputes the bindings and never issues its own.
"""
import hashlib
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from structure_gate import judge, prior_scans


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    out = {}
    for name, value in pairs:
        require(name not in out, f"Duplicate JSON field: {name}")
        out[name] = value
    return out


def read(path, sums=None, key=None):
    raw = path.read_bytes()
    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    require(isinstance(data, dict), f"Expected an object in {path.name}")
    if sums is not None:
        sums[key] = hashlib.sha256(raw).hexdigest()
    return data


def sha(path):
    require(path.is_file() and path.stat().st_size, f"Missing or empty {path.name}")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def checked(root, name):
    path = root / name
    require(path.resolve() == path and path.is_relative_to(root), f"Unsafe project file: {path.name}")
    return path


def reference_chain(docs, hashes):
    """Match the nested locks produced by check_reference_pairs and check_repairs.bind."""
    previous = {}
    for stage, key in (("plan", "reference-plan"), ("shape", "reference-shape"), ("final", "reference-result")):
        row = docs[key]
        locks = row.get("locks")
        require(row.get("stage") == stage and row.get("passed") is True, f"Unapproved {key}")
        require(isinstance(locks, dict) and set(locks) == set(previous) | {stage}
                and all(locks[k] == value for k, value in previous.items())
                and isinstance(locks[stage], str) and re.fullmatch("[0-9a-f]{64}", locks[stage]),
                f"Broken review lock chain at {key}")
        if previous:
            predecessor = "plan" if stage == "shape" else "shape"
            require(row.get("previous_checked") is True and row.get("previous_lock") == previous[predecessor],
                    f"Missing predecessor binding at {key}")
        for field, value in hashes.items():
            if (field == "shape_sha256" and stage == "plan") or (field == "asset_sha256" and stage != "final"):
                continue
            require(row.get(field) == value, f"Stale {field} in {key}")
        previous = locks
    for field, value in hashes.items():
        require(str(docs["reference-pairs"].get(field, "")).lower() == value,
                f"Stale {field} in reference-pairs")


def snapshot(root):
    sums = {}
    inputs_path = checked(root, "evidence/inputs.json")
    inputs = read(inputs_path, sums, "evidence/inputs.json") if inputs_path.exists() else {}
    version = inputs.get("structure_review")
    if version is None:
        require(not any((root / "evidence" / f).exists() for f in ("structure-plan.json", "structure-v1")),
                "Missing structure_review=1 from an active project")
        return None
    require(type(version) is int and version == 1, "Unknown structure_review version")
    kind = inputs.get("reference_kind", "original-art")
    require(kind in ("original-art", "model-preview") and
            inputs.get("independent_art", kind == "original-art") is (kind == "original-art"),
            "Invalid reference type")
    paths = {}
    for key, allowed in (("art", ("original/art.png", "original/art.jpg")), ("mesh", ("source-models/mesh.glb",))):
        name = inputs.get(key)
        require(isinstance(name, str) and name and (root / name) in [root / p for p in allowed],
                f"Invalid project {key} path in inputs.json")
        paths[key] = checked(root, name).relative_to(root).as_posix()
    names = [paths["art"], paths["mesh"], "assembly/base.blend", "exports/asset.glb"]
    for name in ("evidence/finish-source.json", "assembly/finish.py", "evidence/structure-primary.json", "evidence/structure-secondary.json", "assembly/primary.blend", "assembly/secondary.blend", "evidence/repairs.json", "evidence/material-applied.json", "Color/basecolor.json"):
        if checked(root, name).exists():
            names.append(name)
    docs = {}
    for key in ("structure-plan", "structure-shape", "structure-final", "reference-pairs", "reference-plan",
                "reference-shape", "reference-result", "material-choice", "shape-review", "cc0-usage"):
        rel = f"evidence/{key}.json"
        path = checked(root, rel)
        if key in ("shape-review", "cc0-usage") and not path.exists():
            continue
        docs[key] = read(path, sums, rel)
    sums.update({name: sha(checked(root, name)) for name in names})
    import glb_budget
    if 'glb_budget' in inputs or any(checked(root,k).exists() for k in (glb_budget.DELIVERY,glb_budget.REPORT,glb_budget.ASTRA)):
        require(inputs.get('glb_budget',1) in (1,2), 'Unknown GLB delivery budget')
        sums.update(glb_budget.verify(root))
        log = 'evidence/glb-open.log'
        glb_budget.check_open(checked(root,log),sums[glb_budget.DELIVERY])
        sums[log] = sha(checked(root,log))
        val = 'evidence/delivery-validation.json'
        result = read(checked(root,val),sums,val)['summary']
        require(result['sha256']==sums[glb_budget.DELIVERY] and result['errors']==0 and
                not result['missingTangents'] and not result['missingNormals'],'Invalid delivery GLB validation')
        side = 'exports/asset.delivery.wire.json'
        if glb_budget.ASTRA in sums:
            require(checked(root,side).is_file(),'Missing evaluated loop evidence')
            require(read(checked(root,glb_budget.SOURCE_WIRE))['blend_sha256']==sha(checked(root,'exports/asset.blend')),
                    'Master Blender file changed after loop evaluation')
        if checked(root,side).is_file():
            record=read(checked(root,side),sums,side)
            require(record.get('sha256')==sums[glb_budget.DELIVERY] and
                    record.get('blend_sha256')==sha(checked(root,'exports/asset.blend')),'Stale delivery wire data')
    import ao_gate
    sums.update(ao_gate.verify(root,sums.get('exports/asset.glb')))
    import relief_gate
    sums.update(relief_gate.verify(root,sums.get('exports/asset.glb')))
    extra=("evidence/texture-lock.json","evidence/texture-review.json","source-models/confirmed-texture.glb")
    if any(checked(root,j).exists() for j in extra):
        require(all(checked(root,j).is_file() for j in extra),'Incomplete texture lock or review')
        lock=read(checked(root,extra[0]),sums,extra[0])
        review=read(checked(root,extra[1]),sums,extra[1])
        sums[extra[2]]=sha(checked(root,extra[2]))
        try:
            import detail_budget
            pair=review['geometry']
            require(lock['version']==review['version']==1 and review['lock_sha256']==sums[extra[0]]
                    and lock['base_sha256']==review['base_sha256']==sums['assembly/base.blend']
                    and review['passed'] is True and review['unchanged'] is True and not review['issues']
                    and pair['before']==lock['before'] and pair['before']['asset_sha256']==sums[extra[2]]
                    and pair['after']['asset_sha256']==review['model_sha256']==sums['exports/asset.glb']
                    and pair['before']['geometry_uv_sha256']==pair['after']['geometry_uv_sha256']
                    and not detail_budget.failed(lock['plan'],review['sampling'],sums['exports/asset.glb']),
                    'Stale texture revision or geometry changes')
        except (KeyError,TypeError,SystemExit) as exc:
            raise ValueError("Invalid texture-only evidence") from exc
    art, mesh = sums[paths["art"]], sums[paths["mesh"]]
    base, asset = sums["assembly/base.blend"], sums["exports/asset.glb"]
    require(art == inputs.get("art_sha256") and isinstance(inputs.get("mesh_info"), dict)
            and mesh == inputs["mesh_info"].get("sha256") and mesh != asset, "Review input mismatch")
    reference_chain(docs, dict(art_sha256=art, cloud_sha256=mesh, shape_sha256=base, asset_sha256=asset))
    plan = docs["structure-plan"]
    if 'closeup_review' in inputs:
        from structure_gate import closeup_policy
        try:closeup_policy(inputs,plan)
        except (SystemExit,TypeError,KeyError) as exc:raise ValueError('Invalid close-up review') from exc
    require(plan.get("kind") in ("plain", "layered", "articulated"), "Unknown structural plan")
    require(plan["kind"] == "plain" or "shape-review" in docs, "Missing shape-review for a complex model")
    finish=read(checked(root,'evidence/finish-source.json'))
    require(finish.get('status')=='complete' and finish.get('shape_sha256')==base and finish.get('asset_sha256')==asset
            and finish.get('script_sha256')==sums['assembly/finish.py'],'Stale finish source')
    if plan['kind']=='articulated':
        try:
            chain=prior_scans(root,plan,('primary','secondary'))
            require(all(docs['structure-'+phase].get('previous')==chain for phase in ('shape','final')),'Changed assembly stages')
        except (OSError,KeyError,SystemExit) as exc:
            raise ValueError('Invalid prior assembly evidence') from exc
    for study_file in plan.get('study',{}).get('images',[]):
        path=checked(root,study_file)
        require(path.is_relative_to(root/'evidence/study'), 'Study outside review folder')
        sums[path.relative_to(root).as_posix()]=sha(path)
    choices = docs["material-choice"].get("regions")
    require(isinstance(choices, dict) and choices and
            set(choices) == {row["id"] for row in docs["reference-pairs"]["regions"]},
            "Missing material choices for reviewed regions")
    for stage, model in (("shape", base), ("final", asset)):
        report = docs["structure-" + stage]
        require(report.get("stage") == stage and report.get("passed") is True and
                report.get("cloud_sha256") == mesh and report.get("measurements") and not report.get("failures") and
                report.get("model_sha256") == model and
                report.get("plan_sha256") == sums["evidence/structure-plan.json"],
                f"Stale or unapproved structure-{stage}")
        try:
            if stage=='final' and plan.get('detail_regions'):
                import detail_budget
                require(not detail_budget.failed(plan,report.get('detail_sampling',{}),model),'Insufficient local surface sampling')
            require(not judge(plan, report["measurements"]), f"Out-of-range structure-{stage}")
        except (KeyError, TypeError, SystemExit) as exc:
            raise ValueError(f"Invalid structure-{stage} evidence: {exc}") from exc
    return dict(version=1, provenance=inputs.get("provenance"), reference_kind=kind, sha256=sums,
                art_sha256=art, cloud_sha256=mesh, asset_sha256=asset)


def issue(root):
    """Called only after finalize.py has completed its full export checks."""
    root = Path(root).resolve()
    receipt = snapshot(root)
    if receipt is None:
        return None
    dest = checked(root, "evidence/release.json")
    with NamedTemporaryFile("w", encoding="utf-8", dir=dest.parent, delete=False) as tmp:
        json.dump(receipt, tmp, sort_keys=True, ensure_ascii=False, indent=2)
        tmp.write("\n")
    Path(tmp.name).replace(dest)
    return receipt


def verify(root):
    root = Path(root).resolve()
    receipt = read(checked(root, "evidence/release.json"))
    current = snapshot(root)
    require(current is not None and type(receipt.get("version")) is int and current == receipt,
            "Missing or stale release. Repeat the affected checks and finalize this project.")
    return current


def projects(path, entries):
    """Resolve project roots relative to the mapping file, never the gallery."""
    path = Path(path).resolve()
    mapping = read(path)
    ids = [str(entry["id"]) for entry in entries]
    result = []
    for entry, ident in zip(entries, ids):
        key = ident if ids.count(ident) == 1 and ident in mapping else f"{entry.get('category') or '未分类'}/{ident}"
        value = mapping.pop(key, None)
        require(isinstance(value, str) and value.strip(), f"Missing or ambiguous --projects key: {key}")
        root = (path.parent / value).resolve()
        require(root.is_dir() and root not in result, f"Missing or repeated project for {key}")
        result.append(root)
    require(not mapping, "Unused --projects keys: " + ", ".join(mapping))
    return result


def exhibit(root, entry, art, stages):
    """Check exactly the files packed, not a user-supplied manifest status."""
    receipt = verify(root)
    ident = str(entry["id"])
    require(entry.get("reference_kind", "original-art") == receipt["reference_kind"]
            and entry.get("provenance", receipt["provenance"]) == receipt["provenance"],
            f"{ident}: wrong reference metadata")
    require(art and sha(art) == receipt["art_sha256"], f"{ident}: different reference image")
    for key, field in (("v2fun", "cloud_sha256"), ("full", "asset_sha256")):
        require(stages.get(key, {}).get("sha256") == receipt[field], f"{ident}: missing or stale {key} GLB")
    import glb_budget
    if glb_budget.DELIVERY in receipt['sha256'] and stages.get('astra',{}).get('sha256'):
        require(stages['astra']['sha256']==receipt['sha256'].get(glb_budget.ASTRA),
                f"{ident}: rerun finalize.py --astra with the exact Astra GLB displayed here")
    for key, stage in (entry.get("stages") or {}).items():
        if stage.get("glb") or "sha256" in stage:
            actual = stages[key].get("sha256")
            require(actual and stage.get("sha256", actual) == actual, f"{ident}: stale manifest for {key}")
    return receipt
