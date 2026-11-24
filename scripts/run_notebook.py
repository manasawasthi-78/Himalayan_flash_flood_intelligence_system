"""Execute the experiment notebook and report whether it runs clean.

    python scripts/run_notebook.py
    python scripts/run_notebook.py --timeout 900

Executes in place with the project's virtual-env kernel and writes the executed
notebook (with outputs) back to the same path, so the deliverable is a notebook
that is demonstrably runnable.
"""
from __future__ import annotations

import argparse
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NB = ROOT / "notebooks" / "01_flood_risk_experiments.ipynb"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=int, default=900, help="per-cell timeout (s)")
    parser.add_argument("--path", default=str(NB))
    args = parser.parse_args()

    path = Path(args.path)
    if not path.exists():
        raise SystemExit(f"notebook not found: {path}")

    try:
        import nbformat
        from nbclient import NotebookClient
    except Exception as exc:                    # pragma: no cover
        raise SystemExit(
            f"Notebook execution requires nbformat+nbclient+ipykernel ({exc}).\n"
            "Install with: pip install nbformat nbclient ipykernel")

    nb = nbformat.read(path, as_version=4)
    client = NotebookClient(nb, timeout=args.timeout, kernel_name="python3",
                            resources={"metadata": {"path": str(ROOT)}},
                            allow_errors=False)

    t0 = time.time()
    print(f"[notebook] executing {path.name} ({len(nb.cells)} cells, cwd={ROOT})")
    try:
        with client.setup_kernel():
            for i, cell in enumerate(nb.cells):
                if cell.cell_type != "code":
                    continue
                client.execute_cell(cell, i)
                print(f"  cell {i:>2} ok")
    except Exception:
        traceback.print_exc()
        print("\n[notebook] FAILED — executed cells may still have outputs; "
              "written back for inspection")
        nbformat.write(nb, path)
        raise SystemExit(1)

    nbformat.write(nb, path)
    elapsed = time.time() - t0
    print(f"\n[notebook] PASS in {elapsed:.1f}s — executed notebook written to {path}")


if __name__ == "__main__":
    main()
