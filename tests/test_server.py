# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
import threading
import unittest
import uuid
from unittest.mock import Mock, patch

import cv2 as cv
import numpy as np
import requests

from pullticker.engine import Engine
from pullticker.obs_control import ObsControl
from pullticker.server import Handler, LocalServer, main
from tests.fixtures import catalog_fixture


class LocalService(unittest.TestCase):
    def setUp(self):
        detector, market = Mock(), Mock()
        detector.cards, detector.coverage = catalog_fixture()
        detector.matcher.mode = "GPU"
        detector.matcher.compute = {"features": "CPU", "search": "GPU"}
        detector.match.return_value = dict(
            card=detector.cards["006"], points=80, quality={}, search="CPU"
        )
        market.sales, market.pop, market.prices, market.ranks, market.status = {}, {}, {}, {}, {}
        market.revision = 1
        self.server = LocalServer(("127.0.0.1", 0), Handler)
        self.server.engine = Engine(detector, market, ":memory:")
        self.addCleanup(self.server.engine.store.db.close)
        self.base = "http://127.0.0.1:" + str(self.server.server_port)
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.client = requests.Session()
        self.addCleanup(self.client.close)
        self.key = str(uuid.uuid4())
        self.client.headers["X-Player"] = self.key

    def test_missing_session_cannot_replace_player_data(self):
        self.client.headers["X-Player"] = "opening"
        url = self.base + "/state?view=restore&player=opening"
        self.assertIsNone(self.client.get(url, timeout=3).json())
        jpeg = cv.imencode(".jpg", np.zeros((540, 556, 3), np.uint8))[1].tobytes()
        result = self.client.post(
            self.base + "/detect",
            data=jpeg,
            timeout=3,
            headers={"Content-Type": "image/jpeg", "X-Video-Time": "1"},
        )
        self.assertEqual(result.status_code, 409)
        self.assertIsNone(self.client.get(url, timeout=3).json())
        self.client.post(
            self.base + "/session",
            json={"op": "init", "db": {"manual": [{"id": "001", "t": 1}]}},
            timeout=3,
        ).raise_for_status()
        restored = self.client.get(url, timeout=3).json()
        self.assertEqual(restored["balance"]["count"], 1)
        compact = self.client.get(url.replace("restore", "overlay"), timeout=3).json()
        self.assertEqual(set(compact), {"balance", "display"})
        self.assertEqual(compact["balance"], restored["balance"])

    @patch("pullticker.obs_bridge.connection")
    @patch("pullticker.obs_bridge.inputs", return_value=["Kamera"])
    @patch("pullticker.obs_bridge.run")
    def test_managed_obs(self, run, inputs, connection):
        self.server.obs = control = ObsControl(self.server.server_port)
        started = threading.Event()

        def capture(args, password, stop, status):
            status("running")
            started.set()
            stop.wait(3)

        run.side_effect = capture

        def send(op, **data):
            return self.client.post(
                self.base + "/obs",
                headers={"Origin": self.base},
                json={"op": op, **data},
                timeout=3,
            ).json()

        self.assertEqual(
            self.client.post(self.base + "/obs", json={"op": "list"}, timeout=3).status_code, 403
        )
        connection.assert_not_called()
        self.assertEqual(send("list", password="test"), {"sources": ["Kamera"]})
        args = dict(source="Kamera", crop="full", password="test")
        send("start", **args)
        self.addCleanup(control.stop.set)
        self.assertTrue(started.wait(1))
        self.assertEqual(control.state(self.key), {"source": "Kamera", "status": "running"})
        self.assertEqual(control.state("other"), {"status": "idle"})
        self.assertEqual(send("start", **args)["status"], "busy")
        self.assertEqual(run.call_args.args[0].player, self.key)
        self.assertEqual(run.call_args.args[0].url, self.base)
        send("stop")
        control.thread.join(1)
        self.assertEqual(control.state(self.key)["status"], "idle")

    def test_backend(self):
        self.assertEqual(
            self.client.get(self.base + "/compute.json", timeout=3).json(),
            {"features": "CPU", "search": "GPU"},
        )
        self.server.engine.action(self.key, {"op": "init"})
        state = self.client.get(self.base + "/state?view=control&player=" + self.key, timeout=3)
        self.assertEqual(state.json()["search"], "GPU")

    def test_frame_and_state(self):
        pic = cv.imencode(".jpg", np.zeros((360, 640, 3), np.uint8))[1].tobytes()

        def send(t, crop="full"):
            return self.client.post(
                self.base + "/frame",
                data=pic,
                headers={"Content-Type": "image/jpeg", "X-Video-Time": t, "X-Crop": crop},
                timeout=3,
            )

        with self.assertLogs(level="WARNING"):
            self.assertEqual(send("nan").status_code, 400)
            self.assertEqual(send("0", "unknown").status_code, 400)
        self.assertIsNone(send("0").json()["card"])
        self.assertEqual(send("0.1").json()["card"]["id"], "006")
        res = self.client.get(self.base + "/state?player=" + self.key, timeout=3).json()
        self.assertEqual(res["display"]["name"], "Glurak-ex")
        self.assertEqual(res["balance"]["count"], 0)
        res = self.client.post(
            self.base + "/session", json={"op": "add", "id": "006", "t": 2}, timeout=3
        )
        self.assertEqual(res.json()["balance"]["count"], 1)
        self.assertEqual(
            self.client.get(self.base + "/catalog.json", timeout=3).json()["006"]["number"], "006"
        )
        self.assertEqual(self.client.get(self.base + "/prices/006", timeout=3).json()["sales"], {})
        self.assertEqual(
            self.client.get(self.base + "/state?player=unknown", timeout=3).status_code, 404
        )

        export = self.client.get(self.base + "/prices.csv", timeout=3)
        self.assertTrue("Charizard ex;Glurak-ex" in export.content.decode("utf-8-sig"))

    def test_wrong_host_never_reaches_session(self):
        self.server.engine.action(self.key, {"op": "init"})
        self.server.engine.action(self.key, {"op": "add", "id": "006", "t": 1})
        for host in ("other.invalid", "127.0.0.1.invalid", "localhost:42"):
            res = self.client.post(
                self.base + "/session", headers={"Host": host}, json={"op": "clear"}, timeout=3
            )
            self.assertEqual(res.status_code, 403)
        local = {"Host": f"localhost:{self.server.server_port}"}
        res = self.client.get(self.base + "/state?player=" + self.key, headers=local, timeout=3)
        self.assertEqual(res.json()["balance"]["count"], 1)

    def test_duplicate_port_fails_before_engine_start(self):
        with (
            patch.dict("os.environ", {"PULLTICKER_PORT": str(self.server.server_port)}),
            patch("pullticker.server.Engine") as engine,
        ):
            with self.assertRaisesRegex(SystemExit, "belegt"):
                main()
            engine.assert_not_called()
