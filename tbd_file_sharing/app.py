import argparse
import json
import platform
import shutil
import socket
import subprocess
import threading
from pathlib import Path

import iroh
import webview

from tbd_file_sharing import identity
from tbd_file_sharing.node import Node

FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist" / "index.html"
DEV_SERVER = "http://localhost:5173"


def short_id(full_id: str) -> str:
    return f"{full_id[:8]}…{full_id[-4:]}"


def parse_address(text: str) -> iroh.EndpointAddr:
    text = text.strip()
    if text.startswith("endpoint"):
        return iroh.EndpointTicket.from_string(text).endpoint_addr()
    return iroh.EndpointAddr(iroh.EndpointId.from_string(text), None, [])


def clipboard_command() -> list[str] | None:
    system = platform.system()
    if system == "Darwin":
        return ["pbcopy"]
    if system == "Windows":
        return ["clip"]
    if shutil.which("wl-copy"):
        return ["wl-copy"]
    if shutil.which("xclip"):
        return ["xclip", "-selection", "clipboard"]
    return None


def describe_status(path: str | None) -> str:
    if path is None:
        return "Connected"
    if path.startswith("direct"):
        return "Direct connection"
    if path.startswith("relayed"):
        return "Using relay"
    return "Connected"


class Api:
    def __init__(self, key: iroh.SecretKey, node: Node):
        self._key = key
        self._node = node
        # TODO: save trusted devices and settings in SQLCipher so they survive a restart (TrustedConnection entity).
        self._contacts = {}
        self._settings = {"auto_accept": True, "save_dir": "Downloads"}
        self._window = None

    def _attach_window(self, window):
        self._window = window

    def _emit(self, name: str, payload: dict):
        if self._window is None:
            return
        if "id" in payload:
            contact_name = self._contacts.get(payload["id"], {}).get("name")
            payload = {**payload, "short_id": short_id(payload["id"]), "contact_name": contact_name}
        detail = json.dumps({"name": name, **payload})
        script = f"window.dispatchEvent(new CustomEvent('punchdrop', {{ detail: {detail} }}))"
        threading.Thread(target=self._evaluate, args=(script,), daemon=True).start()

    def _evaluate(self, script: str):
        try:
            self._window.evaluate_js(script)
        except Exception:
            pass

    def get_device(self):
        device_id = str(self._key.public())
        return {
            "name": socket.gethostname().removesuffix(".local"),
            "id": device_id,
            "short_id": short_id(device_id),
            "status": self._node.status,
            "ticket": self._node.ticket(),
        }

    def list_connections(self):
        connections = []
        for device_id, contact in self._contacts.items():
            online = self._node.is_connected(device_id)
            connections.append({
                "id": device_id,
                "short_id": short_id(device_id),
                "name": contact["name"],
                # TODO: learn the real device type (laptop, desktop, phone) from the other device.
                "kind": "desktop",
                "online": online,
                "status": describe_status(self._node.path(device_id)) if online else "Not connected",
            })
        return connections

    def verify_device(self, text):
        try:
            addr = parse_address(text)
        except iroh.IrohError:
            return {"ok": False, "reason": "invalid"}
        device_id = str(addr.id())
        if device_id == str(self._key.public()):
            return {"ok": False, "reason": "self"}
        if self._node.status != "online":
            return {"ok": False, "reason": "offline"}
        try:
            path = self._node.connect(addr)
        except Exception:
            return {"ok": False, "reason": "unreachable"}
        return {
            "ok": True,
            "id": device_id,
            "short_id": short_id(device_id),
            "status": describe_status(path),
            "existing_name": self._contacts.get(device_id, {}).get("name"),
        }

    # TODO: add edit and delete for trusted devices, with confirmation (UC-02, UI-04 and UI-04b).
    def save_connection(self, device_id, nickname):
        self._contacts[device_id] = {"name": nickname.strip() or short_id(device_id)}
        return self.list_connections()

    def copy_text(self, text):
        command = clipboard_command()
        if command is None:
            return False
        try:
            subprocess.run(command, input=str(text).encode(), check=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            return False
        return True

    def get_settings(self):
        return self._settings

    # TODO: actually auto-accept or prompt for incoming transfers based on this setting (UC-04, UC-05).
    # TODO: let the user pick the save folder and use it for received files.
    def set_auto_accept(self, enabled):
        self._settings["auto_accept"] = bool(enabled)
        return self._settings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dev", action="store_true", help="load the Vite dev server instead of the built frontend")
    args = parser.parse_args()

    if not args.dev and not FRONTEND_DIST.exists():
        raise SystemExit("Frontend not built. Run `npm run build` in frontend/, or start with --dev.")

    key = identity.get_private_key()
    api = None
    node = Node(key, on_event=lambda name, payload: api._emit(name, payload))
    api = Api(key, node)
    node.start()

    url = DEV_SERVER if args.dev else str(FRONTEND_DIST)
    window = webview.create_window("PunchDrop", url, js_api=api, width=1100, height=720, min_size=(860, 560))
    api._attach_window(window)
    window.events.closed += node.stop
    webview.start(debug=args.dev, http_server=not args.dev)


if __name__ == "__main__":
    main()
