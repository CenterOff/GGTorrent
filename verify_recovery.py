import os, subprocess, sys, tempfile
from pathlib import Path
from unittest.mock import patch
from core import Engine, parse
from persistence import recovery


def fail_at(root, stage):
    e = Engine(root, True)
    e.persist()
    p = parse("magnet:?xt=urn:btih:" + "5" * 40)
    p.save_path = str(root)
    write = recovery.atomic

    def intercept(path, data):
        if stage == 0 and path == e.db:
            os._exit(22)
        write(path, data)
        if stage == 1 and path == e.db:
            os._exit(22)

    with patch("persistence.recovery.atomic", intercept):
        k = e.add(p, category="Тест", paused=True)
    if stage == 2:
        e.jobs[k]["moving"] = str(root / "destination")
        e.persist()
    if stage == 3:
        (root / (k + ".resume")).write_bytes(b"truncated")
    if stage == 4:
        e.remove(k)
    os._exit(22)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        fail_at(Path(sys.argv[1]), int(sys.argv[2]))
    else:
        for i in range(50):
            stage = i % 5
            with tempfile.TemporaryDirectory() as temp:
                p = subprocess.run(
                    [sys.executable, __file__, temp, str(stage)],
                    timeout=25,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                if p.returncode != 22:
                    raise RuntimeError("Child failed " + str(i))
                e = Engine(Path(temp), True)
                try:
                    if stage == 4:
                        assert not e.jobs and not e.handles
                    else:
                        (k,) = e.handles
                        assert e.jobs[k]["paused"] and e.handles[k].status().paused
                        if stage in (0, 2, 3):
                            assert e.jobs[k]["stopped"]
                        if stage != 0:
                            assert e.jobs[k]["category"] == "Тест"
                finally:
                    e.shutdown()
            if i % 10 == 9:
                print(i + 1, "recovery passes", flush=True)
