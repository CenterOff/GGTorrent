from datetime import date
import time, copy


def sample(j, status, old, totals):
    up = status.upload_payload_rate
    down = status.download_payload_rate
    if not (up or down or old != totals):
        return
    day = date.today().isoformat()
    days = j.setdefault("days", {})
    groups = days.setdefault(day, {})
    row = groups.setdefault(j["category"], [0, 0, 0, 0])
    row[0] += totals[0] - old[0]
    row[1] += totals[1] - old[1]
    row[2] = max(row[2], down)
    row[3] = max(row[3], up)
    if len(days) > 366:
        del days[min(days)]


def merge(row, vals):
    row[0] += vals[0]
    row[1] += vals[1]
    row[2] = max(row[2], vals[2])
    row[3] = max(row[3], vals[3])


def archive(e, keys):
    days = copy.deepcopy(e.c.get("removed_days", {}))
    entries = list(e.c.get("recent_tasks", []))
    for k in keys:
        h = e.handles[k]
        job = e.jobs[k]
        for day, groups in job.get("days", {}).items():
            for cat, row in groups.items():
                merge(days.setdefault(day, {}).setdefault(cat, [0] * 4), row)
        if not e.c["remember_history"]:
            continue
        ti = h.torrent_file()
        hashes = job["hashes"]
        if not hashes:
            continue
        entries = [r for r in entries if not set(hashes).intersection(r["hashes"])]
        entries.insert(
            0,
            dict(
                name=job["alias"] or h.status().name or "Magnet",
                category=job["category"],
                hashes=hashes,
                private=bool(ti and ti.priv()),
                time=int(time.time()),
                traffic=job["traffic"],
            ),
        )
    return dict(removed_days={d: days[d] for d in sorted(days)[-366:]}, recent_tasks=entries[:500])


def match(c, hashes):
    ids = set(hashes)
    for k, j in c["jobs"].items():
        if ids.intersection(j.get("hashes", ())):
            return k, None
    for item in c.get("recent_tasks", []):
        if ids.intersection(item["hashes"]):
            return None, item
    return None, None


def magnet(entry):
    if entry["private"]:
        raise ValueError("Для частной раздачи нужен исходный файл .torrent")
    import re

    ids = entry["hashes"]
    if not ids or not all(re.fullmatch("[a-f0-9]{40}|[a-f0-9]{64}", s) for s in ids):
        raise ValueError("Некорректная запись истории")
    return "magnet:?" + "&".join(
        ("xt=urn:btih:" if len(s) == 40 else "xt=urn:btmh:1220") + s for s in ids
    )


def periods(c, mode):
    result = {}
    sources = [j.get("days", {}) for j in c["jobs"].values()]
    if c.get("include_removed", True):
        sources.append(c.get("removed_days", {}))
    for days in sources:
        for day, groups in days.items():
            for category, row in groups.items():
                key = (day, day[:7], category or "Без категории")[mode]
                merge(result.setdefault(key, [0] * 4), row)
    return sorted(result.items(), reverse=mode != 2)
