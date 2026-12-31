import ctypes as C
from dataclasses import dataclass
import ipaddress, re, socket
from PySide6.QtNetwork import QNetworkInterface

api = C.WinDLL("iphlpapi.dll", winmode=0x800)
U = C.c_uint32


class IfRow(C.Structure):
    _fields_ = [
        ("luid", C.c_uint64),
        ("index", U),
        ("guid", C.c_byte * 16),
        ("alias", C.c_wchar * 257),
        ("description", C.c_wchar * 257),
        ("length", U),
        ("mac", C.c_byte * 32),
        ("permanent", C.c_byte * 32),
        ("mtu", U),
        ("kind", U),
        ("tunnel", U),
        ("media", U),
        ("medium", U),
        ("access", U),
        ("direction", U),
        ("flags", C.c_ubyte),
        ("status", U),
        ("rest", C.c_byte * 512),
    ]


class Route(C.Structure):
    _fields_ = [
        ("luid", C.c_uint64),
        ("index", U),
        ("prefix", C.c_byte * 32),
        ("gateway", C.c_byte * 28),
        ("site", C.c_ubyte),
        ("valid", U),
        ("preferred", U),
        ("metric", U),
        ("rest", C.c_byte * 128),
    ]


def address(ip):
    return C.create_string_buffer(b"\x02\x00\x00\x00" + socket.inet_aton(ip), 28)


def route(target, index=0, source=None):
    row = Route()
    addr = C.create_string_buffer(28)
    if api.GetBestRoute2(
        None, index, address(source) if source else None, address(target), 0, C.byref(row), addr
    ):
        return None
    return row.index, socket.inet_ntoa(addr.raw[4:8]), row.metric


def adapters():
    for net in QNetworkInterface.allInterfaces():
        if not net.flags() & QNetworkInterface.IsUp:
            continue
        row = IfRow(index=net.index())
        if api.GetIfEntry2(C.byref(row)) or row.status != 1:
            continue
        yield row


@dataclass(frozen=True)
class Snapshot:
    ip: str = ""
    adapter: str = ""
    vpn: str = ""
    known: bool = True


VPN = re.compile(
    r"happ|xray|wintun|wireguard|openvpn|\btun\d*\b|\btap\b|tailscale|zerotier|vpn|amnezia|sing.box|clash|nekoray|warp|v2ray|outline|shadowsocks|fortinet|anyconnect",
    re.I,
)

DESTINATIONS = ("1.0.0.1", "208.67.222.222")


def detect():
    try:
        default = {best[0] for dst in DESTINATIONS if (best := route(dst))}
        paths = []
        tunnels = []
        for row in adapters():
            label = row.alias or row.description
            if row.kind == 24:
                continue
            if row.kind in (23, 131) or VPN.search(label + " " + row.description):
                tunnels.append((row.index not in default, label))
                continue
            if not row.flags & 1:
                if row.index in default and row.kind == 53:
                    tunnels.append((False, label))
                continue
            if row.kind not in (6, 71, 243, 244):
                continue
            first = route(DESTINATIONS[0], row.index)
            if not first or first[0] != row.index:
                continue
            ip = first[1]
            addr = ipaddress.IPv4Address(ip)
            if addr.is_loopback or addr.is_link_local or addr.is_unspecified:
                continue

            if all(
                (r := route(dst, source=ip)) and r[:2] == (row.index, ip) for dst in DESTINATIONS
            ):
                paths.append(
                    (row.index not in default, row.kind != 6, first[2], row.index, ip, label)
                )
        ip, name = min(paths)[-2:] if paths else ("", "")
        return Snapshot(ip, name, min(tunnels)[1] if tunnels else "")
    except (OSError, ValueError, RuntimeError):
        return Snapshot(known=False)


def vpn_text(snapshot):
    from lang import tr

    if not snapshot.known:
        return tr("Сеть недоступна")
    return "VPN · " + snapshot.vpn if snapshot.vpn else tr("VPN не обнаружен")
