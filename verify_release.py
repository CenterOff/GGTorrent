from pathlib import Path
import hashlib, json, zipfile
import updater, source_archive
from runtime_files import system_library


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify(root, payload):
    release = updater.verify_manifest((root / "update.json").read_bytes(), updater.VERSION)
    source_archive.check(root)
    setup = release["filename"]
    required = {
        "update.json",
        source_archive.ARCHIVE,
        setup,
        "installed-files.json",
        "GGTorrent-Qt-Sources-6.12.1.zip",
        "GGTorrent-Third-Party-Notices.zip",
    }
    if {p.name for p in root.iterdir()} != required | {"SHA256SUMS.txt"}:
        raise ValueError("Unexpected or missing release file")
    sums = (root / "SHA256SUMS.txt").read_text("ascii").splitlines()
    if sorted(sums) != sorted(sha(root / n) + "  " + n for n in required):
        raise ValueError("Release file checksums do not match")
    updater.verify_file(release, (root / setup).read_bytes())
    for name in required:
        if not name.endswith(".zip"):
            continue
        with zipfile.ZipFile(root / name) as z:
            if z.testzip():
                raise ValueError("Damaged archive")
            for entry in z.namelist():
                path = Path(entry)
                if path.anchor or ".." in path.parts:
                    raise ValueError("Bad archive path")
    index = json.loads((root / "installed-files.json").read_text("utf8"))
    actual = [
        {"path": p.relative_to(payload).as_posix(), "bytes": p.stat().st_size, "sha256": sha(p)}
        for p in sorted(payload.rglob("*"))
        if p.is_file()
    ]
    if index != actual:
        raise ValueError("Installed file hashes do not match")
    for row in actual:
        name = Path(row["path"]).name.lower()
        if system_library(name):
            raise ValueError("Unexpected Windows runtime library")
        if (
            name.startswith(("settings.damaged-", ".env"))
            or name in ("settings.json", "settings.bak")
            or name.endswith((".torrent", ".resume", ".resume.bak", ".pfx", ".p12", ".key", ".log"))
        ):
            raise ValueError("Unexpected private file in application")
    print(updater.VERSION, len(required) + 1, "release files,", len(actual), "payload files OK")
    print(
        "Local verification only. Public certificate trust and GitHub delivery are separate checks."
    )


if __name__ == "__main__":
    verify(Path("release") / ("github-v" + updater.VERSION), Path("dist-next/GGTorrent"))
