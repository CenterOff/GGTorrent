from policy import *
from persistence import recovery, records, storage_jobs
import task_icons
from networking import direct
from networking.adaptive import Governor, Rotation
import ipaddress, json, msvcrt, uuid, stat, re
from urllib.parse import urlsplit
from PySide6.QtNetwork import QNetworkInterface

STATE = Path(os.environ["LOCALAPPDATA"]) / "TorrentLab"
F = lt.torrent_flags
from options import DEFAULT, FIELDS, speed, runtime, validate


def interfaces():
    for net in QNetworkInterface.allInterfaces():
        if net.flags() & QNetworkInterface.InterfaceFlag.IsUp:
            for a in net.addressEntries():
                ip = a.ip().toString()
                if "." in ip and ":" not in ip and not ip.startswith("127."):
                    yield ip, net.humanReadableName()


def valid_tracker(url):
    try:
        u = urlsplit(url)
        if (
            u.scheme not in ("http", "https", "udp")
            or not u.hostname
            or u.username is not None
            or any(ord(c) < 32 for c in url)
            or "\\" in url
            or len(url) > 2048
        ):
            return False
        if u.port == 0 or u.hostname.rstrip(".").lower().endswith(("localhost", ".local")):
            return False
        try:
            ip = ipaddress.ip_address(u.hostname)
            return ip.is_global and not ip.is_multicast and not getattr(ip, "ipv4_mapped", None)
        except ValueError:
            return "." in u.hostname
    except ValueError:
        return False


def identity(p):
    ids = p.info_hashes
    return [str(value) for value, has in ((ids.v1, ids.has_v1()), (ids.v2, ids.has_v2())) if has]


def read_task(path, expected):
    if path.is_symlink() or path.stat().st_size > 64 * MiB:
        raise ValueError("Недопустимый файл восстановления")
    params = lt.read_resume_data(path.read_bytes())
    if not identity(params) or expected and not set(expected).intersection(identity(params)):
        raise ValueError("Данные восстановления относятся к другой задаче")
    return params


def local_dir(path):
    path = os.fsdecode(path)
    if not path or path.startswith(("\\\\", "//")) or not Path(path).is_absolute():
        raise ValueError("Выберите локальный абсолютный путь")
    d = Path(path).resolve()
    if not d.is_dir() or str(d).startswith("\\\\"):
        raise ValueError("Папка недоступна")
    return d


def inspect_files(ti, dest):
    d = local_dir(dest)
    fs = ti.layout()
    if fs.num_files() > 30000:
        raise ValueError("Более 30 000 файлов")
    seen = set()
    rows = []
    for i in range(fs.num_files()):
        flags = fs.file_flags(i)
        if flags & fs.flag_pad_file:
            continue
        rel = Path(fs.file_path(i))
        if flags & fs.flag_symlink or rel.anchor or len(rel.parts) > 64 or not rel.parts:
            raise ValueError("Ссылка или опасный путь")
        cur = d
        for part in rel.parts:
            if (
                part in (".", "..")
                or ":" in part
                or part.endswith((" ", "."))
                or Path(part).is_reserved()
                or re.search("[\u202a-\u202e\u2066-\u2069]", part)
            ):
                raise ValueError("Недопустимое имя файла")
            cur = cur / part
            try:
                info = cur.lstat()
                if stat.S_ISREG(info.st_mode) and info.st_nlink > 1:
                    raise ValueError("Файл имеет несколько жёстких ссылок")
                if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    raise ValueError("Обнаружена ссылка или точка повторной обработки")
            except FileNotFoundError:
                pass
        if cur in seen or not cur.resolve().is_relative_to(d):
            raise ValueError("Повторяющийся или небезопасный путь")
        seen.add(cur)
        rows.append((i, str(rel), fs.file_size(i)))
    if not rows:
        raise ValueError("Нет доступных файлов")
    return rows


def parse(source):
    if source.lower().startswith("magnet:?"):
        if len(source) > 65536:
            raise ValueError("Слишком длинная ссылка")
        p = lt.parse_magnet_uri(source)
        p.peers = []
        p.file_priorities = []
    else:
        f = Path(source)
        if f.suffix.lower() != ".torrent" or f.stat().st_size > 16 * MiB:
            raise ValueError("Нужен .torrent до 16 МиБ")
        p = lt.load_torrent_buffer(f.read_bytes())
    return p


def clean(p):
    p.dht_nodes = []
    p.http_seeds = []
    p.url_seeds = []
    p.flags |= F.override_web_seeds | F.override_trackers | F.apply_ip_filter | F.duplicate_is_error
    p.flags &= ~(F.auto_managed | F.seed_mode | F.no_verify_files)
    trackers = [u for u in p.trackers if valid_tracker(u)][:100]
    p.trackers = trackers
    p.tracker_tiers = list(range(len(trackers)))


def network(c, path=None):
    ip = c["bind"]
    if c["direct"]:
        ip = path.ip if path and path.ip else "127.0.0.1"
    port = 0 if ip == "127.0.0.1" else c["port"]
    return dict(
        listen_interfaces=f"{ip}:{port}" if ip else f"0.0.0.0:{port},[::]:{port}",
        outgoing_interfaces=ip,
        enable_upnp=False,
        enable_natpmp=False,
        enable_lsd=False,
        ssrf_mitigation=True,
        validate_https_trackers=True,
        apply_ip_filter_to_trackers=True,
        enable_dht=c["dht"],
        dht_privacy_lookups=True,
        max_metadata_size=16 * MiB,
        max_web_seed_connections=0,
        connections_limit=c["connections"],
        anonymous_mode=True,
    )


class Engine:
    def __init__(self, folder=STATE, isolated=False, confirm_restore=None):
        self.folder = folder
        folder.mkdir(exist_ok=True)
        self.lock = (folder / "lock").open("a+b")
        try:
            msvcrt.locking(self.lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            self.lock.close()
            raise RuntimeError("Клиент уже запущен. Проверьте системный трей.")
        try:
            self._initialize(folder, isolated, confirm_restore)
        except BaseException:
            self.lock.close()
            raise

    def _initialize(self, folder, isolated, confirm_restore):
        self.db = folder / "settings.json"
        try:
            self.c, recovered = recovery.load(self.db, confirm_restore)
        except Exception as exc:
            raise RuntimeError(
                f"Ошибка настроек. Сеть не запущена. Проверьте {self.db} и резервную копию settings.bak"
            ) from exc
        self.jobs = self.c["jobs"]
        self.handles = {}
        self.icon_first = task_icons.First()
        self.errors = {}
        self.messages = []
        self.completed = []
        self.isolated = isolated
        self.extra = {}
        if isolated:
            from networking.loopback import local_settings

            self.extra = local_settings() | dict(
                min_reconnect_time=1, out_enc_policy=2, in_enc_policy=2
            )
        self.alt, self.rates = speed(self.c, time.localtime().tm_hour)
        self.reconnecting = False
        self.path = direct.detect() if not isolated else direct.Snapshot()
        self.route_check = time.monotonic()
        self.traffic = (0, 0)
        self.transfer_base = {}
        self.online = self.available()
        self.session = lt.session(
            profile()
            | network(self.c, self.path)
            | self.connection_settings(self.c, self.online)
            | self.rates
        )
        if not self.online:
            self.session.pause()
        if not isolated:
            rules = lt.ip_filter()
            for subnet in (
                "0.0.0.0/8",
                "10.0.0.0/8",
                "127.0.0.0/8",
                "100.64.0.0/10",
                "169.254.0.0/16",
                "172.16.0.0/12",
                "192.168.0.0/16",
                "224.0.0.0/3",
                "::/128",
                "::1/128",
                "fc00::/7",
                "fe80::/10",
                "ff00::/8",
            ):
                n = ipaddress.ip_network(subnet)
                rules.add_rule(str(n.network_address), str(n.broadcast_address), 1)
            self.session.set_ip_filter(rules)
        self.gov = Governor(isolated=isolated)
        self.rotation = Rotation()
        self.checks = storage_jobs.Checks()
        self.relinks = set()
        self.peaks = [0, 0]
        self.ctrl = Controller(self.session)
        self.set_window()
        self.saving = set()
        self.again = set()
        self.last = time.monotonic()
        self.repair = set()
        self.unsaved = set()
        if recovered:
            self.messages.append(
                "Восстановлена копия настроек. Задачи остановлены, автоматизация выключена."
            )
        self.restore_tasks()

    def restore_tasks(self):
        restored = 0
        found = {
            f.name.split(".")[0]
            for pattern in ("*.resume", "*.resume.bak")
            for f in self.folder.glob(pattern)
            if re.fullmatch(r"[a-f0-9]{32}\.resume(?:\.bak)?", f.name)
        }
        for k in self.c.get("removed_pending", []):
            found.discard(k)
        for k in dict.fromkeys([*self.jobs, *sorted(found - self.jobs.keys())]):
            orphan = k not in self.jobs
            if k in self.handles:
                continue
            f = self.folder / (k + ".resume")
            try:
                try:
                    params = read_task(f, self.jobs.get(k, {}).get("hashes"))
                except (RuntimeError, ValueError, OSError, OverflowError):
                    params = read_task(
                        f.with_suffix(".resume.bak"), self.jobs.get(k, {}).get("hashes")
                    )
                    self.repair.add(k)
                if orphan or k in self.repair or self.jobs[k].get("moving"):
                    if not orphan:
                        self.jobs[k].update(paused=True, stopped=True, force=False)
                    self.messages.append(
                        "Восстановление "
                        + k
                        + " — задача остановлена. Проверьте папку и выбор файлов."
                    )
                self.add(params, key=k)
                restored += 1
                if orphan:
                    self.jobs[k].update(paused=True, stopped=True, force=False)
            except Exception as exc:
                if not orphan:
                    self.jobs[k].update(paused=True, stopped=True, force=False)
                self.messages.append(
                    f"Восстановление {k} — {exc}. Проверьте диск и повторите восстановление в меню «Управление»."
                )

        return restored

    def connection_settings(self, c, online):
        settings = runtime(c) | self.extra

        settings["initial_picker_threshold"] = 0
        if not online:
            for name in (
                "enable_dht",
                "enable_incoming_tcp",
                "enable_incoming_utp",
                "enable_outgoing_tcp",
                "enable_outgoing_utp",
            ):
                settings[name] = False
        return settings

    def set_window(self):
        if not self.c["adaptive"]:
            self.ctrl.window = self.c["write_mb"] * MiB
        else:
            self.ctrl.window = min(16 * MiB, self.ctrl.window)
        self.session.apply_settings({"max_queued_disk_bytes": self.ctrl.window})

    def configure(self, changes):
        if not set(changes) <= FIELDS.keys():
            raise ValueError("Неизвестный параметр")
        new = self.c | changes
        validate(new)
        if new["dest"] != self.c["dest"]:
            local_dir(new["dest"])
        old = self.c
        changed = any(old[k] != new[k] for k in ("direct", "bind", "port"))
        if changed and not self.isolated:
            self.path = direct.detect()
            self.route_check = time.monotonic()
        try:
            self.c = new
            if changed:
                self.begin_rebind()
            else:
                self.session.apply_settings(self.connection_settings(new, self.online))
            self.set_window()
            for k in self.handles:
                self.apply_job(k)
            self.persist()
        except Exception:
            self.c = old
            if changed:
                self.begin_rebind()
                self.finish_rebind()
            else:
                self.session.apply_settings(self.connection_settings(old, self.online))
            self.set_window()
            for k in self.handles:
                self.apply_job(k)
            raise
        if changed:
            self.finish_rebind()

    def begin_rebind(self):
        self.session.pause()
        self.online = False
        self.reconnecting = True
        disabled = self.connection_settings(self.c, False)
        self.session.apply_settings(disabled)
        self.session.apply_settings(network(self.c, self.path) | disabled)
        self.session.reopen_network_sockets(0)

    def finish_rebind(self):
        if not self.available():
            self.reconnecting = False
            return

        actual = self.session.get_settings()
        expected = network(self.c, self.path) | self.extra
        if any(actual[k] != expected[k] for k in ("listen_interfaces", "outgoing_interfaces")):
            return
        if any(h.status().num_peers for h in self.handles.values()):
            return
        if not self.session.is_listening():
            return
        self.session.apply_settings(self.connection_settings(self.c, True))
        self.session.resume()
        self.online = True
        self.reconnecting = False

    @property
    def effective_ip(self):
        return self.path.ip if self.c["direct"] else self.c["bind"]

    def available(self):
        if self.c["direct"]:
            return bool(self.path.ip)
        return not self.c["bind"] or self.c["bind"] in dict(interfaces())

    def persist(self):
        recovery.store(self.db, self.c)

    def add(self, p, key=None, category="", paused=False):
        restore = key is not None
        key = key or uuid.uuid4().hex
        if restore and key not in self.jobs:
            paused = bool(p.flags & F.paused)
        p.save_path = str(local_dir(p.save_path))
        if p.renamed_files or p.part_file_dir:
            raise ValueError("Переименованные пути не поддерживаются")
        if p.ti:
            inspect_files(p.ti, p.save_path)
        clean(p)
        if p.ti and p.ti.priv():
            p.flags |= F.disable_dht
        if not self.c["pex"]:
            p.flags |= F.disable_pex
        else:
            p.flags &= ~F.disable_pex
        p.flags |= F.paused
        if not p.ti:
            p.flags |= F.default_dont_download | F.upload_mode
        initial = None if restore else bytes(lt.write_resume_data_buf(p))
        h = self.session.add_torrent(p)
        self.handles[key] = h
        j = self.jobs.setdefault(
            key,
            dict(
                category=category,
                paused=paused,
                review=not bool(p.ti),
                tag="",
                seq=self.c["new_seq"] and not restore,
                down=0,
                up=0,
                force=False,
                ratio=0,
                alias="",
            ),
        )
        j.setdefault("stopped", False)
        j["hashes"] = identity(p)
        if restore and self.c["pause_start"]:
            j["paused"] = True
        path = self.folder / (key + ".resume")
        try:
            if not p.ti:
                j["review"] = True
            self.apply_job(key)
            if not restore:
                recovery.checkpoint(path, initial)
                self.persist()
        except Exception:
            self.session.remove_torrent(self.handles.pop(key))
            if not restore:
                self.jobs.pop(key, None)
                path.unlink(missing_ok=True)
                path.with_suffix(".resume.bak").unlink(missing_ok=True)
            raise
        status = h.status()
        prior = j.get("traffic", [0, 0])
        self.transfer_base[key] = [
            max(prior[0], status.all_time_download),
            max(prior[1], status.all_time_upload),
        ]
        self.totals(key, status, initial=True)
        if not restore or key in self.repair:
            self.save(key)
        return key

    def totals(self, k, status, initial=False):
        j = self.jobs[k]
        down, up = j.get("traffic", [0, 0])
        a, b = self.transfer_base[k]
        j["traffic"] = [
            max(down, status.all_time_download, a + status.total_payload_download),
            max(up, status.all_time_upload, b + status.total_payload_upload),
        ]
        if not initial:
            records.sample(j, status, [down, up], j["traffic"])
        return j["traffic"]

    def apply_job(self, k):
        h, j = self.handles[k], self.jobs[k]
        h.set_max_connections(self.c["per_job"] or -1)
        h.set_max_uploads(self.c["per_upload"] or -1)
        h.set_download_limit(j["down"] * 1024)
        h.set_upload_limit(j["up"] * 1024)
        (h.set_flags if j["seq"] else h.unset_flags)(F.sequential_download)
        (h.unset_flags if self.c["pex"] else h.set_flags)(F.disable_pex)

    def control(self, k, op, bulk=False):
        j, h = self.jobs[k], self.handles[k]
        self.totals(k, h.status())
        if op in ("halt", "pause"):
            self.icon_first.release(k, h)
            self.checks.discard(k)
            h.unset_flags(F.stop_when_ready)
        if op == "halt":
            j.update(stopped=True, paused=True, force=False)
            h.pause()
            h.flush_cache()
        elif op == "pause":
            j["paused"] = True
            h.pause()
        elif op in ("resume", "force_start"):
            if bulk and j.get("stopped"):
                return
            if h.torrent_file():
                inspect_files(h.torrent_file(), h.status().save_path)
            if j.get("moving"):
                raise ValueError(
                    "Перенос прерван. Проверьте расположение данных и выполните перепроверку."
                )
            self.errors.pop(k, None)
            h.clear_error()
            j.update(stopped=False, paused=False, force=j["force"] if bulk else op == "force_start")
        else:
            raise ValueError(op)

    def approve(self, k, priorities):
        h = self.handles[k]
        inspect_files(h.torrent_file(), h.status().save_path)
        if len(priorities) != h.torrent_file().num_files() or not any(priorities):
            raise ValueError("Выберите хотя бы один файл")
        self.set_priorities(k, priorities)
        h.unset_flags(F.default_dont_download | F.upload_mode)
        self.jobs[k]["review"] = False
        self.persist()
        self.save(k)

    def set_priorities(self, k, priorities):
        h = self.handles[k]
        self.icon_first.release(k, h)
        h.prioritize_files(priorities)

    def write_snapshot(self, k, params):
        path = self.folder / (k + ".resume")
        repair = k in self.repair
        if params.ti and not params.have_pieces and self.handles[k].status().state in (
            lt.torrent_status.checking_resume_data, lt.torrent_status.checking_files
        ):
            previous = path.with_suffix(".resume.bak") if repair else path
            try:
                saved = read_task(previous, self.jobs[k]["hashes"])
            except (RuntimeError, ValueError, OSError, OverflowError):
                saved = None
            if (saved and saved.have_pieces and saved.save_path == params.save_path
                    and saved.file_priorities == params.file_priorities):
                if repair:
                    recovery.checkpoint(path, previous.read_bytes(), True)
                return
        recovery.checkpoint(path, lt.write_resume_data_buf(params), repair)

    def save(self, k):
        if k in self.saving:
            self.again.add(k)
            return
        self.icon_first.snapshot(k)
        self.handles[k].save_resume_data(lt.save_resume_flags_t.save_info_dict)
        self.saving.add(k)

    def events(self):
        rev = {h: k for k, h in self.handles.items()}
        for a in self.session.pop_alerts():
            if isinstance(a, lt.session_stats_alert):
                self.traffic = (
                    a.values["net.recv_payload_bytes"],
                    a.values["net.sent_payload_bytes"],
                )
                if self.c["adaptive"]:
                    self.ctrl.sample(a.values)
                continue
            k = rev.get(getattr(a, "handle", None))
            if not k:
                continue
            if isinstance(a, lt.torrent_checked_alert) and k in self.checks.active:
                self.checks.discard(k)
                self.jobs[k].pop("moving", None)
                if self.jobs[k]["paused"] or self.jobs[k]["review"]:
                    a.handle.pause()
                a.handle.unset_flags(F.stop_when_ready)
                self.save(k)
                self.messages.append("Проверка завершена")
            if isinstance(a, (lt.save_resume_data_alert, lt.save_resume_data_failed_alert)):
                self.saving.discard(k)
                if isinstance(a, lt.save_resume_data_alert):
                    try:
                        params = a.params
                        self.icon_first.clean_snapshot(k, params)
                        self.write_snapshot(k, params)
                        self.repair.discard(k)
                        self.unsaved.discard(k)
                        if self.jobs[k].get("moving") and Path(self.jobs[k]["moving"]) == Path(
                            a.params.save_path
                        ):
                            self.jobs[k].pop("moving")
                            self.persist()
                    except OSError as exc:
                        self.unsaved.add(k)
                        self.messages.append("Не удалось записать прогресс " + k + " — " + str(exc))
                else:
                    self.unsaved.add(k)
                    self.messages.append("Ошибка сохранения задачи " + k)
                if k in self.again:
                    self.again.remove(k)
                    self.save(k)
            elif isinstance(
                a, (lt.file_error_alert, lt.torrent_error_alert, lt.storage_moved_failed_alert)
            ):
                if isinstance(a, lt.storage_moved_failed_alert):
                    self.relinks.discard(k)
                    self.jobs[k].pop("moving", None)
                self.checks.discard(k)
                self.errors[k] = a.error.message()
                self.jobs[k]["paused"] = True
                self.messages.append(self.errors[k])
            elif isinstance(
                a, (lt.metadata_received_alert, lt.storage_moved_alert, lt.torrent_finished_alert)
            ):
                if isinstance(a, lt.storage_moved_alert) and k in self.relinks:
                    self.relinks.discard(k)
                    self.checks.request(k)
                if isinstance(a, lt.metadata_received_alert):
                    ids = a.handle.info_hashes()
                    self.jobs[k]["hashes"] = [
                        str(v) for v, ok in ((ids.v1, ids.has_v1()), (ids.v2, ids.has_v2())) if ok
                    ]
                if isinstance(a, lt.metadata_received_alert) and self.jobs[k]["review"]:
                    a.handle.pause()
                    self.messages.append("Метаданные получены. Подтвердите выбор файлов.")
                if isinstance(a, lt.torrent_finished_alert) and not self.jobs[k]["review"]:
                    self.completed.append(k)
                self.save(k)

    def remove(self, k):
        return self.remove_many([k])

    def remove_many(self, keys, plan=None):
        import removal

        keys = tuple(dict.fromkeys(keys))
        if not keys:
            return []
        if plan is not None and (plan.keys != keys or removal.preview(self, keys) != plan):
            raise ValueError(
                "Состав файлов изменился. Откройте удаление ещё раз и проверьте список."
            )
        handles = {k: self.handles[k] for k in keys}
        counters = list(self.c.get("removed_traffic", [0, 0]))
        for k, h in handles.items():
            down, up = self.totals(k, h.status())
            counters[0] += down
            counters[1] += up

        pending = list(dict.fromkeys([*self.c.get("removed_pending", []), *keys]))
        approved = {k for k in keys if not self.jobs[k]["review"]}
        jobs = {k: v for k, v in self.jobs.items() if k not in handles}
        new = (
            self.c
            | records.archive(self, keys)
            | dict(jobs=jobs, removed_traffic=counters, removed_pending=pending)
        )
        recovery.store(self.db, new)
        self.c.update(new)
        self.jobs = jobs
        for k, h in handles.items():
            if plan is not None and plan.files and k in approved:
                self.session.remove_torrent(h, lt.session.delete_partfile)
            else:
                self.session.remove_torrent(h)
            self.handles.pop(k)
            self.icon_first.removed(k)
            self.checks.discard(k)
            self.transfer_base.pop(k, None)
            self.unsaved.discard(k)
            self.repair.discard(k)
            self.saving.discard(k)
            self.again.discard(k)
            self.errors.pop(k, None)
        self.c["removed_pending"] = []
        for k in pending:
            if not re.fullmatch("[a-f0-9]{32}", k):
                continue
            try:
                for suffix in (".resume.bak", ".resume"):
                    (self.folder / (k + suffix)).unlink(missing_ok=True)
            except OSError:
                self.c["removed_pending"].append(k)
                self.messages.append("Не удалось очистить снимок удалённой задачи")
        try:
            self.persist()
        except OSError:
            self.messages.append("Очистка записей будет завершена позже.")
        return removal.erase(plan) if plan is not None else []

    def refresh_route(self, path):
        changed = self.c["direct"] and (path.ip, path.adapter) != (self.path.ip, self.path.adapter)
        self.path = path
        if changed or (not self.reconnecting and self.available() != self.online):
            self.begin_rebind()
        if self.reconnecting:
            self.finish_rebind()

    def update(self):
        self.events()
        now = time.monotonic()
        if not self.isolated and now - self.route_check >= (0.8 if self.c["direct"] else 4):
            self.route_check = now
            self.refresh_route(direct.detect())
        else:
            self.refresh_route(self.path)
        ok = self.online
        self.alt, rates = speed(self.c, time.localtime().tm_hour)
        rates = self.gov.update(
            self.c | {"bind": self.effective_ip} if self.c["direct"] else self.c,
            rates,
            ok,
            self.traffic,
            now,
        )
        if rates != self.rates:
            self.session.apply_settings(rates)
            self.rates = rates
        self.session.post_session_stats()
        slots = [self.c["downloads"], self.c["seeds"]]
        result = {}
        free = {}
        if ok:
            self.checks.tick(self)
        statuses = {k: self.handles[k].status() for k in self.jobs if k in self.handles}
        for k in self.rotation.order(
            self.jobs, statuses, self.c["stall_seconds"], time.monotonic(), self.c["slow_kib"]
        ):
            h, j, s = self.handles[k], self.jobs[k], statuses[k]
            self.totals(k, s)
            if k in self.checks.active or k in self.checks.waiting:
                self.icon_first.release(k, h)
                if k in self.checks.waiting and not s.paused:
                    h.pause()
                result[k] = (s, "Проверка" if k in self.checks.active else "В очереди")
                continue
            category = int(s.is_finished and s.has_metadata)
            cap = j["ratio"] or self.c["ratio"]
            timed = (
                self.c["seed_minutes"]
                and s.is_seeding
                and s.seeding_duration.total_seconds() >= 60 * self.c["seed_minutes"]
            )
            ratio_hit = (
                cap and s.all_time_download and s.all_time_upload >= cap * s.all_time_download
            )
            if (
                category
                and not j["review"]
                and (timed or ratio_hit)
                and not j["paused"]
                and not j["force"]
            ):
                j["paused"] = True
                self.persist()
                self.messages.append(
                    "Достигнут лимит времени раздачи" if timed else "Достигнут рейтинг раздачи"
                )
            reason = ""
            if j.get("stopped"):
                reason = "Остановлено"
            elif s.errc.value() or k in self.errors:
                reason = "Ошибка"
            elif not ok:
                reason = "Нет интерфейса"
            elif j["review"] and s.has_metadata:
                reason = "Выбор файлов"
            elif j["paused"] or self.gov.hold:
                reason = "Пауза"
            elif not category and self.c["reserve"]:
                import shutil

                drive = Path(s.save_path).anchor
                if drive not in free:
                    try:
                        free[drive] = shutil.disk_usage(drive).free
                    except OSError:
                        free[drive] = 0
                if free[drive] < self.c["reserve"] * 1024 * MiB:
                    reason = "Мало места"
            if not reason and not j["force"] and slots[category] == 0:
                reason = "В очереди"
            if not reason and not j["force"]:
                slots[category] -= 1
            if s.has_metadata and not j["review"]:
                self.icon_first.update(k, h, not reason and not category and not j.get("moving"))
            if reason and not s.paused:
                h.pause()
            elif not reason and s.paused and ok:
                self.transfer_base[k] = [
                    j["traffic"][0] - s.total_payload_download,
                    j["traffic"][1] - s.total_payload_upload,
                ]
                h.resume()
            state = [
                "Ожидание",
                "Проверка",
                "Метаданные",
                "Загрузка",
                "Готово",
                "Раздача",
                "Подготовка",
                "Проверка",
            ][int(s.state)]
            result[k] = (s, reason or state)
        if time.monotonic() - self.last > self.c["save_seconds"]:
            for k, h in self.handles.items():
                if k in self.unsaved or h.need_save_resume_data():
                    self.save(k)
            self.last = time.monotonic()
            try:
                self.persist()
            except OSError as exc:
                self.messages.append("Настройки не сохранены — " + str(exc))
        return {k: result[k] for k in statuses}

    def shutdown(self):
        for k, h in self.handles.items():
            self.totals(k, h.status())
        self.persist()
        self.session.pause()
        for k in self.handles:
            self.save(k)
        deadline = time.monotonic() + 8
        while self.saving and time.monotonic() < deadline:
            self.events()
            time.sleep(0.015)
        if self.saving or self.unsaved:
            if self.online:
                self.session.resume()
            raise RuntimeError("Не все задачи успели сохраниться")
        self.lock.close()
