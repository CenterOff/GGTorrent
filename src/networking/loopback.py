import secrets, socket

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
