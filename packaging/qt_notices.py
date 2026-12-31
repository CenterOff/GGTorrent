from pathlib import Path
import tarfile, json

out = Path("notices/Qt")
out.mkdir(exist_ok=True)
for path in Path("release/Qt-Sources-6.12.1").glob("*.tar.xz"):
    count = 0
    with tarfile.open(path, "r|xz") as src:
        for entry in src:
            p = Path(entry.name)
            if not entry.isfile() or not (
                p.name.lower().startswith(
                    ("license", "copying", "copyright", "notice", "qt_attribution")
                )
                or "LICENSES" in p.parts
            ):
                continue
            if "tests" in p.parts or entry.size > 400000 or ".." in p.parts or p.is_absolute():
                continue
            if p.suffix.lower() not in (
                "",
                ".md",
                ".txt",
                ".json",
                ".bsd",
                ".lgpl",
                ".gpl",
                ".html",
                ".mit",
                ".apache",
                ".rst",
            ):
                continue
            target = out / path.name.split("-everywhere")[0] / Path(*p.parts[1:])
            if not target.resolve().is_relative_to(out.resolve()):
                raise ValueError()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(src.extractfile(entry).read())
            count += 1
    print(path.name, count)
