"""
Headless Blender Geometry, Material & Render QA Probe.
Inspired by capybala-bpy-skill (§10 V3 Floor & §13.9 Geometry Audit) and dream-loop.

Run inside Blender:
  blender --background scene.blend --python scripts/geometry_qa_probe.py -- --out qa_report.json
"""

import json
import math
import os
import sys
import bpy
from mathutils import Vector


def parse_arg(flag: str, default: str = "") -> str:
    argv = sys.argv
    if "--" in argv:
        extra = argv[argv.index("--") + 1:]
        for i, tok in enumerate(extra):
            if tok == flag and i + 1 < len(extra):
                return extra[i + 1]
    return default


def world_bbox(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    return {
        "min": [round(min(xs), 3), round(min(ys), 3), round(min(zs), 3)],
        "max": [round(max(xs), 3), round(max(ys), 3), round(max(zs), 3)],
        "size": [round(max(xs) - min(xs), 3), round(max(ys) - min(ys), 3), round(max(zs) - min(zs), 3)],
    }


def inspect_material(mat):
    issues = []
    info = {"name": mat.name, "uses_nodes": mat.use_nodes, "has_image_tex": False, "roughness_driven": False}
    if not mat.use_nodes or not mat.node_tree:
        issues.append("Material does not use shader nodes")
        return info, issues

    nodes = mat.node_tree.nodes
    img_nodes = [n for n in nodes if n.type == 'TEX_IMAGE' and n.image is not None]
    info["has_image_tex"] = len(img_nodes) > 0

    bsdfs = [n for n in nodes if n.type == 'BSDF_PRINCIPLED']
    for b in bsdfs:
        r_sock = b.inputs.get("Roughness")
        if r_sock:
            if r_sock.is_linked:
                info["roughness_driven"] = True
            else:
                rval = float(r_sock.default_value)
                if 0.15 <= rval <= 0.75:
                    issues.append(
                        f"Plastic-risk flat Roughness={rval:.2f} (unlinked). "
                        f"Connect a PBR Roughness map or Noise+ColorRamp variation."
                    )
        n_sock = b.inputs.get("Normal")
        if n_sock and not n_sock.is_linked:
            issues.append("Normal/Bump input unlinked (surface may look flat/CG).")
    return info, issues


def run_qa():
    scene = bpy.context.scene
    report = {
        "blend_file": bpy.data.filepath or "<unsaved>",
        "render": {
            "engine": scene.render.engine,
            "resolution": [scene.render.resolution_x, scene.render.resolution_y],
            "view_transform": scene.view_settings.view_transform,
            "look": scene.view_settings.look,
            "exposure": round(float(scene.view_settings.exposure), 3),
            "cycles_samples": getattr(scene.cycles, "samples", None),
            "use_denoising": getattr(scene.cycles, "use_denoising", None),
        },
        "counts": {
            "meshes": 0,
            "total_tris": 0,
            "lights": 0,
            "cameras": 0,
            "materials": len(bpy.data.materials),
            "images": len(bpy.data.images),
        },
        "warnings": [],
        "plastic_material_risks": [],
        "non_unit_scale_objects": [],
        "floating_candidates": [],
        "objects": [],
    }

    # 1. Render & Color Management Gate
    if scene.render.engine != 'CYCLES':
        report["warnings"].append(f"Render engine is {scene.render.engine}; recommend CYCLES for photorealism.")
    if scene.view_settings.view_transform not in ('AgX', 'Filmic'):
        report["warnings"].append(
            f"View transform is '{scene.view_settings.view_transform}'; switch to 'AgX' to prevent highlight clipping."
        )

    # 2. World / Lighting Gate
    lights = [o for o in scene.objects if o.type == 'LIGHT']
    cams = [o for o in scene.objects if o.type == 'CAMERA']
    report["counts"]["lights"] = len(lights)
    report["counts"]["cameras"] = len(cams)

    has_hdri = False
    if scene.world and scene.world.use_nodes and scene.world.node_tree:
        has_hdri = any(n.type == 'TEX_ENVIRONMENT' and n.image is not None for n in scene.world.node_tree.nodes)
    report["render"]["has_hdri"] = has_hdri
    if not has_hdri and len(lights) < 2:
        report["warnings"].append("No HDRI and fewer than 2 lights; scene lighting may appear flat.")

    # 3. Mesh Geometry & Scale Gate
    mesh_objs = [o for o in scene.objects if o.type == 'MESH' and not o.hide_render]
    report["counts"]["meshes"] = len(mesh_objs)

    ground_z_candidates = []
    for o in mesh_objs:
        bb = world_bbox(o)
        tris = sum(max(0, len(p.vertices) - 2) for p in o.data.polygons) if o.data else 0
        report["counts"]["total_tris"] += tris
        report["objects"].append({
            "name": o.name,
            "tris": tris,
            "scale": [round(s, 3) for s in o.scale],
            "bbox": bb,
        })
        if bb["size"][0] > 20.0 and bb["size"][1] > 20.0:
            ground_z_candidates.append(bb["max"][2])

        # Check non-uniform/unapplied scale (can break bevels, normals & procedural textures)
        if any(abs(s - 1.0) > 0.05 for s in o.scale):
            report["non_unit_scale_objects"].append({"name": o.name, "scale": [round(s, 3) for s in o.scale]})

    ref_floor_z = min(ground_z_candidates) if ground_z_candidates else 0.0
    for item in report["objects"]:
        min_z = item["bbox"]["min"][2]
        size_z = item["bbox"]["size"][2]
        if size_z > 0.05 and 0.15 < (min_z - ref_floor_z) < 8.0:
            # Flag medium-height detached items as floating candidates for human/critic verification
            report["floating_candidates"].append({
                "name": item["name"],
                "min_z": min_z,
                "gap_above_floor": round(min_z - ref_floor_z, 3),
            })

    # 4. Material Plasticity Audit
    for mat in bpy.data.materials:
        if mat.users == 0:
            continue
        info, issues = inspect_material(mat)
        if issues:
            report["plastic_material_risks"].append({"material": mat.name, "issues": issues})

    if report["counts"]["images"] == 0:
        report["warnings"].append(
            "ZERO external image textures loaded! Scene is 100% procedural — high risk of plastic/CG look. "
            "Use scripts/polyhaven_fetch.py or ImageGen textures."
        )

    # Summary Score Heuristic (Non-Visual Floor)
    floor_pass = (
        scene.render.engine == 'CYCLES'
        and scene.view_settings.view_transform in ('AgX', 'Filmic')
        and report["counts"]["cameras"] >= 1
        and len(report["plastic_material_risks"]) == 0
    )
    report["v3_floor_pass"] = floor_pass

    out_path = parse_arg("--out", "qa_report.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print(f"[QA] Report written -> {out_path}")
    print(f"[QA] Engine={report['render']['engine']} | View={report['render']['view_transform']} | "
          f"Meshes={report['counts']['meshes']} | Tris={report['counts']['total_tris']:,} | Images={report['counts']['images']}")
    print(f"[QA] Warnings={len(report['warnings'])} | PlasticRisks={len(report['plastic_material_risks'])} | "
          f"NonUnitScale={len(report['non_unit_scale_objects'])} | FloatingCandidates={len(report['floating_candidates'])}")
    for w in report["warnings"]:
        print(f"  [WARN] {w}")


if __name__ == "__main__":
    run_qa()
