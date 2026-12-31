from core import *
from bench import local_settings, add, wait, digest
import tempfile


def until(e, condition, reconnect=None):
    retry = 0
    end = time.monotonic() + 25
    while time.monotonic() < end:
        state = e.update()
        if condition(state):
            return state
        if reconnect and time.monotonic() >= retry:
            reconnect()
            retry = time.monotonic() + 0.5
        time.sleep(0.05)
    raise RuntimeError(
        str(
            [
                (s.name, r, s.errc.message(), s.num_peers, s.num_seeds, s.has_metadata)
                for s, r in state.values()
            ]
        )
        + str(e.messages)
    )


def test(folder, app=None):
    src = folder / "source"
    from locations import create_child, save_path, destination

    src.mkdir()
    dest = create_child(folder, "dest")
    f = src / "тест.bin"
    f.write_bytes(os.urandom(8 * MiB))
    fs = []
    fs.append(lt.create_file_entry(f.name, f.stat().st_size))
    tor = lt.create_torrent(fs, 256 * 1024, lt.create_torrent.v1_only)
    lt.set_piece_hashes(tor, str(src))
    path = folder / "test.torrent"
    path.write_bytes(lt.bencode(tor.generate()))
    ti = parse(str(path)).ti
    seed = lt.session(
        local_settings() | dict(min_reconnect_time=1, out_enc_policy=2, in_enc_policy=2)
    )
    sh = add(seed, ti, src)
    wait(sh, seed)
    e = Engine(folder, True)
    try:
        save_path(e, "Тест", dest, "category")
        p = parse(lt.make_magnet_uri(ti))
        p.save_path = destination(e.c, "тест")
        k = e.add(p, category="Тест")
        h = e.handles[k]
        until(e, lambda r: not r[k][0].paused)
        next_bind = time.monotonic() + 2

        def connect():
            nonlocal next_bind
            if h.status().num_peers:
                return
            if seed.is_listening() and seed.listen_port():
                h.connect_peer(("127.0.0.1", seed.listen_port()))
            elif time.monotonic() >= next_bind:
                seed.apply_settings(local_settings())
                next_bind = time.monotonic() + 2

        until(e, lambda r: r[k][1] == "Выбор файлов", connect)
        assert h.status().total_payload_download == 0 and not (dest / f.name).exists()
        e.approve(k, [4])
        h.set_download_limit(2 * MiB)
        until(e, lambda r: not r[k][0].paused)
        connect()
        if app:
            from client import Client

            w = Client(e)
            w.timer.stop()
            until(e, lambda r: r[k][0].num_seeds > 0, connect)
            w.tick()
            w.table.setCurrentItem(w.rows[k])
            w.tabs.setCurrentIndex(2)
            w.details()
            assert w.peers.topLevelItemCount() > 0
            assert "•" in w.peers.topLevelItem(0).text(0)
            assert int(w.rows[k].text(3).split()[0]) > 0
            w.tray.hide()
            w.deleteLater()
        until(e, lambda r: r[k][0].is_seeding, connect)
        assert digest(f) == digest(dest / f.name)
        e.jobs[k]["paused"] = True
        e.jobs[k]["down"] = 321
        e.update()
    finally:
        e.shutdown()
    del h, e
    e = Engine(folder, True)
    try:
        assert k in e.handles, e.messages
        assert destination(e.c, "Тест") == str(dest)
        assert e.handles[k].status().save_path == str(dest)
        assert e.handles[k].download_limit() == 321 * 1024
        assert e.update()[k][1] == "Пауза"
        e.jobs[k]["paused"] = False
        until(e, lambda r: r[k][0].is_seeding)
        transferred = e.totals(k, e.handles[k].status())[0]
        assert transferred >= f.stat().st_size
        e.remove(k)
        assert e.c["removed_traffic"][0] == transferred
        assert (dest / f.name).exists()
    finally:
        e.shutdown()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        test(Path(tmp))
    print("OK")


def gui(folder, app):
    from client import Client, Files, LocationDialog, Preferences, Qt
    import automation, updater
    from services import subscriptions

    assert updater.certpath().is_file()
    assert (
        subscriptions.parse_feed(
            b"<rss><item><title>x</title><link>https://example.org/a.torrent</link></item></rss>",
            "https://example.org",
        )[0][1]
        == "x"
    )
    e = Engine(folder, True)
    w = Client(e)
    try:
        from unittest.mock import patch

        fs = []
        paths = ["Pack/one/a.exe", "Pack/one/sub/b.cmd", "Pack/two/c.txt", "Pack/two/d.iso"]
        for name in paths:
            f = folder / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(os.urandom(32768))
            fs.append(lt.create_file_entry(name, 32768))
        tor = lt.create_torrent(fs, 16384, lt.create_torrent.v1_only)
        lt.set_piece_hashes(tor, str(folder))
        multi = lt.load_torrent_buffer(lt.bencode(tor.generate()))
        multi.save_path = str(folder / "dest")
        picker = Files(w, multi.ti, multi.save_path)
        assert picker.priorities == [4] * 4
        root = picker.t.topLevelItem(0)
        first = root.child(0)
        first.setCheckState(0, Qt.Unchecked)
        assert picker.priorities == [0, 0, 4, 4] and root.checkState(0) == Qt.PartiallyChecked
        picker.select(False)
        assert not any(picker.priorities)
        picker.select(True)
        assert picker.priorities == [4] * 4
        picker = Files(w, multi.ti, multi.save_path, [7, 1, 0, 4])
        picker.model.folders[("Pack", "two")].setCheckState(0, Qt.Checked)
        assert picker.priorities == [7, 1, 4, 4]
        key = e.add(multi, paused=True)
        w.tick()
        w.table.setCurrentItem(w.rows[key])
        w.tabs.setCurrentIndex(1)
        w.details()
        branch = w.filetree.folders[("Pack", "one")]
        branch.setSelected(True)
        assert w.filetree.selected() == {0, 1}
        w.detail_action(7)
        until(e, lambda _: e.handles[key].get_file_priorities() == [7, 7, 4, 4])
        w.details()
        branch.setCheckState(0, Qt.Unchecked)
        assert w.content_dirty and w.apply_files.isEnabled()
        w.apply_content()
        until(e, lambda _: e.handles[key].get_file_priorities() == [0, 0, 4, 4])
        e.remove(key)
        w.tick()
        w.tabs.setCurrentIndex(0)
        e.c["dest"] = str(folder / "dest")

        def confirm_form(dialog):
            dialog.fields["paused"].setChecked(True)
            return 1

        with (
            patch.object(LocationDialog, "exec", confirm_form),
            patch.object(Files, "exec", lambda dialog: 1),
            patch.object(w, "safe", lambda fn, *args: fn()),
        ):
            from client import QMessageBox

            confirmed = []

            def confirm_history(box):
                assert "истории" in box.text()
                assert box.defaultButton().text() == "Отмена"
                next(b for b in box.buttons() if b.text() == "Скачать снова").click()
                confirmed.append(box.clickedButton().text())

            with patch.object(QMessageBox, "exec", confirm_history):
                w.sources([str(folder / "test.torrent")])
                assert confirmed == ["Скачать снова"]
        (added,) = e.handles
        assert w.rows[added].text(2) == "Пауза"
        assert Path(e.handles[added].status().save_path) == folder / "dest"
        e.remove(added)
        w.tick()
        p = parse(str(folder / "test.torrent"))
        p.save_path = str(folder / "dest")
        p.trackers = ["https://example.org/announce"]
        p.tracker_tiers = [0]
        d = Files(w, p.ti, p.save_path)
        assert d.priorities == [4]
        d.select(False)
        assert not any(d.priorities)
        k = e.add(p, paused=True)
        w.tick()
        w.table.setCurrentItem(w.rows[k])
        for i in range(6):
            w.tabs.setCurrentIndex(i)
            w.details()
        assert w.content.topLevelItemCount() == 1
        assert w.trackers.topLevelItemCount() == 1
        w.tabs.setCurrentIndex(0)
        assert "тест" in w.summary.toPlainText()
        for update in (False, True):
            dialog = automation.Control(w.services, update)
            dialog.show()
            app.processEvents()
            dialog.reject()
        from presentation.channel_ui import art, CURVES

        assert CURVES
        for key in "cs dial-dark dial dota measure-cancel measure-hover measure-press measure-ready meter pad-day pad-dim pad-on pad-warn pad-white pad pointer pubg stop".split():
            assert not art(key).isNull(), key
        prefs = Preferences(w, e.c, w.apply_settings)
        assert prefs.values()["downloads"] == 3
        prefs.nav.setCurrentRow(prefs.speed_index)
        for page in range(3):
            prefs.limits.section(page)
            assert not prefs.grab().isNull()
        prefs.limits.section(0)
        from networking.throughput import Reading

        def fake_meter(ip, progress, cancelled):
            idle = [(12, 21, None)]
            sample = Reading(120, True, [100, 120], (16, 25, None), 2)
            progress(("idle", idle))
            progress(("connect", False, 1, 4, 0))
            progress(("point", False, 120.0, 0.5))
            progress(("down", idle, sample))
            progress(("report", idle, sample, sample))
            return 120.0, 120.0

        ui = prefs.limits
        with patch("bandwidth.measure", fake_meter):
            ui.test.click()
            end = time.monotonic() + 3
            while ui.busy and time.monotonic() < end:
                app.processEvents()
                time.sleep(0.01)
            assert ui.plot.final == (120.0, 120.0) and "12" in ui.details.cells[0].text()
            assert not ui.plot.grab().isNull()
        prefs.reject()
        e.jobs[k].update(category="Видео", tag="Тест,HD")
        w.tick()
        for key in [
            ("status", "Приостановленные"),
            ("Метки", "HD"),
            ("Категории", "Видео"),
            ("Трекеры", "example.org"),
            ("Папки", str(folder / "dest")),
        ]:
            w.sidebar.setCurrentItem(w.sidebar.nodes[key])
            assert not w.rows[k].isHidden(), key
        w.sidebar.setCurrentItem(w.sidebar.nodes["status", "Активные"])
        assert w.rows[k].isHidden()
        w.sidebar.setCurrentItem(w.sidebar.nodes["status", "Все торренты"])
        assert not w.rows[k].isHidden()
        w.search.setText("nonsense")
        assert w.rows[k].isHidden()
        w.search.clear()
        e.c["downloads"] = 1
        keys = []
        for x in ("a", "b"):
            p = parse("magnet:?xt=urn:btih:" + x * 40)
            p.save_path = str(folder / "dest")
            keys.append(e.add(p))
        w.tick()
        assert w.status[keys[1]][1] == "В очереди"
        w.table.setCurrentItem(w.rows[keys[1]])
        w.task("up")
        assert w.status[keys[0]][1] == "В очереди"
        w.task("pause", True)
        assert all(j["paused"] for j in e.jobs.values())
        w.actions["quiet"].trigger()
        assert e.session.get_settings()["download_rate_limit"] == 2048 * 1024
        w.show()
        app.processEvents()
    finally:
        w.quit()
