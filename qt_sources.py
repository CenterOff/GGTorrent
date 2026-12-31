from pathlib import Path
import urllib.request, concurrent.futures, hashlib, shutil, re

root = Path("release/Qt-Sources-6.12.1")
root.mkdir(parents=True, exist_ok=True)


def download(module):
    directory = (
        "QtForPython/pyside6/PySide6-6.12.1-src"
        if module == "pyside-setup"
        else "qt/6.12/6.12.1/submodules"
    )
    name = module + "-everywhere-src-6.12.1.tar.xz"
    url = "https://download.qt.io/official_releases/" + directory + "/" + name
    path = root / name

    def read(link):
        with urllib.request.urlopen(link, timeout=60) as res:
            if not res.url.startswith("https://"):
                raise ValueError("HTTPS only")
            return res.read()

    try:
        try:
            expected = read(url + ".sha256").decode().split()[0]
        except Exception:
            expected = re.search(r"[a-fA-F0-9]{64}", read(url + ".mirrorlist").decode()).group()
        if not path.exists():
            data = read(url)
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError("bad checksum")
            path.write_bytes(data)
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("bad file")
        print(module, path.stat().st_size)
        return expected + "  " + name
    except Exception as e:
        print(module, e)
        raise


if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(download, ["qtbase", "qtsvg", "qtimageformats", "pyside-setup"]))
    (root / "SHA256SUMS.txt").write_text("\n".join(rows) + "\n", encoding="ascii")
