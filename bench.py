import secrets
import tempfile, hashlib, os, time, statistics, gc, socket
from pathlib import Path
from policy import *

LOCAL = dict(
    listen_interfaces="127.0.0.1:0",
    outgoing_interfaces="127.0.0.1",
    enable_lsd=False,
    enable_dht=False,
    enable_upnp=False,
    enable_natpmp=False,
    enable_outgoing_utp=False,
    enable_incoming_utp=False,
    peer_connect_timeout=3,
    handshake_timeout=5,
    allow_multiple_connections_per_ip=True,
    dht_bootstrap_nodes="",
)


def local_settings():
    for _ in range(32):
        with socket.socket() as tcp, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
            ip, port = "127.0.0.1", 20000 + secrets.randbelow(28000)
            try:
                udp.bind((ip, port))
                tcp.bind((ip, port))
            except OSError:
                continue
            return LOCAL | {"listen_interfaces": f"{ip}:{port}", "max_retry_port_bind": 10}
    raise RuntimeError("No loopback port available for both TCP and UDP")


def add(s, ti, path):
    p = lt.add_torrent_params()
    p.ti, p.save_path = ti, str(path)
    p.flags &= ~(lt.torrent_flags.paused | lt.torrent_flags.auto_managed)
    return s.add_torrent(p)


def wait(h, s, ctrl=None):
    start = time.perf_counter()
    tick = start
    while True:
        st = h.status()
        now = time.perf_counter()
        if st.is_seeding:
            return now - start
        if st.errc.value() or now - start > 40:
            raise RuntimeError((str(st.state), st.progress, st.errc.message()))
        if ctrl and now >= tick:
            s.post_session_stats()
            tick = now + 0.5
        for a in s.pop_alerts():
            if ctrl and isinstance(a, lt.session_stats_alert):
                ctrl.sample(a.values)
        time.sleep(0.002)


def check(ti, path, n):
    s = lt.session(local_settings() | (profile(n) if n else {}))
    h = add(s, ti, path)
    return wait(h, s)


def transfer(ti, path, port, tuned):
    s = lt.session(local_settings() | (profile() if tuned else {}))
    ctrl = Controller(s) if tuned else None
    h = add(s, ti, path)
    ready = time.monotonic() + 10
    while int(h.status().state) != 3:
        assert time.monotonic() < ready
        time.sleep(0.002)
    h.connect_peer(("127.0.0.1", port))
    return wait(h, s, ctrl)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").digest()


def run():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        f = base / "sample.bin"
        size = int(os.getenv("LAB_MIB", "128"))
        with f.open("wb") as out:
            for i in range(size):
                out.write(os.urandom(MiB))
        fs = []
        fs.append(lt.create_file_entry(f.name, size * MiB))
        tor = lt.create_torrent(fs, 512 * 1024, lt.create_torrent.v1_only)
        lt.set_piece_hashes(tor, tmp)
        ti = lt.torrent_info(tor.generate())
        expected = digest(f)
        results = {}
        for n in [0, 2, 4, 8, 8, 4, 2, 0, 2, 0, 8, 4]:
            sec = check(ti, base, n)
            results.setdefault(n, []).append(sec)
            print("check", n or "stock", round(sec, 4), flush=True)
        for i, k in enumerate(["stock", "lab", "lab", "stock"] * 2):
            seed = lt.session(local_settings())
            h = add(seed, ti, base)
            wait(h, seed)
            dest = base / str(i)
            dest.mkdir()
            elapsed = transfer(ti, dest, seed.listen_port(), k == "lab")
            path = dest / f.name
            assert digest(path) == expected
            path.unlink()
            del h, seed
            results.setdefault(k, []).append(elapsed)
            print("tcp", k, round(elapsed, 4), "sha256 OK", flush=True)

        for k, r in results.items():
            print(k, round(size / statistics.median(r), 1), "MiB/s")


if __name__ == "__main__":
    run()
