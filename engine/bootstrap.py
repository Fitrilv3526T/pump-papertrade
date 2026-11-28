"""One-shot bootstrap wrapper: daily model + hourly model + backtest panel.

Run:  python3 engine/bootstrap.py
"""
import os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))


def run(script):
    print(f"\n===== {script} =====", flush=True)
    t0 = time.time()
    r = subprocess.run([sys.executable, os.path.join(HERE, script)])
    if r.returncode != 0:
        sys.exit(f"bootstrap failed at {script}")
    print(f"===== {script} done in {time.time()-t0:.0f}s =====", flush=True)


if __name__ == "__main__":
    run("bootstrap_daily.py")
    run("bootstrap_hourly.py")
    run("seed_backtest.py")
    print("\nBootstrap complete. Run a tick now:  python3 engine/run_tick.py")
