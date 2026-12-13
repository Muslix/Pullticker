# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Manage one local OBS capture per server. Credentials never enter the ledger."""

import logging
import threading
from types import SimpleNamespace

from websockets.exceptions import WebSocketException

from pullticker import obs_bridge
from pullticker.sources import PROFILES


class ObsControl:
    def __init__(self, port):
        self.url = f"http://127.0.0.1:{port}"
        self.lock = threading.Lock()
        self.thread = None
        self.stop = threading.Event()
        self.player = self.source = None
        self.status = "idle"

    def state(self, player):
        if self.player != player:
            return {"status": "idle"}
        if self.status == "stopping" and not self.thread.is_alive():
            return {"status": "idle"}
        return {"status": self.status, "source": self.source}

    def update(self, status):
        if not self.stop.is_set():
            self.status = status

    def capture(self, args, password):
        try:
            obs_bridge.run(args, password, self.stop, self.update)
        except (OSError, ValueError, WebSocketException, KeyError):
            self.update("failed")
        except Exception:
            self.update("failed")
            logging.exception("OBS capture failed")
        finally:
            if self.stop.is_set():
                self.status = "idle"

    def action(self, player, data):
        op = data["op"]
        password = data.get("password", "")
        if not isinstance(password, str):
            raise ValueError("Invalid password")
        if op == "list":
            try:
                with obs_bridge.connection("ws://127.0.0.1:4455", password) as socket:
                    return {"sources": obs_bridge.inputs(socket)}
            except (OSError, WebSocketException, ValueError, KeyError):
                return {"status": "failed"}
        with self.lock:
            if op == "stop" and player == self.player:
                self.status = "stopping"
                self.stop.set()
                if not self.thread.is_alive():
                    self.status = "idle"
                return self.state(player)
            if op != "start" or data["crop"] not in PROFILES:
                raise ValueError("Invalid OBS operation")
            if self.thread and self.thread.is_alive():
                return {"status": "busy"}
            source = data["source"]
            if not isinstance(source, str) or not source.strip():
                raise ValueError("Invalid source")
            args = SimpleNamespace(
                obs_host="127.0.0.1",
                obs_port=4455,
                list=False,
                frames=0,
                url=self.url,
                player=player,
                source=source,
                crop=data["crop"],
                width=1280,
                fps=10,
            )
            self.stop.clear()
            self.player, self.source, self.status = player, source, "starting"
            self.thread = threading.Thread(target=self.capture, args=(args, password), daemon=True)
            self.thread.start()
            return self.state(player)
