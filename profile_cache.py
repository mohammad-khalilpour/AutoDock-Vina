
import subprocess
import random
from pathlib import Path
from datetime import datetime

NUM_RUNS = 1
SPACINGS = [0.375, 0.125]

BUILD_DIR = Path("./build/mac/release")
INPUT_DIR = Path("./inputs/input")
TEMPLATE = Path("./cache_misses.tracetemplate")

OUTPUT_DIR = Path("./profiling/cache_misses")
CONFIGURATIONS = [
    ("baseline", "vina_baseline", 1),
    ("interchange", "vina_optimized", 1),
    ("openmp", "vina_nonoptimized_openmp", 8),
    ("combined", "vina_openmp", 8),
]

random.seed(125)

for spacing in SPACINGS:
    spacing_dir = OUTPUT_DIR / f"spacing_{spacing}"
    spacing_dir.mkdir(parents=True, exist_ok=True)

    for run in range(1, NUM_RUNS + 1):
        configurations = CONFIGURATIONS.copy()
        random.shuffle(configurations)

        for name, executable, threads in configurations:
            config_dir = spacing_dir / name
            config_dir.mkdir(parents=True, exist_ok=True)

            trace_path = config_dir / f"run_{run}.trace"
            toc_path = config_dir / f"run_{run}_toc.xml"
            log_path = config_dir / f"run_{run}.log"

            print(
                f"\nSpacing: {spacing} | "
                f"Configuration: {name} | "
                f"Threads: {threads} | "
                f"Run: {run}/{NUM_RUNS}",
                flush=True,
            )

            command = [
                "xcrun", "xctrace", "record",
                "--template", str(TEMPLATE.resolve()),
                "--output", str(trace_path.resolve()),
                "--env", "GRID_ONLY=1",
                "--env", f"OMP_NUM_THREADS={threads}",
                "--env", "OMP_DYNAMIC=FALSE",
                "--launch", "--",
                str((BUILD_DIR / executable).resolve()),
                "--receptor", str(INPUT_DIR / "receptor.pdbqt"),
                "--ligand", str(INPUT_DIR / "1iep_ligand.pdbqt"),
                "--seed", "125",
                "--exhaustiveness", "32",
                "--spacing", str(spacing),
                "--config", str(INPUT_DIR / "receptor.box.txt"),
                "--cpu", "8",
            ]

            result = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )

            log_path.write_text(result.stdout)
            print(result.stdout)

            result.check_returncode()

            subprocess.run(
                [
                    "xcrun", "xctrace", "export",
                    "--input", str(trace_path.resolve()),
                    "--toc",
                    "--output", str(toc_path.resolve()),
                ],
                check=True,
            )

print(f"\nAll profiling results saved to {OUTPUT_DIR}")
