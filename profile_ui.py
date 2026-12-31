import os, tempfile, statistics, time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import psutil
from client import QApplication, Client, Engine, Path, parse


def run():
    app = QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        e = Engine(Path(tmp), True)
        w = Client(e)
        w.timer.stop()
        w.show()
        try:
            for n in (1, 100, 500, 1000):
                for i in range(len(e.handles), n):
                    p = parse(f"magnet:?xt=urn:btih:{i + 1:040x}&dn=sample-{i}")
                    p.save_path = tmp
                    e.add(p, key=f"{i + 1:032x}", paused=True)
                w.tick()
                app.processEvents()
                samples = []
                for _ in range(7):
                    t = time.perf_counter()
                    w.tick()
                    app.processEvents()
                    samples.append(round(1000 * (time.perf_counter() - t), 1))
                print(
                    n,
                    "median ms",
                    statistics.median(samples),
                    "max ms",
                    max(samples),
                    "RSS MiB",
                    round(psutil.Process().memory_info().rss / 2**20),
                    flush=True,
                )
        finally:
            w.quit()


if __name__ == "__main__":
    run()
