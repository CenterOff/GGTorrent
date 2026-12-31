from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
import tempfile
from networking import direct
from core import Engine, network, lt
from options import DEFAULT
from client import Preferences, QApplication


def row(index, label, physical=False, kind=6):
    return SimpleNamespace(index=index, alias=label, description="", flags=int(physical), kind=kind)


class DirectMode(TestCase):
    def test_happ_and_physical_link(self):
        rows = [row(9, "happ-xray", kind=53), row(10, "Hyper-V"), row(1, "Ethernet", True)]

        def route(target, index=0, source=None):
            if index == 1 or source == "192.0.2.4":
                return (1, "192.0.2.4", 0)
            return (9, "198.51.100.1", 0)

        with (
            patch.object(direct, "adapters", return_value=rows),
            patch.object(direct, "route", side_effect=route),
        ):
            self.assertEqual(direct.detect(), direct.Snapshot("192.0.2.4", "Ethernet", "happ-xray"))

    def test_redirected_or_unavailable(self):
        with (
            patch.object(direct, "adapters", return_value=[row(1, "Ethernet", True)]),
            patch.object(
                direct,
                "route",
                side_effect=lambda dst, index=0, source=None: (index or 9, "192.0.2.4", 0),
            ),
        ):
            self.assertFalse(direct.detect().ip)
        with patch.object(direct, "route", side_effect=OSError):
            self.assertFalse(direct.detect().known)
        self.assertEqual(network(DEFAULT | dict(direct=True))["listen_interfaces"], "127.0.0.1:0")

    def test_binding_and_disconnect(self):
        c = DEFAULT | dict(direct=True, bind="192.0.2.2", port=15000)
        cfg = network(c, direct.Snapshot("192.0.2.1", "Ethernet", "Happ"))
        self.assertEqual(cfg["outgoing_interfaces"], "192.0.2.1")
        self.assertEqual(cfg["listen_interfaces"], "192.0.2.1:15000")
        self.assertEqual(network(c | dict(direct=False))["outgoing_interfaces"], "192.0.2.2")
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(DEFAULT, dict(direct=True, dht=False)),
        ):
            e = Engine(Path(tmp), True)
            try:
                self.assertTrue(e.session.is_paused())

                e.extra.pop("listen_interfaces")
                e.extra.pop("outgoing_interfaces")
                e.refresh_route(direct.Snapshot("127.0.0.2", "Ethernet", "Happ"))
                self.assertFalse(e.session.is_paused())
                self.assertEqual(e.session.get_settings()["outgoing_interfaces"], "127.0.0.2")
                e.refresh_route(direct.Snapshot(vpn="Happ"))
                self.assertTrue(e.session.is_paused())
                actual = e.session.get_settings()
                self.assertEqual(actual["listen_interfaces"], "127.0.0.1:0")
                self.assertFalse(
                    actual["enable_outgoing_tcp"]
                    or actual["enable_outgoing_utp"]
                    or actual["enable_dht"]
                )
                e.refresh_route(direct.Snapshot("127.0.0.3", "Wi-Fi"))
                self.assertFalse(e.session.is_paused())
                self.assertEqual(e.session.get_settings()["outgoing_interfaces"], "127.0.0.3")
                e.extra.update(listen_interfaces="127.0.0.1:0", outgoing_interfaces="127.0.0.1")
                e.configure(dict(direct=False))
                self.assertFalse(e.session.is_paused())
                self.assertTrue(e.online)
                self.assertEqual(e.session.get_settings()["outgoing_interfaces"], "127.0.0.1")
            finally:
                e.shutdown()

    def test_apply_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            e = Engine(Path(tmp), True)
            try:
                session = e.session
                with patch.object(e, "persist", side_effect=OSError("disk")):
                    with self.assertRaises(OSError):
                        e.configure({"direct": True})
                self.assertFalse(e.c["direct"])
                self.assertTrue(e.online)
                self.assertFalse(session.is_paused())
                e.configure({"direct": True})
                self.assertTrue(session.is_paused())
                self.assertFalse(e.online)
                e.configure({"direct": False})
                self.assertIs(e.session, session)
                self.assertTrue(e.online)
                self.assertFalse(session.is_paused())
            finally:
                e.shutdown()

    def test_ui(self):
        app = QApplication.instance() or QApplication([])
        with patch.object(
            direct, "detect", return_value=direct.Snapshot("192.0.2.4", "Ethernet", "Happ")
        ):
            d = Preferences(None, DEFAULT, lambda *_: None)
            try:
                self.assertIn("Happ", d.route_note.text())
                self.assertTrue(d.fields["bind"].isEnabled())
                d.write("direct", True)
                self.assertTrue(d.values()["direct"])
                self.assertFalse(d.fields["bind"].isEnabled())
                d.search.setText("VPN")
                self.assertFalse(d.fields["direct"].isHidden())
            finally:
                d.reject()
