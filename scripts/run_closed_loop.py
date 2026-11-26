#!/usr/bin/env python3
"""
Closed-Loop Blender Runner:
  1. Executes a headless Blender scene build/render script (Tier 1)
  2. Runs automated geometry_qa_probe.py on the saved .blend
  3. Generates a Dream-Loop fresh-context Judge Critic prompt package in .dream-loop/round_XX/

Usage:
  python scripts/run_closed_loop.py --blend path/to/scene.blend --render path/to/render.png --target .dream-loop/target.png --round 1
  python scripts/run_closed_loop.py --script path/to/build.py --blend path/to/scene.blend --render path/to/render.png --round 1
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_BLENDER = os.environ.get(
    "BLENDER_EXE",
    r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe",
)

JUDGE_PROMPT_TEMPLATE = """You are an independent, fresh-context 3D Visual Critic judging Round {round_num}.
Compare the LATEST RENDER ({render_path}) against the TARGET IMAGE ({target_path}).
Also review the automated Blender Geometry/Material QA Probe summary below:
```json
{qa_summary}
```

Score strictly along the Dream-Loop 0-10 rubric:
- **Composition (0-3):** Camera angle, focal length, framing, scale & placement of every major element.
- **Lighting (0-3):** Color palette, exposure, shadow softness/direction, reflections, atmosphere, warm/cool contrast.
- **Materials (0-3):** Surface realism, PBR roughness variation, normal/displacement micro-detail, translucency. Penalize heavily for ANY blocky, plasticky, overly smooth, or fake-looking asset!
- **Details (0-1):** Fine details, seams, bevels, foreground scale anchors.

Rules:
1. Output fractional scores per category and a **Total Score / 10**.
2. Do NOT give vague feedback like "the trees look fake". Name the exact visual flaw AND the concrete architectural/asset fix (e.g., "replace icosphere foliage with real Poly Haven / Tripo H3.1 tree .glb + Translucent BSDF").
3. If the scene needs a full asset-pipeline or lighting redesign rather than minor parameter tweaks, state **ARCHITECTURAL RESET REQUIRED**.
4. Exit criterion: **Total Score >= 8.0**.
"""


def find_blender(explicit: str) -> str:
    if explicit and Path(explicit).exists():
        return explicit
    for cand in [
        DEFAULT_BLENDER,
        r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 5.0\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 4.4\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 4.3\blender.exe",
        shutil.which("blender") or "",
    ]:
        if cand and Path(cand).exists():
            return cand
    raise FileNotFoundError("Could not find blender.exe. Set BLENDER_EXE or pass --blender.")


def main():
    p = argparse.ArgumentParser(description="Run Dream-Loop + QA Probe round for Blender")
    p.add_argument("--blender", default="", help="Path to blender.exe")
    p.add_argument("--script", default="", help="Optional Blender build/render .py script to execute first")
    p.add_argument("--blend", required=True, help="Path to .blend file to audit")
    p.add_argument("--render", required=True, help="Path to rendered image for visual critic")
    p.add_argument("--target", default=".dream-loop/target.png", help="Path to target reference image")
    p.add_argument("--round", type=int, default=1, help="Iteration round number")
    p.add_argument("--workdir", default=".dream-loop", help="Working directory for round artifacts")
    args = p.parse_args()

    blender_exe = find_blender(args.blender)
    repo_root = Path(__file__).resolve().parent.parent
    qa_script = repo_root / "scripts" / "geometry_qa_probe.py"

    round_dir = Path(args.workdir) / f"round_{args.round:02d}"
    round_dir.mkdir(parents=True, exist_ok=True)

    if args.script:
        print(f"[STEP 1] Running headless Blender build script: {args.script}")
        subprocess.run([blender_exe, "--background", "--python", args.script], check=True)

    qa_json = round_dir / "qa_report.json"
    print(f"[STEP 2] Running Geometry/Material QA Probe on: {args.blend}")
    subprocess.run(
        [blender_exe, "--background", args.blend, "--python", str(qa_script), "--", "--out", str(qa_json)],
        check=True,
    )

    qa_data = json.loads(qa_json.read_text(encoding="utf-8"))
    compact_qa = {
        "render": qa_data["render"],
        "counts": qa_data["counts"],
        "v3_floor_pass": qa_data["v3_floor_pass"],
        "warnings": qa_data["warnings"],
        "plastic_material_risks": qa_data["plastic_material_risks"][:8],
        "non_unit_scale_count": len(qa_data["non_unit_scale_objects"]),
        "floating_candidates_count": len(qa_data["floating_candidates"]),
    }

    prompt_file = round_dir / "critic_prompt.md"
    prompt_file.write_text(
        JUDGE_PROMPT_TEMPLATE.format(
            round_num=args.round,
            render_path=Path(args.render).resolve(),
            target_path=Path(args.target).resolve(),
            qa_summary=json.dumps(compact_qa, indent=2, ensure_ascii=False),
        ),
        encoding="utf-8",
    )
    print(f"[STEP 3] Fresh-Context Critic Prompt Pack ready -> {prompt_file}")


if __name__ == "__main__":
    main()
