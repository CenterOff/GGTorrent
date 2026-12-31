from build_info import VERSION

import hashlib, http.client, ipaddress, socket, ssl, time
from urllib.parse import urlsplit, urljoin, quote
from xml.etree import ElementTree

MIB = 1024**2


def digest(b):
    return hashlib.sha256(b).hexdigest()


def public_address(ip):
    if not ip.is_global or ip.is_multicast or ip.is_unspecified or ip.is_reserved:
        return False
    if ip.version == 6 and (ip.ipv4_mapped or ip.sixtofour or ip.teredo or ip.scope_id):
        return False
    return True


def https(url, limit, bind="", github=False):
    for _ in range(5):
        u = urlsplit(url)
        if (
            u.scheme != "https"
            or not u.hostname
            or u.username is not None
            or u.port not in (443, None)
            or len(url) > 4096
            or "\\" in url
            or any(ord(c) < 32 for c in url)
        ):
            raise ValueError("Нужен адрес HTTPS без логина и пароля")
        if github and u.hostname not in (
            "api.github.com",
            "github.com",
            "release-assets.githubusercontent.com",
            "objects.githubusercontent.com",
        ):
            raise ValueError("Источник вне GitHub Releases")
        sock = None
        for af, kind, proto, _, addr in socket.getaddrinfo(
            u.hostname, 443, socket.AF_INET if bind else 0, socket.SOCK_STREAM
        ):
            ip = ipaddress.ip_address(addr[0])
            if not public_address(ip):
                continue
            sock = socket.socket(af, kind, proto)
            sock.settimeout(12)
            try:
                if bind:
                    sock.bind((bind, 0))
                sock.connect(addr)
                break
            except OSError:
                sock.close()
                sock = None
        if not sock:
            raise OSError("Нет доступного публичного адреса")
        con = http.client.HTTPSConnection(u.hostname, timeout=12)
        try:
            con.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=u.hostname)
            target = quote(u.path or "/", safe="/%:@!$&'()*+,;=-._~")
            if u.query:
                target += "?" + quote(u.query, safe="/%:@!$&'()*+,;=?-._~")
            con.request(
                "GET",
                target,
                headers={"User-Agent": "GGTorrent/" + VERSION, "Accept-Encoding": "identity"},
            )
            res = con.getresponse()
            if res.status in (301, 302, 303, 307, 308):
                url = urljoin(url, res.getheader("Location", ""))
                continue
            if res.status != 200:
                raise OSError("HTTP " + str(res.status))
            if int(res.getheader("Content-Length", "0")) > limit:
                raise ValueError("Превышен размер файла")
            body = bytearray()
            end = time.monotonic() + 120
            while len(body) <= limit:
                chunk = res.read1(min(65536, limit + 1 - len(body)))
                if not chunk:
                    return bytes(body)
                if time.monotonic() > end:
                    raise TimeoutError()
                body.extend(chunk)
            raise ValueError("Превышен размер файла")
        finally:
            con.close()
            sock.close()
    raise ValueError("Слишком много перенаправлений")


def parse_feed(data, base):
    if (
        len(data) > 2 * MIB
        or b"\x00" in data
        or b"<!DOCTYPE" in data.upper()
        or b"<!ENTITY" in data.upper()
    ):
        raise ValueError("Неподдерживаемая лента")
    if data.count(b"<") > 60000:
        raise ValueError("Слишком много элементов в ленте")
    root = ElementTree.fromstring(data)

    def tag(el):
        return el.tag.split("}")[-1].lower()

    entries = []
    used = set()
    for item in root.iter():
        if tag(item) not in ("item", "entry"):
            continue
        title = ""
        candidates = []
        for el in item:
            name = tag(el)
            txt = (el.text or "").strip()
            if name == "title":
                title = txt[:250]
            if name in ("link", "enclosure", "magneturi", "magnet", "guid", "content"):
                url = el.get("href") or el.get("url") or txt
                if not url or len(url) > 65536:
                    continue
                if url.lower().startswith("magnet:?"):
                    candidates.append((0, url))
                elif name not in ("guid", "magnet", "magneturi"):
                    url = urljoin(base, url)
                    if url.startswith("https://") and (
                        name == "enclosure"
                        or el.get("rel") == "enclosure"
                        or el.get("type") == "application/x-bittorrent"
                        or urlsplit(url).path.lower().endswith(".torrent")
                    ):
                        candidates.append((1, url))
        if not candidates:
            continue
        url = min(candidates)[1]
        key = digest(url.encode())
        if key not in used:
            entries.append((key, title or "Без названия", url))
            used.add(key)
        if len(entries) >= 250:
            break
    return entries


def matches(title, rule):
    value = title.casefold()
    terms = lambda k: [t.strip().casefold() for t in rule.get(k, "").split(",") if t.strip()]
    return all(t in value for t in terms("include")) and not any(
        t in value for t in terms("exclude")
    )


def fetch(rule, ip, seen, preview=False):
    base = rule["url"]
    entries = parse_feed(https(base, 2 * MIB, ip), base)
    results = []
    for key, title, url in entries:
        if not matches(title, rule) or (not preview and key in seen):
            continue
        if preview:
            results.append((key, title, url))
        elif url.lower().startswith("magnet:?"):
            results.append((key, title, url))
        else:
            results.append((key, title, https(url, 16 * MIB, ip)))
        if not preview and len(results) >= 5:
            break
    return results


def add_entry(engine, rule, source):
    from core import local_dir, inspect_files, parse, lt
    import uuid

    if isinstance(source, bytes):
        p = lt.load_torrent_buffer(source)
        if not p.ti:
            raise ValueError("Нет метаданных")
    else:
        if not source.lower().startswith("magnet:?"):
            raise ValueError()
        p = parse(source)
    from locations import destination

    dest = local_dir(destination(engine.c, rule["category"]))
    folder = dest / ("RSS-" + uuid.uuid4().hex)
    folder.mkdir()
    try:
        p.save_path = str(folder)
        if p.ti:
            inspect_files(p.ti, folder)
        return engine.add(p, category=rule["category"], paused=rule["mode"] == 1)
    except Exception:
        try:
            folder.rmdir()
        except OSError:
            pass
        raise
