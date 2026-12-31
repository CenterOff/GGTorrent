from pathlib import Path
import base64, json, os, re, sys, tempfile, subprocess
from services.subscriptions import https, digest, MIB

from build_info import VERSION, REPOSITORY

CERT = "GGTorrent-update.cer" if REPOSITORY else "GGTorrent-local.cer"


def certpath():
    return (
        Path(__file__).parent / ("licenses" if getattr(sys, "frozen", False) else "notices") / CERT
    )


CHANNELS = ("stable", "beta", "alpha")


def version(v):
    if not re.fullmatch(r"\d{1,5}\.\d{1,5}\.\d{1,5}(-(alpha|beta))?", v):
        raise ValueError("Неверная версия")
    return (*map(int, v.split("-")[0].split(".")), -CHANNELS.index(v.partition("-")[2] or "stable"))


def validate_repo(repo):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,99}", repo):
        raise ValueError("Укажите владельца и репозиторий GitHub в формате owner/repo")


def latest_release(releases, channel):
    level = CHANNELS.index(channel)
    latest = VERSION
    if not isinstance(releases, list):
        raise ValueError("Некорректный ответ GitHub")
    for release in releases:
        if not isinstance(release, dict) or release.get("draft"):
            continue
        tag = release.get("tag_name")
        if not isinstance(tag, str) or not tag.startswith("v"):
            continue
        candidate = tag[1:]
        try:
            rank = version(candidate)
        except ValueError:
            continue
        if -rank[-1] > level or (release.get("prerelease") and rank[-1] == 0):
            continue
        if rank > version(latest):
            latest = candidate
    return latest


def verify_manifest(raw, expected, cert=None):
    version(expected)
    if len(raw) > 16384:
        raise ValueError("Слишком большой манифест")
    from cryptography import x509
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.hazmat.primitives import hashes

    doc = json.loads(raw)
    payload = base64.b64decode(doc["payload"], validate=True)
    sig = base64.b64decode(doc["signature"], validate=True)
    public = x509.load_der_x509_certificate(cert or certpath().read_bytes()).public_key()
    public.verify(sig, b"GGTorrent release v1\n" + payload, padding.PKCS1v15(), hashes.SHA256())
    data = json.loads(payload)
    if (
        data["version"] != expected
        or data["filename"] != f"GGTorrent-Setup-{expected}-x64.exe"
        or type(data["size"]) is not int
        or not re.fullmatch("[a-f0-9]{64}", data["sha256"])
        or not 1 <= data["size"] <= 160 * MIB
    ):
        raise ValueError("Проверка манифеста не пройдена")
    return data


def verify_file(data, body):
    if len(body) != data["size"] or digest(body) != data["sha256"]:
        raise ValueError("Проверка файла обновления не пройдена")


def download(repo, ip, folder, channel="stable"):
    validate_repo(repo)
    get = lambda url, n: https(url, n, ip, github=True)
    releases = json.loads(
        get("https://api.github.com/repos/" + repo + "/releases?per_page=30", 2 * MIB)
    )
    latest = latest_release(releases, channel)
    if version(latest) <= version(VERSION):
        return None
    base = f"https://github.com/{repo}/releases/download/v{latest}/"
    raw = get(base + "update.json", 16384)
    data = verify_manifest(raw, latest)
    body = get(base + data["filename"], data["size"])
    verify_file(data, body)
    target = Path(tempfile.mkdtemp(prefix="update-", dir=folder)) / data["filename"]
    with target.open("xb") as f:
        f.write(body)
    return (target, latest, raw)


def installed():
    return getattr(sys, "frozen", False) and any(Path(sys.executable).parent.glob("unins*.exe"))


def install(item):
    path, latest, raw = item
    if not installed():
        raise ValueError("Обновление на месте доступно установленной версии")
    data = verify_manifest(raw, latest)
    if version(latest) <= version(VERSION) or path.name != data["filename"]:
        raise ValueError()
    if (
        path.is_symlink()
        or path.parent.is_junction()
        or not path.is_file()
        or path.stat().st_size != data["size"]
    ):
        raise ValueError("Установщик изменён или отсутствует")
    verify_file(data, path.read_bytes())
    subprocess.Popen(
        [
            str(path),
            "/SILENT",
            "/NORESTART",
            "/SUPPRESSMSGBOXES",
            "/CURRENTUSER",
            "/DIR=" + str(Path(sys.executable).parent),
            "/GGWAIT=" + str(os.getpid()),
        ],
        cwd=path.parent,
    )
