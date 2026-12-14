"""Run the whole pipeline in order."""
import runpy
from pathlib import Path

for step in ["generate_data", "build_db", "quality_engine", "clean", "evaluate", "privacy", "build_docs", "dashboard"]:
    print(f"\n=== {step} ===")
    runpy.run_path(str(Path(__file__).parent / f"{step}.py"), run_name="__main__")
