from unittest import TestCase
from unittest.mock import patch
import tempfile
from core import *


class CoreTest(TestCase):
    def test_dialog_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = local_dir(tmp)
            self.assertEqual(local_dir(directory), directory)
            for path in (Path("relative"), Path("//example.org/share/folder")):
                with self.assertRaises(ValueError):
                    local_dir(path)

    def test_schedule(self):
        c = DEFAULT | dict(schedule=True, start=20, end=6)
        for t in (0, 5, 20, 23):
            self.assertTrue(speed(c, t)[0])
        for t in (6, 12, 19):
            self.assertFalse(speed(c, t)[0])

    def test_tracker(self):
        for s in (
            "https://localhost/a",
            "http://[::1]/",
            "file:///c:/evil",
            "http://192.168.10.1",
            "http://169.254.169.254/a",
            "ftp://a.b",
            "https://user@a.b",
        ):
            self.assertFalse(valid_tracker(s))
        self.assertTrue(valid_tracker("udp://example.org:6969/announce"))

    def test_input(self):
        p = parse(
            "magnet:?xt=urn:btih:"
            + "1" * 40
            + "&tr=http://127.0.0.1/a&ws=https://example.com/&x.pe=127.0.0.1:8000"
        )
        clean(p)
        self.assertFalse(p.peers or p.trackers or p.url_seeds or p.http_seeds)
        with tempfile.TemporaryDirectory() as tmp:

            class Layout:
                def layout(self):
                    return self

                def num_files(self):
                    return 1

                def file_flags(self, i):
                    return 0

                flag_pad_file = 1
                flag_symlink = 8

                def file_path(self, i):
                    return self.path

                def file_size(self, i):
                    return 4

            fs = Layout()
            for fs.path in (
                "../outside",
                "C:\\Windows\\a",
                "NUL",
                "a:evil",
                "a\u202eb.txt",
                "\\\\example.org\\share\\a",
            ):
                with self.assertRaises(ValueError):
                    inspect_files(fs, tmp)
            fs.path = "foo.exe"
            self.assertEqual(inspect_files(fs, tmp), [(0, "foo.exe", 4)])

    def test_no_interface(self):
        with tempfile.TemporaryDirectory() as tmp:
            e = Engine(Path(tmp), True)
            try:
                e.c["bind"] = "192.0.2.1"
                e.update()
                self.assertTrue(e.session.is_paused())
                net = e.session.get_settings()
                self.assertFalse(
                    any(
                        net[k]
                        for k in (
                            "enable_dht",
                            "enable_outgoing_tcp",
                            "enable_outgoing_utp",
                            "enable_incoming_tcp",
                            "enable_incoming_utp",
                        )
                    )
                )
                e.c["bind"] = ""
                e.update()
                self.assertFalse(e.session.is_paused())
            finally:
                e.shutdown()

    def test_real_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(DEFAULT, dict(dht=False)):
                e = Engine(Path(tmp))
            try:
                f = e.session.get_ip_filter()
                self.assertTrue(f.access("127.0.0.1"))
                self.assertTrue(f.access("192.168.5.1"))
                self.assertFalse(f.access("1.1.1.1"))
                s = e.session.get_settings()
                self.assertFalse(s["enable_upnp"] or s["enable_natpmp"] or s["enable_lsd"])
                self.assertTrue(s["validate_https_trackers"] and s["ssrf_mitigation"])
            finally:
                e.shutdown()
