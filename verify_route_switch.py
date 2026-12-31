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
        deadline = time.monotonic() + 21
        from networking import direct

        stage = 0
        source = "127.0.0.1"
        count = 0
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
                sh.connect_peer((source, e.session.listen_port()))
                h.connect_peer(("127.0.0.1", seed.listen_port()))
                retry = time.monotonic() + 1
            if h.status().num_peers and h.status().num_pieces > count:
                peers = h.get_peer_info()
                print(
                    "stage",
                    stage,
                    "pieces",
                    h.status().num_pieces,
                    "local",
                    [p.local_endpoint()[0] for p in peers],
                )
                assert peers and all(p.local_endpoint()[0] == source for p in peers)
                if stage == 2:
                    break
                count = h.status().num_pieces
                if stage == 0:
                    source = "127.0.0.2"
                    e.path = direct.Snapshot(source, "Ethernet", "Happ")
                    e.extra.pop("listen_interfaces")
                    e.extra.pop("outgoing_interfaces")
                else:
                    source = "127.0.0.1"
                    e.extra.update(listen_interfaces=source + ":0", outgoing_interfaces=source)
                e.configure({"direct": stage == 0})
                print("previous peers", h.status().num_peers, "online", e.online)
                assert h.status().num_peers == 0 and not e.jobs[k]["paused"]
                stage += 1
                retry = 0
            app.processEvents()
            time.sleep(0.04)
        else:
            raise RuntimeError("Loopback reconnect timeout: " + str(h.status().num_pieces))
    finally:
        w.quit()
        seed.pause()
        del h, sh, seed, w, e
