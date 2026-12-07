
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
    ("OpenMP Loop interchange (4 threads)", "vina_openmp", 4),
    ("OpenMP Loop interchange (8 threads)", "vina_openmp", 8),
]

METRICS = {
    "runtime_ms": "GRID_LOOP_RUNTIME_MS",
    "cpu_time_ms": "GRID_CPU_TIME_MS",
    "average_cores": "GRID_AVERAGE_CORES",
}


def benchmark(executable, threads, space):
    command = [
        f"{BUILD_DIR}/{executable}",
        "--receptor", f"{INPUT_DIR}/receptor.pdbqt",
        "--ligand", f"{INPUT_DIR}/1iep_ligand.pdbqt",
        "--seed", "125",
        "--exhaustiveness", "32",
        "--spacing", str(space),
        "--config", f"{INPUT_DIR}/receptor.box.txt",
        "--cpu", str(CPU),
    ]

    env = os.environ.copy()
    env["GRID_ONLY"] = "1"
    env["OMP_NUM_THREADS"] = str(threads)
    env["OMP_DYNAMIC"] = "FALSE"

    process = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=env,
        check=True,
    )

    measurements = {}

    for name, output_label in METRICS.items():
        match = re.search(
            rf"{output_label}:\s*([\d.eE+-]+)",
            process.stdout,
        )

        if not match:
            raise RuntimeError(
                f"No {output_label} found for {executable}\n"
                f"{process.stdout}"
            )

        measurements[name] = float(match.group(1))

    return measurements


def main():
    for space in SPACING:
        print(f"\nSpacing: {space}")

        results = {
            name: []
            for name, _, _ in CONFIGURATIONS
        }

        # Benchmark runs
        for i in range(NUM_RUNS):
            print(f"\n--- Iteration {i + 1}/{NUM_RUNS} ---")

            # Randomize execution order to reduce thermal bias
            configurations = CONFIGURATIONS.copy()
            random.shuffle(configurations)

            for name, executable, threads in configurations:
                measurement = benchmark(
                    executable, threads, space
                )

                results[name].append(measurement)

                print(
                    f"{name:<40}"
                    f"Runtime: {measurement['runtime_ms']:>10.3f} ms  "
                    f"CPU: {measurement['cpu_time_ms']:>10.3f} ms  "
                    f"Cores: {measurement['average_cores']:>6.3f}"
                )

        baseline = statistics.mean(
            r["runtime_ms"] for r in results["Baseline"]
        )

        # Print statistics for each metric
        for metric, title in [
            ("runtime_ms", "WALL-CLOCK RUNTIME (ms)"),
            ("cpu_time_ms", "CPU TIME (ms)"),
            ("average_cores", "AVERAGE UTILIZED CORES"),
        ]:
            print("\n" + "=" * 120)
            print(title)
            print("=" * 120)

            header = (
                f"{'Configuration':<40}"
                f"{'Mean':>12}"
                f"{'Median':>12}"
                f"{'Std Dev':>12}"
                f"{'Min':>12}"
                f"{'Max':>12}"
            )

            if metric == "runtime_ms":
                header += f"{'Speedup':>10}"

            print(header)

            for name, measurements in results.items():
                values = [
                    r[metric] for r in measurements
                ]

                mean = statistics.mean(values)
                median = statistics.median(values)
                std = (
                    statistics.stdev(values)
                    if len(values) > 1 else 0
                )

                row = (
                    f"{name:<40}"
                    f"{mean:>12.3f}"
                    f"{median:>12.3f}"
                    f"{std:>12.3f}"
                    f"{min(values):>12.3f}"
                    f"{max(values):>12.3f}"
                )

                if metric == "runtime_ms":
                    speedup = baseline / mean
                    row += f"{speedup:>9.2f}x"

                print(row)

        # Save individual measurements
        filename = f"benchmark_results_space{space}.csv"

        with open(filename, "w", newline="") as file:
            writer = csv.writer(file)

            writer.writerow([
                "configuration",
                "threads",
                "spacing",
                "run",
                "runtime_ms",
                "cpu_time_ms",
                "average_cores",
            ])

            for name, _, threads in CONFIGURATIONS:
                for i, measurement in enumerate(results[name]):
                    writer.writerow([
                        name,
                        threads,
                        space,
                        i + 1,
                        measurement["runtime_ms"],
                        measurement["cpu_time_ms"],
                        measurement["average_cores"],
                        ])

        print(f"\nResults saved to {filename}")


if __name__ == "__main__":
    main()
