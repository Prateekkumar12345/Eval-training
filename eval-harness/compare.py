from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from harness.config import ROOT as PROJECT_ROOT  # noqa: E402
from harness.report import write_report  # noqa: E402

SLICES = ["normal", "edge", "decoy", "adversarial", "failure"]


def pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def latest_run() -> Path:
    runs = sorted(
        (p for p in (PROJECT_ROOT / "results").glob("run_*") if (p / "summary.json").exists()),
        key=lambda p: (p / "summary.json").stat().st_mtime,
    )
    if not runs:
        raise SystemExit("No completed runs found under results/. Run `python run.py` first.")
    return runs[-1]


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare models in a completed harness run.")
    parser.add_argument("--run", default=None, help="Run name or path. Defaults to the latest completed run.")
    parser.add_argument("--report", action="store_true", help="Regenerate the Markdown report.")
    parser.add_argument("--json", action="store_true", help="Print the machine-readable summary.")
    args = parser.parse_args()

    run_dir = (
        Path(args.run)
        if args.run and Path(args.run).exists()
        else PROJECT_ROOT / "results" / (args.run or latest_run().name)
    )
    summary_path = run_dir / "summary.json"
    if not summary_path.exists():
        raise SystemExit(f"No summary.json in {run_dir}")
    data = json.loads(summary_path.read_text(encoding="utf-8"))

    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return

    print(f"Run: {data['run_name']}")
    print(f"Mock smoke test: {data.get('mock', False)}")
    print("")
    print("Headline")
    for s in data["summaries"]:
        gate = data["gates"][s["model_id"]]
        print(
            f"  {s['model_label']}: {pct(s['trial_pass_rate'])} "
            f"[{pct(s['trial_ci_low'])}, {pct(s['trial_ci_high'])}] | "
            f"pass^3 {pct(s['pass3_rate'])} | gate {'PASS' if gate['all_passed'] else 'FAIL'}"
        )
    print("")
    print("By slice")
    header = "  slice".ljust(16) + "".join(s["model_id"][:22].ljust(24) for s in data["summaries"])
    print(header)
    for slice_name in SLICES:
        row = "  " + slice_name.ljust(14)
        for s in data["summaries"]:
            row += pct(s["by_slice"][slice_name]["pass_rate"]).ljust(24)
        print(row)
    print("")
    for comp in data.get("comparisons", []):
        print(f"Comparison: {comp['a_label']} vs {comp['b_label']}")
        print(
            f"  difference (A-B): {comp['difference_a_minus_b'] * 100:+.1f} points "
            f"[{comp['difference_ci_low'] * 100:+.1f}, {comp['difference_ci_high'] * 100:+.1f}]"
        )
        print(
            f"  pass^3 fixed/broke/unchanged: {len(comp['fixed'])}/{len(comp['broke'])}/"
            f"{len(comp['unchanged_pass'])} passing, {len(comp['unchanged_fail'])} failing"
        )
        print(f"  McNemar p={comp['mcnemar_p']:.4f}")
    print("")
    print("Failure taxonomy")
    for s in data["summaries"]:
        print(f"  {s['model_label']}: {s['failure_taxonomy'] or 'none'}")
    print("")
    print(f"Recommendation: {data['recommendation']['reason']}")

    if args.report:
        path = write_report(data, run_dir)
        print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
