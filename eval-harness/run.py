from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from harness.runner import run_evaluation  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the support-ticket prompt evaluation harness.")
    parser.add_argument("--run-name", default=None, help="Name for this run. Defaults to a timestamp.")
    parser.add_argument("--trials", type=int, default=3, help="Independent trials per ticket (default: 3).")
    parser.add_argument("--workers", type=int, default=4, help="Concurrent requests (default: 4).")
    parser.add_argument("--models", default=None, help="Comma-separated model ids from the model config.")
    parser.add_argument("--models-config", default=None, help="Alternative model YAML, e.g. configs/models.groq.yaml.")
    parser.add_argument("--limit", type=int, default=None, help="Only run the first N tickets (debug).")
    parser.add_argument("--temperature", type=float, default=None, help="Override the configured temperature.")
    parser.add_argument("--judge-model", default=None, help="Override the judge model id.")
    parser.add_argument("--judge-provider", default=None, help="Override the judge provider (gemini or groq).")
    parser.add_argument("--no-judge", action="store_true", help="Run the rule-based grader only.")
    parser.add_argument("--validate-judge", action="store_true", help="Run the 25-answer judge calibration before scoring.")
    parser.add_argument("--no-cache", action="store_true", help="Ignore the judge calibration cache.")
    parser.add_argument("--mock", action="store_true", help="Use deterministic mock providers (smoke test only).")
    parser.add_argument("--resume", action="store_true", help="Continue an existing run directory.")
    parser.add_argument("--allow-self-judge", action="store_true", help="Allow the judge model to equal a candidate (not recommended).")
    parser.add_argument("--no-report", action="store_true", help="Do not write the Markdown report.")
    args = parser.parse_args()

    try:
        run_evaluation(args)
    except (RuntimeError, ValueError) as exc:
        print(f"\nERROR: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
