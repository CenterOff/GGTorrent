from pathlib import Path
import json, tarfile, zipfile, shutil, hashlib, urllib.request, concurrent.futures, io

root = Path("build/companion")
qt = root / "Qt"
root.mkdir(parents=True, exist_ok=True)
shutil.copytree("notices", root, dirs_exist_ok=True)
needed = set()
for f in qt.rglob("qt_attribution.json"):
    try:
        rows = json.loads(f.read_text("utf-8-sig"))
    except ValueError:
        continue
    for row in rows if isinstance(rows, list) else [rows]:
        fn = row.get("LicenseFile")
        if not isinstance(fn, str):
            continue
        target = (f.parent / fn).resolve()
        if target.is_relative_to(qt.resolve()) and not target.exists():
            needed.add(target)
for path in Path("release/Qt-Sources-6.12.1").glob("*.tar.xz"):
    with tarfile.open(path, "r|xz") as src:
        for entry in src:
            if not entry.isfile() or Path(entry.name).name not in {f.name for f in needed}:
                continue
            f = (
                qt / path.name.split("-everywhere")[0] / Path(*Path(entry.name).parts[1:])
            ).resolve()
            if f in needed:
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(src.extractfile(entry).read())
                needed.remove(f)
print("Missing", len(needed), [p.name for p in needed])


def download(pair):
    name, url = pair
    if (root / name).exists():
        return
    try:
        data = urllib.request.urlopen(url, timeout=22).read()
        if name == "Mesa.html":
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as archive:
                data = archive.extractfile(
                    next(m for m in archive if m.name.endswith("/docs/license.html"))
                ).read()
        if len(data) < 500:
            raise ValueError()
        (root / name).write_bytes(data)
        print(name, len(data))
    except Exception as e:
        print(name, e)


with concurrent.futures.ThreadPoolExecutor(5) as pool:
    list(
        pool.map(
            download,
            {
                "Mesa.html": "https://archive.mesa3d.org/older-versions/11.x/11.2.2/mesa-11.2.2.tar.xz",
                "LLVM.txt": "https://raw.githubusercontent.com/llvm/llvm-project/llvmorg-3.6.2/llvm/LICENSE.TXT",
                "expat.txt": "https://raw.githubusercontent.com/python/cpython/v3.12.16/Modules/expat/COPYING",
                "libffi.txt": "https://raw.githubusercontent.com/libffi/libffi/master/LICENSE",
                "PyInstaller.txt": "https://raw.githubusercontent.com/pyinstaller/pyinstaller/v6.22.3/COPYING.txt",
            }.items(),
        )
    )
