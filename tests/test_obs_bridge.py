# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
import json
import unittest
from unittest.mock import Mock, patch

from pullticker import obs_bridge as bridge


class OBSBridge(unittest.TestCase):
    def test_powershell_crop(self):
        self.assertEqual(bridge.parse_crop("full"), "full")
        self.assertEqual(
            json.loads(bridge.parse_crop("0.2,0,0.58,1")), dict(x=0.2, y=0, width=0.58, height=1)
        )
        for value in ("0,0,1", "0,0,1,1,1", "0.5,0,1,1"):
            with self.assertRaises(ValueError):
                bridge.parse_crop(value)

    def test_password_challenge(self):
        socket = Mock()
        auth = {"salt": "salt", "challenge": "challenge"}
        socket.recv.side_effect = [
            json.dumps({"op": 0, "d": {"authentication": auth}}),
            '{"op":2}',
        ]
        bridge.identify(socket, "example")
        data = json.loads(socket.send.call_args.args[0])
        self.assertEqual(data["op"], 1)
        self.assertEqual(data["d"]["eventSubscriptions"], 0)
        self.assertEqual(
            data["d"]["authentication"], "99aB3D6Mc8GejkK5DrCl3q5S2LBRLFWUF0d3eWMrxLc="
        )

    @patch("pullticker.obs_bridge.time.monotonic_ns", return_value=125)
    def test_named_source_to_frame(self, _):
        socket, http = Mock(), Mock()
        data = dict(
            requestId="125",
            requestStatus=dict(result=True),
            responseData=dict(imageData="data:image/jpg;base64,/9j/2Q=="),
        )
        socket.recv.return_value = json.dumps(dict(op=7, d=data))
        jpeg = bridge.screenshot(socket, "Kartenkamera", 1280)
        request = json.loads(socket.send.call_args.args[0])["d"]
        self.assertEqual(request["requestType"], "GetSourceScreenshot")
        self.assertEqual(request["requestData"]["sourceName"], "Kartenkamera")
        bridge.forward(http, "http://127.0.0.1:8767", "obs", "full", 12.5, jpeg)
        call = http.post.call_args
        self.assertEqual(call.args[0], "http://127.0.0.1:8767/frame")
        self.assertEqual(call.kwargs["data"], bytes.fromhex("ffd8ffd9"))
        self.assertEqual(
            call.kwargs["headers"],
            {
                "Content-Type": "image/jpeg",
                "X-Player": "obs",
                "X-Crop": "full",
                "X-Video-Time": "12.5",
            },
        )

    @patch("pullticker.obs_bridge.request")
    def test_bad_image(self, request):
        for value in ("data:image/png;base64,abc", "data:image/jpeg;base64,???"):
            request.return_value = {"imageData": value}
            with self.assertRaises(ValueError):
                bridge.screenshot(None, "Karten", 1280)

    @patch("pullticker.obs_bridge.time.sleep")
    @patch("pullticker.obs_bridge.time.monotonic_ns", return_value=125)
    def test_screenshot_recovers(self, clock, sleep):
        socket, http = Mock(), Mock()

        def message(ok, comment):
            data = dict(
                requestId="125",
                requestStatus=dict(result=ok, comment=comment),
                responseData={"imageData": "data:image/jpg;base64,/9j/2Q=="},
            )
            return json.dumps(dict(op=7, d=data))

        socket.recv.side_effect = [
            message(False, "Failed to render"),
            message(False, "not ready"),
            message(True, ""),
        ]
        args = Mock(
            source="Karten",
            url="http://localhost",
            player="obs",
            width=720,
            crop="full",
            fps=10,
            frames=1,
        )
        http.post.return_value.json.return_value = {"state": {"active": None}}
        with patch("builtins.print"):
            bridge.stream(socket, http, args)
        self.assertEqual(socket.send.call_count, 3)
        self.assertEqual(sleep.call_count, 2)
        http.post.assert_called_once()

    def test_unknown_source_is_reported(self):
        socket = Mock()
        with patch("pullticker.obs_bridge.time.monotonic_ns", return_value=1):
            socket.recv.return_value = json.dumps(
                {
                    "op": 7,
                    "d": {
                        "requestId": "1",
                        "requestStatus": {
                            "result": False,
                            "code": 600,
                            "comment": "source missing",
                        },
                    },
                }
            )
            with self.assertRaisesRegex(ValueError, "source missing"):
                bridge.stream(socket, Mock(), Mock(source="none", width=720))
