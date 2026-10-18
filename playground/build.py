"""Copy the package and the examples next to the playground page, so the page runs the real code in Pyodide.

python playground/build.py            writes playground/site/ (index.html + py/ + examples/)
"""

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "playground" / "site"


def main() -> None:
    shutil.rmtree(SITE, ignore_errors=True)
    (SITE / "py" / "contractguard").mkdir(parents=True)
    files = []
    for f in sorted((ROOT / "src" / "contractguard").glob("*.py")):
        shutil.copy(f, SITE / "py" / "contractguard" / f.name)
        files.append(f"contractguard/{f.name}")
    (SITE / "examples").mkdir()
    for f in ["contracts/orders.yml", "contracts/orders_v1.3.0.yml", "data/orders_clean.csv", "data/orders_broken.csv"]:
        shutil.copy(ROOT / "examples" / f, SITE / "examples" / Path(f).name)
    (SITE / "manifest.json").write_text(json.dumps({"files": files}, indent=1))
    shutil.copy(ROOT / "playground" / "index.html", SITE / "index.html")
    print(f"built {SITE} ({len(files)} modules)")


if __name__ == "__main__":
    main()
