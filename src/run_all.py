"""Run the OULAD pipeline, optionally rebuilding in an isolated output tree."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from src.config import ROOT_DIR
from src.data_download import verify_oulad


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--verify", action="store_true", help="Use fresh outputs and compare with the workspace")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("Use at least one worker")
    env = dict(os.environ, OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    env.pop("OULAD_OUTPUT_ROOT", None)
    if args.verify:
        target = ROOT_DIR / ".cache" / datetime.now().strftime("replay-%Y%m%d-%H%M%S")
        target.mkdir(parents=True, exist_ok=False)
        env["OULAD_OUTPUT_ROOT"] = str(target)
    else:
        target = ROOT_DIR
    print("Output:", target, flush=True)
    start = time.monotonic()
    steps = {}
    def execute(module, *options):
        print("Running", module, *options, flush=True)
        t = time.monotonic()
        subprocess.run([sys.executable, "-B", "-u", "-X", "utf8", "-m", module, *options],
                       check=True, cwd=ROOT_DIR, env=env)
        steps[module] = round(time.monotonic() - t, 2)
    execute("src.data_download")
    sources = verify_oulad()
    for name in ("data_audit", "features", "clustering_analysis"):
        execute("src." + name)
    for name in ("train_eval", "ablation_lomo", "tuning"):
        execute("src." + name, "--workers", str(args.workers))
    for name in ("sensitivity_calibration", "fairness_study", "explainability", "plots",
                 "benchmark_report", "export_demo_data"):
        execute("src." + name)
    execute("unittest", "discover", "-s", "tests", "-v")
    if sources != verify_oulad():
        raise RuntimeError("Source files changed during the run")
    manifest = dict(inputs=sources, seconds=steps, workers=args.workers, python=sys.version)
    (target / "artifacts" / "run_manifest.json").write_text(json.dumps(manifest, indent=2), "utf8")
    execute("src.experiment_summary", *(["--verify"] if args.verify else []))
    print(f"Finished in {time.monotonic() - start:.1f} seconds")


if __name__ == "__main__":
    main()
