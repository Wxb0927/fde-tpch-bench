"""Render REAL command/file outputs into terminal-style PNGs for docs/screenshots/.

Usage: uv run python tools/make_screenshots.py
The text in each image is captured live (pytest run, file reads) — not typed by hand.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)

BG = (12, 16, 24)
FG = (220, 224, 230)
DIM = (120, 130, 145)
GREEN = (80, 200, 120)
YELLOW = (230, 200, 80)
CYAN = (80, 180, 220)


def _font(size: int = 15):
    for name in (
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/lucon.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ):
        if Path(name).exists():
            return ImageFont.truetype(name, size)
    return ImageFont.load_default()


def render_png(title: str, body_lines: list[str], path: Path, width: int = 980) -> None:
    font = _font(15)
    pad, line_h, title_h = 16, 22, 34
    # measure
    tmp = Image.new("RGB", (10, 10))
    td = ImageDraw.Draw(tmp)
    max_w = 0
    for ln in body_lines:
        bbox = td.textbbox((0, 0), ln, font=font)
        max_w = max(max_w, bbox[2] - bbox[0])
    w = max(width, max_w + pad * 2)
    h = title_h + pad + len(body_lines) * line_h + pad
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    # title bar
    d.rectangle([0, 0, w, title_h], fill=(30, 34, 44))
    d.ellipse([10, 11, 22, 23], fill=(255, 95, 86))
    d.ellipse([28, 11, 40, 23], fill=(255, 189, 46))
    d.ellipse([46, 11, 58, 23], fill=(39, 201, 63))
    d.text((70, 8), title, font=font, fill=DIM)
    # body
    y = title_h + pad
    for ln in body_lines:
        color = FG
        if ln.startswith("PASSED") or " passed" in ln or "0 failed" in ln or ln.startswith("PASS"):
            color = GREEN
        elif ln.startswith("FAIL") or " failed" in ln and "0 failed" not in ln:
            color = YELLOW
        elif ln.startswith("$") or ln.startswith("["):
            color = CYAN
        d.text((pad, y), ln, font=font, fill=color)
        y += line_h
    img.save(path)
    print(f"wrote {path.relative_to(ROOT)} ({w}x{h})")


def run(cmd: list[str]) -> str:
    env = {"PYTHONIOENCODING": "utf-8", "PATH": "/usr/bin:/bin", **__import__("os").environ}
    r = subprocess.run(
        cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        errors="replace", env=env,
    )
    return (r.stdout or "") + (r.stderr or "")


def main() -> int:
    # 1) pytest — real run now
    print("[1] running pytest …")
    out = run([sys.executable, "-m", "pytest", "-q", "--basetemp=.tmp/pytest"])
    lines = ["$ uv run pytest -q --basetemp=.tmp/pytest", ""] + out.strip().splitlines()[-6:]
    render_png("pytest — fde-tpch-bench", lines, OUT / "01_pytest.png")

    # 2) report §4.5 — real file content
    print("[2] report section 4.5 …")
    report = (ROOT / "report.md").read_text(encoding="utf-8").splitlines()
    start = next(i for i, l in enumerate(report) if "4.5" in l and l.startswith("###"))
    end = next(i for i, l in enumerate(report[start + 1 :], start + 1) if l.startswith("## 5"))
    body = report[start:end]
    # trim to keep image readable: header + table head + first/last few rows + summary
    keep: list[str] = []
    for l in body:
        if l.startswith("| q") and len(keep) > 8:
            continue
        keep.append(l)
        if len(keep) > 40:
            break
    summary = [l for l in body if l.startswith("- ")]
    keep = keep[:26] + ["…"] + summary[:3]
    render_png("report.md §4.5 — derived from results.csv", keep, OUT / "02_report_compare.png", width=1100)

    # 3) evidence.json — real file
    print("[3] evidence.json …")
    ev = json.loads((ROOT / "results" / "faults" / "evidence.json").read_text(encoding="utf-8"))
    lines = ["$ Get-Content results\\faults\\evidence.json", ""]
    for k, v in ev.items():
        mark = "PASS" if v.get("pass") else "FAIL"
        lines.append(f"{mark}  {k}")
    render_png("fault injection evidence — all scenarios", lines, OUT / "03_evidence.png")

    # 4) main.py --skip-run — real run now
    print("[4] main.py --skip-run …")
    out = run([sys.executable, "main.py", "--config", "config.yaml",
               "--csv", "results/results.csv", "--report-dir", "results", "--skip-run"])
    keep = []
    for l in out.splitlines():
        if l.startswith("[report]") or "合计 avg" in l or "中位数" in l or "4.5" in l:
            keep.append(l)
    lines = ["$ uv run python main.py --config config.yaml --skip-run", ""] + (keep[:8] or out.strip().splitlines()[:8])
    render_png("report regeneration from CSV (no re-run)", lines, OUT / "04_skip_run.png", width=1100)

    # 5) CSV head — real file
    print("[5] results.csv head …")
    csv_lines = (ROOT / "results" / "results.csv").read_text(encoding="utf-8").splitlines()
    lines = ["$ Get-Content results\\results.csv -TotalCount 5", ""]
    for l in csv_lines[:5]:
        lines.append(l[:110] + ("…" if len(l) > 110 else ""))
    lines.append(f"… total {len(csv_lines) - 1} data rows (22 q × 4 rounds × 2 targets)")
    render_png("results.csv — 11-column per-query trace", lines, OUT / "05_csv_head.png", width=1100)

    print(f"done -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
