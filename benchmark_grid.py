import subprocess
import statistics
import os
import re
import csv
import random

NUM_RUNS = 30
SPACING = [0.375, 0.125]
CPU = 8

BUILD_DIR = "./build/mac/release"
INPUT_DIR = "./inputs/input"

CONFIGURATIONS = [
    ("Baseline", "vina_baseline", 1),
    ("Loop interchange", "vina_optimized", 1),
    ("OpenMP (4 threads)", "vina_nonoptimized_openmp", 4),
    ("OpenMP (8 threads)", "vina_nonoptimized_openmp", 8),
    ("OpenMP Loop interchange(4 threads)", "vina_openmp", 4),
    ("OpenMP Loop interchange(8 threads)", "vina_openmp", 8),
]


def benchmark(executable, threads, space):
    command = [
        f"{BUILD_DIR}/{executable}",
        "--receptor", f"{INPUT_DIR}/receptor.pdbqt",
        "--ligand", f"{INPUT_DIR}/1iep_ligand.pdbqt",
        "--seed", "125",
        "--exhaustiveness", "32",
        "--spacing", f"{space}",
        "--config", f"{INPUT_DIR}/receptor.box.txt",
        "--cpu", str(CPU),
    ]

    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = str(threads)
    env["OMP_DYNAMIC"] = "FALSE"

    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        env=env,
    )

    try:
        for line in process.stdout:
            match = re.search(
                r"GRID_LOOP_RUNTIME_MS:\s*([\d.eE+-]+)",
                line
            )

            if match:
                return float(match.group(1))

        raise RuntimeError(
            f"No grid runtime found for {executable}"
        )

    finally:
        if process.poll() is None:
            process.terminate()

            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

        process.stdout.close()


def main():
    for space in SPACING:
        print(f"space: {space}")
        results = {
            name: [] for name, _, _ in CONFIGURATIONS
        }

        # Benchmark runs
        for i in range(NUM_RUNS):
            print(f"\n--- Iteration {i + 1}/{NUM_RUNS} ---")

            # Randomize execution order to reduce thermal bias
            configurations = CONFIGURATIONS.copy()
            random.shuffle(configurations)

            for name, executable, threads in configurations:
                elapsed = benchmark(executable, threads, space)
                results[name].append(elapsed)

                print(f"{name:<25} {elapsed:>10.3f} ms")

        baseline = statistics.mean(results["Baseline"])

        print("\n" + "=" * 95)
        print("BENCHMARK RESULTS")
        print("=" * 95)

        print(
            f"{'Configuration':<25}"
            f"{'Mean (ms)':>12}"
            f"{'Median':>12}"
            f"{'Std Dev':>12}"
            f"{'Min':>12}"
            f"{'Max':>12}"
            f"{'Speedup':>10}"
        )

        for name, values in results.items():
            mean = statistics.mean(values)
            median = statistics.median(values)
            std = statistics.stdev(values) if len(values) > 1 else 0
            speedup = baseline / mean

            print(
                f"{name:<25}"
                f"{mean:>12.3f}"
                f"{median:>12.3f}"
                f"{std:>12.3f}"
                f"{min(values):>12.3f}"
                f"{max(values):>12.3f}"
                f"{speedup:>9.2f}x"
            )

        # Save individual measurements
        with open(f"benchmark_results_space{space}.csv", "w", newline="") as file:
            writer = csv.writer(file)

            writer.writerow([
                "configuration",
                "threads",
                "spacing",
                "run",
                "runtime_ms"
            ])

            for name, _, threads in CONFIGURATIONS:
                for i, elapsed in enumerate(results[name]):
                    writer.writerow([
                        name,
                        threads,
                        space,
                        i + 1,
                        elapsed
                    ])

        print(f"\nResults saved to benchmark_results_space{space}.csv")


if __name__ == "__main__":
    main()