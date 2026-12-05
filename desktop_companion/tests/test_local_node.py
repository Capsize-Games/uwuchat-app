"""Checks for finding the UwUChat app on this computer."""

import http.server
import json
import subprocess
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from uwuchat_companion import local_node


def _runnable(folder: Path, name: str) -> Path:
    path = folder / name
    path.write_text("#!/bin/sh\n")
    path.chmod(0o755)
    return path


class DataDirTests(unittest.TestCase):
    def test_linux_default_and_xdg(self):
        home = Path("/home/person")
        self.assertEqual(
            local_node.node_data_dir({}, home, "linux"),
            home / ".local/share/uwuchat/data",
        )
        self.assertEqual(
            local_node.node_data_dir(
                {"XDG_DATA_HOME": "/data"}, home, "linux"),
            Path("/data/uwuchat/data"),
        )

    def test_env_and_other_systems_win_in_order(self):
        home = Path("/home/person")
        env = {"UWUCHAT_LOCAL_NODE_DATA_DIR": "/chosen"}
        self.assertEqual(
            local_node.node_data_dir(env, home, "linux"),
            Path("/chosen"),
        )
        self.assertEqual(
            local_node.node_data_dir({}, home, "darwin"),
            home / "Library/Application Support/UwUChat/data",
        )
        win = {"LOCALAPPDATA": "C:\\Users\\person\\AppData\\Local"}
        self.assertEqual(
            local_node.node_data_dir(win, home, "win32"),
            Path("C:\\Users\\person\\AppData\\Local/UwUChat/data"),
        )


class RecordedPortTests(unittest.TestCase):
    def test_saved_port_is_used_for_default_origin(self):
        with TemporaryDirectory() as folder:
            data = Path(folder)
            (data / "node.json").write_text(
                json.dumps({"port": 9999}))
            self.assertEqual(local_node.recorded_port(data), 9999)
            env = {"UWUCHAT_LOCAL_NODE_DATA_DIR": folder}
            self.assertEqual(
                local_node.default_origin(env),
                "http://127.0.0.1:9999",
            )

    def test_missing_or_bad_file_falls_back_to_8188(self):
        with TemporaryDirectory() as folder:
            data = Path(folder)
            env = {"UWUCHAT_LOCAL_NODE_DATA_DIR": folder}
            self.assertEqual(
                local_node.default_origin(env),
                "http://127.0.0.1:8188",
            )
            for text in ("{bad", "[]", '{"port": "9999"}',
                         '{"port": 0}', '{"port": 70000}',
                         '{"port": true}'):
                (data / "node.json").write_text(text)
                with self.subTest(text=text):
                    self.assertIsNone(
                        local_node.recorded_port(data))


class LoopbackTests(unittest.TestCase):
    def test_only_this_computer_counts_as_local(self):
        for origin in ("http://127.0.0.1:8188",
                       "http://localhost:8188",
                       "http://[::1]:8188"):
            with self.subTest(origin=origin):
                self.assertTrue(local_node.is_loopback_origin(origin))
        for origin in ("https://chat.example",
                       "http://192.168.1.5:8188"):
            with self.subTest(origin=origin):
                self.assertFalse(local_node.is_loopback_origin(origin))


def _handler(body: bytes):
    class _Reply(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            code = 200 if self.path == "/health" else 404
            self.send_response(code)
            self.send_header(
                "Content-Length",
                str(len(body) if code == 200 else 0))
            self.end_headers()
            if code == 200:
                self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            pass

    return _Reply


class NodeIsUpTests(unittest.TestCase):
    def _origin_for(self, body: bytes) -> tuple[str, object]:
        server = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), _handler(body))
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        port = server.server_address[1]
        return f"http://127.0.0.1:{port}", server

    def test_only_a_uwuchat_answer_counts(self):
        good = b'{"status": "healthy", "version": "test"}'
        origin, _ = self._origin_for(good)
        self.assertTrue(local_node.node_is_up(origin))

    def test_foreign_200_answer_does_not_count(self):
        for body in (b"hello, not UwUChat",
                     b'{"status": "healthy"}',
                     b'{"version": "test"}',
                     b"{not json"):
            with self.subTest(body=body):
                origin, _ = self._origin_for(body)
                self.assertFalse(local_node.node_is_up(origin))

    def test_no_answer_does_not_count(self):
        origin, server = self._origin_for(b"{}")
        server.shutdown()
        server.server_close()
        self.assertFalse(local_node.node_is_up(origin))


def _search_places(root: Path) -> tuple[Path, Path, Path, Path]:
    near_dir = root / "near"
    near_dir.mkdir()
    path_dir = root / "onpath"
    path_dir.mkdir()
    near = _runnable(near_dir, "uwuchat-node")
    on_path = _runnable(path_dir, "uwuchat-node")
    return near_dir, near, path_dir, on_path


class LauncherSearchTests(unittest.TestCase):
    def test_env_wins_then_next_to_companion(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            near_dir, near, path_dir, _ = _search_places(root)
            chosen = _runnable(root, "my-node")
            env = {"UWUCHAT_NODE": str(chosen),
                   "PATH": str(path_dir)}
            self.assertEqual(
                local_node.find_node_launcher(env, [near_dir]),
                chosen)
            self.assertEqual(
                local_node.find_node_launcher(
                    {"PATH": str(path_dir)}, [near_dir]),
                near)

    def test_path_is_last_and_missing_means_none(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            _, _, path_dir, on_path = _search_places(root)
            empty = root / "empty"
            empty.mkdir()
            self.assertEqual(
                local_node.find_node_launcher(
                    {"PATH": str(path_dir)}, [empty]),
                on_path)
            self.assertIsNone(local_node.find_node_launcher(
                {"PATH": str(empty)}, [empty]))

    def test_bad_env_value_falls_through_to_neighbour(self):
        with TemporaryDirectory() as folder:
            near_dir = Path(folder)
            near = _runnable(
                near_dir, "UwUChat-LocalNode-0.1.0-x86_64.AppImage")
            env = {"UWUCHAT_NODE": "/no/such/file", "PATH": folder}
            self.assertEqual(
                local_node.find_node_launcher(env, [near_dir]), near)


class LaunchTests(unittest.TestCase):
    def test_launch_is_separate_from_this_window(self):
        with patch.object(local_node.subprocess, "Popen") as popen:
            local_node.launch_node(Path("/apps/uwuchat-node"))
        popen.assert_called_once_with(
            ["/apps/uwuchat-node"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )


if __name__ == "__main__":
    unittest.main()
