#!/usr/bin/env python3
"""Extract and verify the fixed-commit assets used by gallery/.

The gallery is a static exhibition page inside the Lab GitHub Pages site. Its
bitmaps and figures come from three public repositories at fixed Git commits:

* pu-007/gaborsight-workspace  docs/branding (brand covers, Gabor plates)
* pu-007/gaborsight-science    docs/images   (scientific figures)
* pu-007/gaborsight-lab        docs/images   (synthetic Lab screenshots)

This script reads those files from Git objects (never from a mutable worktree),
writes the exact originals plus a small set of documented crops under
gallery/assets/, and records every SHA-256 in gallery/assets/manifest.json.

Run from the Lab repository root (Linux/WSL; Python 3 + Pillow):

    python3 -B scripts/gallery-assets.py
    python3 -B scripts/gallery-assets.py --check

When the branding branch is finalised, pass its new commit and the Workspace
checkout path; only the brand assets and manifest entries change:

    python3 -B scripts/gallery-assets.py \
        --workspace-repo ../gaborsight-workspace \
        --workspace-commit <40-hex-sha>
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path

DEFAULT_WORKSPACE_COMMIT = "fe5ce38ae3fc571dcd7c3940836025141f62fc70"
DEFAULT_SCIENCE_COMMIT = "17e22c55bc4c6c2b14a7e6e4c665f49654579ce3"
DEFAULT_LAB_COMMIT = "48de18a3a90efa7e776783b99bcbd5843ff641f4"

GALLERY_ASSETS = "gallery/assets"

# (output path, repo key, source path, role, title, notes)
ORIGINALS = [
    (
        "branding/gaborsight-science.png",
        "workspace",
        "docs/branding/social/gaborsight-science.png",
        "brand-cover",
        "GaborSight Science social preview",
        "Complete, uncropped 2:1 cover rendered from docs/branding/source/science.svg.",
    ),
    (
        "branding/gaborsight-lab.png",
        "workspace",
        "docs/branding/social/gaborsight-lab.png",
        "brand-cover",
        "GaborSight Lab social preview",
        "Complete, uncropped 2:1 cover rendered from docs/branding/source/lab.svg.",
    ),
    (
        "branding/gaborsight-workspace.png",
        "workspace",
        "docs/branding/social/gaborsight-workspace.png",
        "brand-cover",
        "GaborSight Workspace social preview",
        "Complete, uncropped 2:1 cover rendered from docs/branding/source/workspace.svg.",
    ),
    (
        "gabor/science-gabor-2cpd-0deg.png",
        "workspace",
        "docs/branding/source/assets/science-gabor-2cpd-0deg.png",
        "gabor-plate",
        "Science 0.6.0 Gabor plate: 2 cpd, 0 deg, phase 0 deg",
        "Real @stimulus.Gabor sampling (481x481, +/-1.6 deg, contrast 0.40), colour-mapped with 4x4 Bayer dithering; display plate, not a calibrated stimulus.",
    ),
    (
        "gabor/science-gabor-4cpd-90deg.png",
        "workspace",
        "docs/branding/source/assets/science-gabor-4cpd-90deg.png",
        "gabor-plate",
        "Science 0.6.0 Gabor plate: 4 cpd, 90 deg, phase 0 deg",
        "Real @stimulus.Gabor sampling (481x481, +/-1.6 deg, contrast 0.40), colour-mapped with 4x4 Bayer dithering; display plate, not a calibrated stimulus.",
    ),
    (
        "gabor/science-gabor-2p5cpd-30deg.png",
        "workspace",
        "docs/branding/source/assets/science-gabor-2p5cpd-30deg.png",
        "gabor-plate",
        "Science 0.6.0 Gabor plate: 2.5 cpd, 30 deg, phase 60 deg",
        "Real @stimulus.Gabor sampling (481x481, +/-1.6 deg, contrast 0.40), colour-mapped with 4x4 Bayer dithering; display plate, not a calibrated stimulus.",
    ),
    (
        "experiments/clear-contrast.webp",
        "science",
        "docs/images/contrast-pair.webp",
        "experiment-figure",
        "Science contrast-pair example: nominal contrast 0.64 and 0.25",
        "Actual output of Science examples/contrast_pair; illustration of the clear-contrast task, not a Lab UI screenshot.",
    ),
    (
        "figures/weibull-curves.svg",
        "science",
        "docs/images/weibull-curves.svg",
        "scientific-figure",
        "Weibull psychometric curves and equal-accuracy levels",
        "Vector figure rebuilt from examples/weibull_curves output; synthetic observer, not human data.",
    ),
    (
        "figures/csf-synthetic.svg",
        "science",
        "docs/images/csf-synthetic.svg",
        "scientific-figure",
        "Synthetic contrast sensitivity function across spatial frequencies",
        "Vector figure from examples/multi_frequency; explicitly synthetic teaching data, not human measurements.",
    ),
    (
        "figures/staircase-trajectory.svg",
        "science",
        "docs/images/staircase-trajectory.svg",
        "scientific-figure",
        "3-down/1-up staircase trajectory and threshold reporting contract",
        "Vector schematic built by validation/figures.py; illustrative, not a replay of a library run.",
    ),
    (
        "figures/staircase-robustness.svg",
        "science",
        "docs/images/staircase-robustness.svg",
        "scientific-figure",
        "Staircase robustness with a simulated Weibull observer",
        "Vector figure rebuilt from examples/staircase_robustness output (4 configs x 200 deterministic seeds); simulated observer, not human data.",
    ),
    (
        "figures/benchmark-scaling.svg",
        "science",
        "docs/images/benchmark-scaling.svg",
        "scientific-figure",
        "Render time scaling with local window size and target count",
        "Vector figure from recorded development-host benchmark JSONL; not a controlled cross-machine comparison or hard performance threshold.",
    ),
]

# (output path, repo key, source path, crop box (left, top, right, bottom),
#  format, quality, title, notes)
CROPS = [
    (
        "experiments/single-frame.webp",
        "lab",
        "docs/images/quality/single-1440x900-dpr1-stimulus.webp",
        (539, 270, 899, 630),
        "WEBP",
        92,
        "Lab single-target trial: focused crop of an actual rendered frame",
        "Crop of a synthetic-calibration Lab canvas capture; shows one interval's Gabor target, not a calibrated display.",
    ),
    (
        "experiments/triplet-preview.png",
        "lab",
        "docs/images/preview/swapped.webp",
        (276, 350, 1164, 690),
        "PNG",
        None,
        "Lab triplet lateral-masking preview: two interval cards",
        "Lossless crop of the existing Lab protocol preview (synthetic schematic; not calibrated, no timing or responses).",
    ),
    (
        "experiments/moving-frame.webp",
        "lab",
        "docs/images/quality/moving-1440x900-dpr1-stimulus.webp",
        (525, 268, 885, 628),
        "WEBP",
        92,
        "Lab moving-target trial: focused crop of an actual rendered frame",
        "Crop of a synthetic-calibration Lab canvas capture; three Gabor patches with the centre offset.",
    ),
    (
        "experiments/crowding-frame.webp",
        "lab",
        "docs/images/quality/crowding-1440x900-dpr1-stimulus.webp",
        (539, 270, 899, 630),
        "WEBP",
        92,
        "Lab crowding array: focused crop of an actual rendered frame",
        "Crop of a synthetic-calibration Lab canvas capture; 5x5 Tumbling E array used by crowding and direction protocols.",
    ),
    (
        "figures/lab-history-trend.webp",
        "lab",
        "docs/images/history/history-trend-1440.webp",
        (24, 150, 1416, 750),
        "WEBP",
        92,
        "Lab history centre: threshold trend for a comparable condition group",
        "Crop of an existing Lab history screenshot generated from synthetic local sessions; no human data.",
    ),
]


def git_root() -> Path:
    return Path(__file__).resolve().parents[1]


def repo_defaults(args: argparse.Namespace) -> dict[str, Path]:
    root = git_root()
    # Workspace layout: <workspace>/gaborsight-lab, <workspace>/.worktrees/<slug>,
    # <workspace>/gaborsight-science. A standalone Lab clone can still override
    # the sibling paths on the command line.
    if root.parent.name == ".worktrees":
        main = root.parents[1]
    else:
        main = root.parent
    # A Windows-created worktree exposes a .git gitfile whose path may not be
    # resolvable inside WSL; fall back to the main Lab checkout in that case.
    lab_repo = root
    if (
        root.parent.name == ".worktrees"
        and (main / "gaborsight-lab" / ".git").exists()
    ):
        lab_repo = main / "gaborsight-lab"
    if args.workspace_repo:
        workspace_repo = Path(args.workspace_repo).resolve()
    elif (main / "repositories.tsv").is_file():
        workspace_repo = main
    else:
        workspace_repo = main / "gaborsight-workspace"
    return {
        "lab": Path(args.lab_repo).resolve() if args.lab_repo else lab_repo,
        "science": Path(args.science_repo).resolve()
        if args.science_repo
        else main / "gaborsight-science",
        "workspace": workspace_repo,
    }


def git_show(repo: Path, commit: str, path: str) -> bytes:
    result = subprocess.run(
        ["git", "-C", str(repo), "show", f"{commit}:{path}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise SystemExit(
            f"git show failed for {repo} @ {commit}:{path}: {detail}"
        )
    return result.stdout


def image_meta(data: bytes) -> tuple[int, int, str]:
    from PIL import Image

    with Image.open(io.BytesIO(data)) as image:
        width, height = image.size
        fmt = (image.format or "").upper()
    mime = {
        "PNG": "image/png",
        "WEBP": "image/webp",
        "SVG": "image/svg+xml",
        "JPEG": "image/jpeg",
    }.get(fmt, "application/octet-stream")
    if data.lstrip()[:4] == b"<svg" or b"<svg" in data[:240]:
        mime = "image/svg+xml"
    return width, height, mime


def svg_meta(data: bytes) -> tuple[int, int, str]:
    import re

    head = data[:600].decode("utf-8", "replace")
    width = height = None
    view_box = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', head)
    if view_box:
        width = round(float(view_box.group(1)))
        height = round(float(view_box.group(2)))
    width_attr = re.search(r'\bwidth="([\d.]+)"', head)
    height_attr = re.search(r'\bheight="([\d.]+)"', head)
    if width_attr and height_attr:
        width = round(float(width_attr.group(1)))
        height = round(float(height_attr.group(1)))
    if width is None or height is None:
        raise SystemExit("Cannot determine SVG dimensions.")
    return width, height, "image/svg+xml"


def build_assets(args: argparse.Namespace) -> tuple[dict[str, bytes], dict]:
    from PIL import Image

    repos = repo_defaults(args)
    commits = {
        "workspace": args.workspace_commit,
        "science": args.science_commit,
        "lab": args.lab_commit,
    }
    repository_names = {
        "workspace": "pu-007/gaborsight-workspace",
        "science": "pu-007/gaborsight-science",
        "lab": "pu-007/gaborsight-lab",
    }
    outputs: dict[str, bytes] = {}
    assets: list[dict] = []

    for out_path, repo_key, source_path, role, title, notes in ORIGINALS:
        repo = repos[repo_key]
        commit = commits[repo_key]
        source = git_show(repo, commit, source_path)
        output = source
        if out_path.endswith(".svg"):
            width, height, mime = svg_meta(output)
        else:
            width, height, mime = image_meta(output)
        outputs[out_path] = output
        assets.append(
            {
                "path": out_path,
                "role": role,
                "title": title,
                "mime": mime,
                "width": width,
                "height": height,
                "bytes": len(output),
                "sha256": hashlib.sha256(output).hexdigest(),
                "source": {
                    "repository": repository_names[repo_key],
                    "commit": commit,
                    "path": source_path,
                    "sha256": hashlib.sha256(source).hexdigest(),
                },
                "derivation": {"kind": "copy"},
                "notes": notes,
            }
        )

    for (
        out_path,
        repo_key,
        source_path,
        box,
        fmt,
        quality,
        title,
        notes,
    ) in CROPS:
        repo = repos[repo_key]
        commit = commits[repo_key]
        source = git_show(repo, commit, source_path)
        with Image.open(io.BytesIO(source)) as image:
            rgb = image.convert("RGB")
            cropped = rgb.crop(box)
            buffer = io.BytesIO()
            if fmt == "WEBP":
                cropped.save(buffer, format="WEBP", quality=quality, method=6)
            else:
                cropped.save(buffer, format="PNG", optimize=True)
            output = buffer.getvalue()
            width, height = cropped.size
        mime = "image/webp" if fmt == "WEBP" else "image/png"
        outputs[out_path] = output
        derivation: dict = {
            "kind": "crop",
            "from": source_path,
            "box": list(box),
            "format": fmt.lower(),
        }
        if quality is not None:
            derivation["quality"] = quality
        assets.append(
            {
                "path": out_path,
                "role": "derived-crop",
                "title": title,
                "mime": mime,
                "width": width,
                "height": height,
                "bytes": len(output),
                "sha256": hashlib.sha256(output).hexdigest(),
                "source": {
                    "repository": repository_names[repo_key],
                    "commit": commit,
                    "path": source_path,
                    "sha256": hashlib.sha256(source).hexdigest(),
                },
                "derivation": derivation,
                "notes": notes,
            }
        )

    assets.sort(key=lambda entry: entry["path"])
    manifest = {
        "schema": "gaborsight-visual-gallery-assets-v1",
        "generator": "scripts/gallery-assets.py",
        "gallery": "gallery/",
        "fixed_commits": {
            "pu-007/gaborsight-workspace": commits["workspace"],
            "pu-007/gaborsight-science": commits["science"],
            "pu-007/gaborsight-lab": commits["lab"],
        },
        "license": {
            "pu-007/gaborsight-workspace": "MIT",
            "pu-007/gaborsight-science": "MIT",
            "pu-007/gaborsight-lab": "MIT",
            "fonts": "Branding covers embed Noto Sans/Serif/Mono glyphs rendered under SIL OFL 1.1; font files are not redistributed by this gallery.",
        },
        "notes": [
            "Originals are read from Git objects at the listed fixed commits, never from a mutable worktree.",
            "Derived crops record their exact pixel box and encoding; no resampling or colour edits are applied.",
            "All Lab screenshots and simulated figures use synthetic data only; they are not human clinical measurements.",
            "Gabor plates are colour-mapped display plates produced by Science @stimulus.Gabor, not calibrated screen stimuli.",
        ],
        "assets": assets,
    }
    manifest_bytes = (
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode("utf-8")
    outputs["manifest.json"] = manifest_bytes
    return outputs, manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace-repo", type=Path)
    parser.add_argument("--science-repo", type=Path)
    parser.add_argument("--lab-repo", type=Path)
    parser.add_argument("--workspace-commit", default=DEFAULT_WORKSPACE_COMMIT)
    parser.add_argument("--science-commit", default=DEFAULT_SCIENCE_COMMIT)
    parser.add_argument("--lab-commit", default=DEFAULT_LAB_COMMIT)
    parser.add_argument("--output", default=GALLERY_ASSETS)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify that gallery/assets matches the fixed commits without writing.",
    )
    args = parser.parse_args()

    root = git_root()
    out_root = (root / args.output).resolve()
    expected, manifest = build_assets(args)
    if args.check:
        problems: list[str] = []
        for relative, data in sorted(expected.items()):
            target = out_root / relative
            if not target.is_file():
                problems.append(f"missing {relative}")
                continue
            actual = target.read_bytes()
            if actual != data:
                problems.append(
                    f"mismatch {relative}: {hashlib.sha256(actual).hexdigest()} != {hashlib.sha256(data).hexdigest()}"
                )
        if out_root.is_dir():
            for target in sorted(out_root.rglob("*")):
                if target.is_file():
                    relative = target.relative_to(out_root).as_posix()
                    if relative not in expected:
                        problems.append(f"unexpected {relative}")
        if problems:
            for problem in problems:
                print(problem, file=sys.stderr)
            return 1
        total = sum(len(data) for relative, data in expected.items() if relative != "manifest.json")
        print(
            f"gallery assets ok: {len(manifest['assets'])} assets, {total} bytes"
        )
        return 0

    for relative, data in sorted(expected.items()):
        target = out_root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    total = sum(len(data) for relative, data in expected.items() if relative != "manifest.json")
    print(
        f"wrote {len(manifest['assets'])} assets ({total} bytes) and manifest to {out_root}",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
