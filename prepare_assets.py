import shutil, json, hashlib, zipfile, sys
from pathlib import Path
import updater, source_archive


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


dest = Path("release") / ("github-v" + updater.VERSION)
dest.mkdir(exist_ok=True)
source_archive.create(dest)
data = updater.verify_manifest(Path("release/update.json").read_bytes(), updater.VERSION)
installer = Path("release") / data["filename"]
updater.verify_file(data, installer.read_bytes())
for file in (installer, Path("release/update.json")):
    shutil.copyfile(file, dest / file.name)
qt = Path("release/Qt-Sources-6.12.1")
with zipfile.ZipFile(dest / "GGTorrent-Qt-Sources-6.12.1.zip", "w") as z:
    for row in (qt / "SHA256SUMS.txt").read_text("ascii").splitlines():
        checksum, name = row.split()
        assert sha(qt / name) == checksum
        z.write(qt / name, name)
    z.write(qt / "SHA256SUMS.txt", "SHA256SUMS.txt")
    z.write("notices/SOURCE.txt", "SOURCE.txt")
root = Path("build/companion")
for name in ["Mesa.html", "expat.txt", "libffi.txt", "LLVM.txt", "PyInstaller.txt", "Qt"]:
    if not (root / name).exists():
        raise RuntimeError("Missing " + name)
with zipfile.ZipFile(dest / "GGTorrent-Third-Party-Notices.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(root.rglob("*")):
        if f.is_file():
            z.write(f, f.relative_to(root))
    z.write("requirements-release.txt", "build-dependencies.txt")
payload = Path("dist-next/GGTorrent")
files = [
    {"path": f.relative_to(payload).as_posix(), "bytes": f.stat().st_size, "sha256": sha(f)}
    for f in sorted(payload.rglob("*"))
    if f.is_file()
]
(dest / "installed-files.json").write_text(json.dumps(files, indent=2), encoding="utf8")
for z in dest.glob("*.zip"):
    with zipfile.ZipFile(z) as archive:
        assert archive.testzip() is None
(dest / "SHA256SUMS.txt").write_text(
    "".join(
        sha(f) + "  " + f.name + "\n" for f in sorted(dest.iterdir()) if f.name != "SHA256SUMS.txt"
    ),
    encoding="ascii",
)
print(dest, len(files))
