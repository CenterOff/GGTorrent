from pathlib import Path
import re, zipfile

from build_info import VERSION

ARCHIVE = f"GGTorrent-Source-{VERSION}.zip"
ROOT = Path(__file__).resolve().parent


def entries():
    names = (ROOT / "source-files.txt").read_text("utf8").splitlines()
    if names != sorted(set(names)):
        raise ValueError("Invalid source list")
    for name in names:
        path = ROOT / name
        if (
            not path.is_file()
            or path.resolve().relative_to(ROOT).as_posix() != name
            or path.is_symlink()
        ):
            raise ValueError(f"Unexpected source path {name}")
        if path.suffix.lower() in {
            ".pfx",
            ".pem",
            ".p12",
            ".key",
            ".db",
            ".torrent",
            ".dll",
            ".exe",
            ".log",
            ".resume",
        } or path.name.startswith((".env", "settings.json", "settings.bak", "settings.damaged-")):
            raise ValueError(f"Private file {name}")
        data = path.read_bytes()
        if re.search(
            rb"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY|github_pat_[A-Za-z0-9_]{24}|gh[pours]_[A-Za-z0-9]{28}|AKIA[A-Z0-9]{16}|[A-Za-z]:[\\/]+Users[\\/]+[0-9]+[\\/]",
            data,
        ):
            raise ValueError(f"Inspect source file {name}")
        yield name, data


def create(folder):
    with zipfile.ZipFile(folder / ARCHIVE, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, data in entries():
            z.writestr(name, data)


def check(folder):
    with zipfile.ZipFile(folder / ARCHIVE) as z:
        expected = dict(entries())
        if z.namelist() != list(expected) or any(z.read(n) != data for n, data in expected.items()):
            raise ValueError("Source archive differs from working files")
