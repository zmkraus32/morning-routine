"""Runs every browser test."""
import pathlib, subprocess, sys

here = pathlib.Path(__file__).resolve().parent
failed = []
for test in sorted(here.glob("test_*.py")):
    done = subprocess.run([sys.executable, str(test)], capture_output=True, text=True)
    print("pass" if done.returncode == 0 else "FAIL", test.stem)
    if done.returncode:
        failed.append(test.stem)
        print(done.stderr[-1500:])
sys.exit(1 if failed else 0)
