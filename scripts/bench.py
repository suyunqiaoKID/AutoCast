"""Offline single-process measurements. Excludes game, network and video."""
import sys
import tempfile
from pathlib import Path
from statistics import quantiles
from time import perf_counter_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.runtime import Runtime
from backend.app.commentary import describe


def main():
    processing, calls = [], []
    with tempfile.TemporaryDirectory() as directory:
        for i in range(5):
            rt = Runtime("mock", str(Path(directory)/"test.sqlite"), 0, 1)
            tick = 0
            while True:
                start = perf_counter_ns()
                if not rt.source.advance(tick):
                    break
                rt.publish(tick, {"tick": tick, "events": rt.state.events})
                processing.append((perf_counter_ns()-start)/1e6)
                for event in rt.state.events:
                    start = perf_counter_ns()
                    describe(event, rt.state)
                    calls.append((perf_counter_ns()-start)/1e6)
                tick += 1
            rt.journal.close()
    for label, samples in [("frame + SQLite", processing), ("rule text only", calls)]:
        print(f"{label}: n={len(samples)}, P95={quantiles(samples, n=100)[94]:.5f} ms")


if __name__ == "__main__":
    main()
