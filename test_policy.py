from unittest import TestCase
from unittest.mock import patch
from policy import *
from bench import LOCAL


class WindowTest(TestCase):
    def test_bounds_and_stall(self):
        w = native.write_window
        self.assertEqual(w(MiB, 0, 0, 0), MiB)
        self.assertEqual(w(16 * MiB, 2000 * MiB, 0, 0), 16 * MiB)
        self.assertEqual(w(MiB, 100 * MiB, 2 * MiB, 1), MiB)

    def test_network_defaults(self):
        from core import network
        from options import DEFAULT

        cfg = network(DEFAULT)
        for key in ("enable_upnp", "enable_natpmp", "enable_lsd"):
            self.assertFalse(cfg[key], key)
        for key in ("ssrf_mitigation", "validate_https_trackers", "apply_ip_filter_to_trackers"):
            self.assertTrue(cfg[key], key)

    def test_session(self):
        session = lt.session(LOCAL | profile())
        with patch("policy.time.monotonic") as clock:
            clock.return_value = 0
            c = Controller(session)
            for i in range(1, 21):
                clock.return_value = i * 0.5
                c.sample(
                    {
                        "net.recv_payload_bytes": min(i, 6) * 100 * MiB,
                        "disk.queued_write_bytes": 0,
                        "peer.num_peers_down_disk": 0,
                    }
                )
                if i < 4:
                    self.assertEqual(c.window, MiB)
                if i == 6:
                    self.assertEqual(c.window, 8 * MiB)
                self.assertEqual(session.get_settings()["max_queued_disk_bytes"], c.window)
            self.assertEqual(c.window, MiB)
