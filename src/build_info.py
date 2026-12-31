from pathlib import Path
import re

VERSION = Path(__file__).with_name("VERSION").read_text("ascii").strip()
if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-alpha|-beta)?", VERSION):
    raise ValueError("Invalid VERSION")
REPOSITORY = Path(__file__).with_name("REPOSITORY").read_text("ascii").strip()
NUMERIC = VERSION.split("-")[0] + ".0"

if __name__ == "__main__":
    if REPOSITORY:
        if not re.fullmatch(
            r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,99}", REPOSITORY
        ):
            raise ValueError("Invalid owner/repo in REPOSITORY")
        if (
            Path("notices/GGTorrent-update.cer").read_bytes()
            == Path("notices/GGTorrent-local.cer").read_bytes()
        ):
            raise ValueError("Use a separate public update key")
    template = Path("../packaging/version.template").read_text("utf8")
    rendered = template.replace("@PRODUCT@", VERSION).replace("@FILE@", NUMERIC)
    rendered = rendered.replace("@TUPLE@", NUMERIC.replace(".", ","))
    Path("build").mkdir(exist_ok=True)
    Path("build/version.txt").write_text(rendered, "utf8")
