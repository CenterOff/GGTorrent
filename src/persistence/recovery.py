import json, os, re, tempfile, uuid
from pathlib import Path
from options import DEFAULT, validate


def atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".gg-", delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        except BaseException:
            out.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def encode(c):
    return json.dumps(c, ensure_ascii=False, indent=2, allow_nan=False).encode()


def read_config(path):
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict) or not isinstance(data.get("jobs"), dict):
        raise ValueError("Некорректный список задач")
    legacy = ("game_cs", "game_pubg", "game_dota")
    if any(k in data for k in legacy):
        modes = [data.pop(k, 1) for k in legacy]
        if "game_profile" not in data:
            if modes[0] in (1, 2, 3) and modes.count(modes[0]) == 3 and not data.get("gaming"):
                data["game_profile"] = modes[0] - 1
            elif modes != [1, 1, 1]:
                data["game_auto"] = False
    c = DEFAULT | data
    validate(c)
    from ipaddress import IPv4Address

    if not isinstance(c["bind"], str) or (c["bind"] and str(IPv4Address(c["bind"])) != c["bind"]):
        raise ValueError("Проверьте сетевой интерфейс")
    if "updates" in c:
        from updater import validate_repo, CHANNELS

        opts = c["updates"]
        if (
            not isinstance(opts, dict)
            or opts.get("mode") not in (0, 1, 2)
            or opts.get("channel", "stable") not in CHANNELS
        ):
            raise ValueError("Недопустимый канал обновлений")
        if opts.get("repo") or opts["mode"]:
            validate_repo(opts["repo"])
        opts.setdefault("repo", "")
    totals = c.get("removed_traffic", [0, 0])
    if (
        not isinstance(totals, list)
        or len(totals) != 2
        or not all(type(v) is int and v >= 0 for v in totals)
    ):
        raise ValueError("Повреждены счётчики трафика")
    if not isinstance(c.get("removed_pending", []), list) or not all(
        isinstance(k, str) and re.fullmatch("[a-f0-9]{32}", k) for k in c.get("removed_pending", [])
    ):
        raise ValueError("Повреждены сведения об удалении")
    paths = c.get("category_paths", {})
    if not isinstance(paths, dict) or not all(isinstance(v, str) for v in paths.values()):
        raise ValueError("Проверьте папки категорий")
    if not isinstance(c.get("feeds", []), list):
        raise ValueError("Ошибка RSS")
    for feed in c.get("feeds", []):
        if not isinstance(feed, dict) or feed.get("mode") not in (0, 1, 2):
            raise ValueError("Ошибка RSS")
        if feed["mode"] and not all(
            key in feed for key in ("id", "url", "minutes", "include", "exclude", "category")
        ):
            raise ValueError("Неполное правило RSS")
    for k, j in c["jobs"].items():
        if not re.fullmatch("[a-f0-9]{32}", k) or not isinstance(j, dict):
            raise ValueError("Некорректный идентификатор задачи")
        values = j.get("traffic", [0, 0])
        if (
            not isinstance(values, list)
            or len(values) != 2
            or not all(type(v) is int and v >= 0 for v in values)
        ):
            raise ValueError("Повреждены счётчики задачи")
        for field in (
            "category",
            "tag",
            "alias",
            "paused",
            "review",
            "down",
            "up",
            "ratio",
            "force",
            "seq",
        ):
            typ = (
                str
                if field in ("category", "tag", "alias")
                else int
                if field in ("down", "up", "ratio")
                else bool
            )
            if field == "ratio" and type(j.get(field)) in (int, float) and 0 <= j[field] <= 10000:
                continue
            if type(j.get(field)) is not typ:
                raise ValueError("Некорректная запись задачи")
    return c


def load(db, confirm):
    backup = db.with_suffix(".bak")
    if not db.exists() and not backup.exists() and not any(db.parent.glob("*.resume*")):
        return DEFAULT | {"jobs": {}}, False
    try:
        return read_config(db), False
    except (ValueError, TypeError, OSError, KeyError):
        if not confirm:
            raise
        c = read_config(backup)
        if not confirm():
            raise ValueError("Восстановление отменено")
        for j in c["jobs"].values():
            j.update(paused=True, stopped=True, force=False)
        for feed in c.get("feeds", []):
            feed["mode"] = 0
        if "updates" in c:
            c["updates"]["mode"] = 0
        if db.exists():
            atomic(db.with_name("settings.damaged-" + uuid.uuid4().hex), db.read_bytes())
        atomic(db, encode(c))
        return c, True


def store(db, c):
    data = encode(c)
    if db.exists():
        previous = db.read_bytes()
        if previous == data:
            return

        read_config(db)
        atomic(db.with_suffix(".bak"), previous)
    elif not db.with_suffix(".bak").exists():
        atomic(db.with_suffix(".bak"), data)
    atomic(db, data)


def checkpoint(path, data, repair=False):
    backup = path.with_suffix(".resume.bak")
    if not repair:
        previous = path.read_bytes() if path.exists() else data
        if previous == data and path.exists() and backup.exists():
            return
        atomic(backup, previous)
    atomic(path, data)
