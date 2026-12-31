from pathlib import Path
import re, shutil, tempfile


def system_library(name):
    return bool(
        re.fullmatch(
            r"(?:api-ms-win-.*|ucrtbase|msvcp140(?:_\w+)?|vcruntime140(?:_\w+)?)\.dll", name, re.I
        )
    )


if __name__ == "__main__":
    root = Path("dist-next/GGTorrent/_internal")
    if not (root / "lab.dll").is_file():
        raise RuntimeError("Missing build output")
    moved = Path(tempfile.mkdtemp(prefix="system-dll-", dir="build"))
    for f in root.rglob("*.dll"):
        if system_library(f.name):
            target = moved / f.relative_to(root)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(f, target)
    print("System libraries excluded:", len(list(moved.rglob("*.dll"))))
