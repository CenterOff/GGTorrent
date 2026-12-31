import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import tempfile, os, time
from pathlib import Path
import libtorrent as lt
from bench import local_settings, add, wait
from client import QApplication, Client, Engine

app = QApplication.instance() or QApplication([])
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    src = root / "src"
    dest = root / "dest"
    dest.mkdir()
    (src / "Game").mkdir(parents=True)
    fs = []
    for rel, data in [
        ("Game/first.bin", os.urandom(8 * 1024 * 1024)),
        ("Game/Game.ico", Path("assets/drive.ico").read_bytes()),
    ]:
        (src / rel).write_bytes(data)
        fs.append(lt.create_file_entry(rel, len(data)))
    t = lt.create_torrent(fs, 65536, lt.create_torrent.v1_only)
    lt.set_piece_hashes(t, str(src))
    ti = lt.torrent_info(t.generate())
    seed = lt.session(
        local_settings() | dict(min_reconnect_time=1, out_enc_policy=2, in_enc_policy=2)
    )
    sh = add(seed, ti, src)
    wait(sh, seed)
    sh.set_upload_limit(100000)
    p = lt.add_torrent_params()
    p.ti = ti
    p.save_path = str(dest)
    e = Engine(root, True)
    k = e.add(p)
    h = e.handles[k]
    w = Client(e)
    try:
        deadline = time.monotonic() + 20
        retry = 0
        first = None
        started = False
        while time.monotonic() < deadline:
            w.tick()
            if int(h.status().state) == 3 and not started:
                print(
                    "initial last priority",
                    h.piece_priority(128),
                    "file priorities",
                    h.get_file_priorities(),
                )
                assert h.piece_priority(128) == 7
                started = True
            if h.status().num_peers == 0 and time.monotonic() > retry and started:
                sh.connect_peer(("127.0.0.1", e.session.listen_port()))
                h.connect_peer(("127.0.0.1", seed.listen_port()))
                retry = time.monotonic() + 1
            if first is None and h.status().num_pieces:
                first = [i for i in range(129) if h.have_piece(i)]
                print("first received", first[:10], len(first))
            if k in w.task_icons.icons:
                print(
                    "rendered",
                    h.status().num_pieces,
                    "of",
                    ti.num_pieces(),
                    "priority restored",
                    h.piece_priority(128),
                )
                assert h.piece_priority(128) == 4 and not w.rows[k].icon(1).isNull()
                assert h.status().num_pieces < ti.num_pieces() // 4
                break
            app.processEvents()
            time.sleep(0.04)
        else:
            raise RuntimeError("No artwork: " + str(h.status().num_pieces))
    finally:
        w.quit()
        seed.pause()
        del h, sh, seed, w, e
