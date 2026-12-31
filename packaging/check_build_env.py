from pathlib import Path
from importlib.metadata import distributions
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
import hashlib, base64


def verify():
    pins = [
        Requirement(row)
        for line in Path(__file__).with_name("requirements-release.txt").read_text("utf-8-sig").splitlines()
        if (row := line.strip()) and not row.startswith("#")
    ]
    installed = {canonicalize_name(d.name): d for d in distributions()}
    if set(installed) != {canonicalize_name(r.name) for r in pins}:
        raise RuntimeError("Unexpected or missing release packages")
    count = 0
    for requirement in pins:
        dist = installed[canonicalize_name(requirement.name)]
        if dist.version not in requirement.specifier:
            raise RuntimeError(f"Version mismatch for {dist.name}")
        for dep in map(Requirement, dist.requires or []):
            if dep.marker and not dep.marker.evaluate():
                continue
            other = installed.get(canonicalize_name(dep.name))
            if not other or other.version not in dep.specifier:
                raise RuntimeError(f"{dist.name} requires {dep}")
        if not dist.files:
            raise RuntimeError("Missing RECORD for " + dist.name)
        for file in dist.files:
            if not file.hash:
                continue
            with file.locate().open("rb") as f:
                digest = hashlib.file_digest(f, file.hash.mode).digest()
            if base64.urlsafe_b64encode(digest).rstrip(b"=").decode() != file.hash.value:
                raise RuntimeError(f"Unexpected file content in {dist.name}: {file}")
            count += 1
    print(len(pins), "pinned packages,", count, "file hashes match installed metadata")


if __name__ == "__main__":
    verify()
