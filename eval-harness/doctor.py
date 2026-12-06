from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from harness.config import gemini_base_url, groq_base_url, load_models  # noqa: E402
from harness.dataset import composition, load_dataset  # noqa: E402


def _mask(value: str) -> str:
    if not value:
        return "missing"
    return f"present ({len(value)} chars)"


def check_gemini(verbose: bool = True) -> tuple[bool, set[str]]:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        print("- GEMINI_API_KEY: missing")
        return False, set()
    print(f"- GEMINI_API_KEY: {_mask(key)}")
    try:
        response = requests.get(
            f"{gemini_base_url()}/models",
            headers={"x-goog-api-key": key},
            timeout=30,
        )
    except requests.RequestException as exc:
        print(f"  connection failed: {exc}")
        return False, set()
    if response.status_code != 200:
        print(f"  key check failed: HTTP {response.status_code} {response.text[:300]}")
        return False, set()
    data = response.json()
    names = set()
    for model in data.get("models", []):
        name = model.get("name", "").removeprefix("models/")
        if name:
            names.add(name)
    tuned = sorted(n for n in names if n.startswith("gemini"))
    if verbose:
        print(f"  {len(tuned)} Gemini models visible")
        for name in tuned:
            if any(token in name for token in ["2.5", "2.0"]):
                print(f"    {name}")
    return True, names


def check_groq(verbose: bool = True) -> tuple[bool, set[str]]:
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        print("- GROQ_API_KEY: not configured (optional)")
        return False, set()
    print(f"- GROQ_API_KEY: {_mask(key)}")
    try:
        response = requests.get(
            f"{groq_base_url()}/models",
            headers={"Authorization": f"Bearer {key}"},
            timeout=30,
        )
    except requests.RequestException as exc:
        print(f"  connection failed: {exc}")
        return False, set()
    if response.status_code != 200:
        print(f"  key check failed: HTTP {response.status_code} {response.text[:300]}")
        return False, set()
    names = {m.get("id", "") for m in response.json().get("data", []) if m.get("id")}
    if verbose:
        print(f"  {len(names)} models visible")
        for name in sorted(names):
            if any(token in name for token in ["llama-3.3", "gpt-oss"]):
                print(f"    {name}")
    return True, names


def main() -> None:
    parser = argparse.ArgumentParser(description="Check keys, model IDs and the golden set before a run.")
    parser.add_argument("--models-config", default=None)
    args = parser.parse_args()

    print("Configuration")
    config_path = Path(args.models_config) if args.models_config else ROOT / "configs" / "models.yaml"
    if not config_path.is_absolute():
        config_path = ROOT / config_path
    models, judge = load_models(config_path)
    for model in models:
        print(f"  candidate: {model['id']} -> {model['provider']}/{model['model']}")
    print(f"  judge:     {judge['id']} -> {judge['provider']}/{judge['model']}")

    print("\nGolden set")
    rows = load_dataset()
    print(f"  {len(rows)} tickets {composition(rows)}")

    print("\nKeys")
    gemini_ok, gemini_names = check_gemini()
    groq_ok, groq_names = check_groq()

    print("\nModel availability")
    problems = []
    for model in models + [judge]:
        provider = model["provider"]
        name = model["model"]
        if provider == "gemini":
            ok = gemini_ok
            available = name in gemini_names
        elif provider == "groq":
            ok = groq_ok
            available = name in groq_names
        else:
            ok, available = True, True
        status = "OK" if ok and available else ("missing key" if not ok else "NOT VISIBLE")
        print(f"  {model['id']}: {status}")
        if ok and not available:
            problems.append(name)

    if problems:
        print("\nThe key works but these configured model IDs were not visible:")
        for name in problems:
            print(f"  - {name}")
        print("Update configs/models.yaml with an ID from the list above.")
    if not gemini_ok and not groq_ok:
        print("\nNo usable key found. Put GEMINI_API_KEY in eval-harness/.env.")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
