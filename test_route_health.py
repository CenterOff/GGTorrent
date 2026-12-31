import threading
from unittest import TestCase
from unittest.mock import patch, Mock
from types import SimpleNamespace
from networking import route_health as rh
from core import network
from options import DEFAULT


class RouteHealth(TestCase):
    path = rh.direct.Snapshot("192.0.2.4", "Ethernet", "Happ")

    def test_comparison(self):
        row = SimpleNamespace(index=9, alias="Happ")
        denied = PermissionError()
        denied.winerror = 10013
        with (
            patch.object(rh.direct, "route", return_value=(9, "192.0.2.1", 0)),
            patch.object(rh.direct, "adapters", return_value=[row]),
        ):
            for response, expected in [
                ((self.path.ip, 2), "ok"),
                ((self.path.ip, 1), "unknown"),
                (("192.0.2.7", 2), "unknown"),
                (denied, "blocked"),
                (TimeoutError(), "unknown"),
                (PermissionError(), "unknown"),
            ]:
                with patch.object(rh, "address", side_effect=[("192.0.2.1", 1), response]):
                    self.assertEqual(rh.compare(self.path, threading.Event()), expected)
            with patch.object(rh, "address", side_effect=denied):
                self.assertEqual(rh.compare(self.path, threading.Event()), "unknown")
            row.index = 7
            with patch.object(rh, "address") as probe:
                self.assertEqual(rh.compare(self.path, threading.Event()), "unknown")
                probe.assert_not_called()

    def test_monitor(self):
        e = SimpleNamespace(
            c=DEFAULT | dict(direct=True),
            test=True,
            online=True,
            reconnecting=False,
            path=self.path,
            session=Mock(),
        )
        e.session.get_settings.return_value = network(e.c, e.path)
        m = rh.Monitor()
        with patch.object(rh, "compare", return_value="ok") as probe:
            m.tick(e)
            e.test = False
            for key in ("direct", "verify_route"):
                e.c[key] = False
                m.tick(e)
                e.c[key] = True
            self.assertIsNone(m.worker)
            m.tick(e)
            m.worker.join(1)
            m.tick(e)
            self.assertEqual(m.result, "ok")
            probe.assert_called_once()
            e.session.get_settings.return_value["outgoing_interfaces"] = ""
            m.tick(e)
            self.assertEqual(m.result, "unknown")
            e.session.get_settings.return_value = network(e.c, e.path)
            m.tick(e)
            m.worker.join(1)
            e.c["verify_route"] = False
            m.tick(e)
            self.assertEqual(m.result, "unknown")
