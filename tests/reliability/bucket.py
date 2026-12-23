"""A stand-in for Google Cloud Storage, spoken to over HTTP by the real google-cloud-storage library.

STORAGE_EMULATOR_HOST points the library here, so everything between the server's code and the wire is what runs in
production: the library's own retries, its errors, the generation it reads from the reply's headers. The stand-in
models what a folder on disk cannot: a role per bucket, a generation per file with preconditions, slow storage,
outages, and a reply that is lost after the write was saved. Two server processes can share one stand-in.
"""

from __future__ import annotations

import json
import re
import threading
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

# What each role allows (cloud.google.com/storage/docs/access-control/iam-roles). Replacing a file needs both
# storage.objects.create and storage.objects.delete.
ROLES = {
    "none": set(),
    "objectViewer": {"get", "list"},
    "objectCreator": {"create"},
    "objectUser": {"get", "list", "create", "delete"},
}


class _Quiet(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, *_):  # a client that gave up waiting is what several tests are about
        pass


class Bucket:
    """The state of the stand-in. objects: (bucket, name) -> (bytes, generation, metadata)."""

    def __init__(self, roles: dict[str, str]):
        self.roles = dict(roles)
        self.objects: dict[tuple[str, str], tuple[bytes, int, dict]] = {}
        self.calls: Counter = Counter()  # get, list, create, replace, delete
        self.asked: list[tuple[str, str]] = []
        self.latency = 0.0
        self.slow: dict[str, float] = {}  # a name's beginning -> seconds, on top of latency
        self.down = False
        self.lose_replies = 0  # so many writes are saved and then answered with 503
        self.before_write = None  # called with (bucket, name) just before a write is decided
        self.lock = threading.RLock()
        self._generation = 1_700_000_000_000_000
        self._server = _Quiet(("127.0.0.1", 0), _handler(self))
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    def save(self, bucket: str, name: str, body: bytes | str | dict, metadata: dict | None = None) -> int:
        """Put a file there directly, as a person with full rights would."""
        body = json.dumps(body, ensure_ascii=False) if isinstance(body, dict) else body
        with self.lock:
            self._generation += 1
            self.objects[(bucket, name)] = (body.encode() if isinstance(body, str) else body, self._generation, metadata or {})
            return self._generation

    def json(self, bucket: str, name: str) -> dict | None:
        with self.lock:
            hit = self.objects.get((bucket, name))
        return json.loads(hit[0]) if hit else None

    def names(self, bucket: str, prefix: str = "") -> list[str]:
        with self.lock:
            return sorted(n for b, n in self.objects if b == bucket and n.startswith(prefix))


def _handler(world: Bucket):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):
            pass

        def _reply(self, status: int, body: bytes | dict = b"", headers: dict | None = None) -> None:
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(status)
            for k, v in {"Content-Type": "application/json", **(headers or {}), "Content-Length": str(len(data))}.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def _error(self, status: int, message: str) -> None:
            self._reply(status, {"error": {"code": status, "message": message}})

        def _meta(self, bucket: str, name: str) -> dict:
            body, generation, metadata = world.objects[(bucket, name)]
            return {"kind": "storage#object", "name": name, "bucket": bucket, "generation": str(generation),
                    "metageneration": "1", "size": str(len(body)), "metadata": metadata}

        def _wait(self, name: str) -> bool:
            """False if storage is down (already answered)."""
            time.sleep(world.latency + sum(s for start, s in world.slow.items() if name.startswith(start)))
            if world.down:
                self._error(503, "storage is down")
                return False
            return True

        def _allowed(self, bucket: str, *needs: str) -> bool:
            missing = [n for n in needs if n not in ROLES[world.roles.get(bucket, "none")]]
            if missing:
                self._error(403, f"no storage.objects.{missing[0]} access")
            return not missing

        def _route(self) -> tuple[str, str, dict]:
            url = urlsplit(self.path)
            m = re.fullmatch(r"(?:/upload|/download)?/storage/v1/b/([^/]+)/o(?:/(.+))?", url.path)
            assert m, self.path
            return m.group(1), unquote(m.group(2) or ""), {k: v[0] for k, v in parse_qs(url.query).items()}

        def do_GET(self) -> None:
            if "/o" not in urlsplit(self.path).path.removeprefix("/storage/v1/b/"):  # the library asks once, in the
                return self._error(403, "no storage.buckets.get access")  # background, what kind of bucket this is
            bucket, name, q = self._route()
            kind = "get" if name else "list"
            with world.lock:
                world.calls[kind] += 1
                world.asked.append((kind, name or q.get("prefix", "")))
            if not self._wait(name or q.get("prefix", "")) or not self._allowed(bucket, kind):
                return
            with world.lock:
                if not name:
                    names = [n for n in world.names(bucket, q.get("prefix", "")) if n > q.get("pageToken", "")]
                    answer = {"kind": "storage#objects", "items": [self._meta(bucket, n) for n in names[:1000]]}
                    if len(names) > 1000:
                        answer["nextPageToken"] = names[999]
                    return self._reply(200, answer)
                if (bucket, name) not in world.objects:
                    return self._error(404, f"No such object: {bucket}/{name}")
                body, generation, _ = world.objects[(bucket, name)]
                if q.get("alt") == "media":
                    return self._reply(200, body, {"X-Goog-Generation": str(generation), "X-Goog-Metageneration": "1"})
                return self._reply(200, self._meta(bucket, name))

        def do_POST(self) -> None:
            raw = self.rfile.read(int(self.headers["Content-Length"]))
            bucket, _, q = self._route()
            assert q["uploadType"] == "multipart"
            edge = b"--" + re.search(r'boundary="?([^";]+)', self.headers["Content-Type"]).group(1).encode()
            _, head, media, _ = raw.split(edge)
            sent = json.loads(head.split(b"\r\n\r\n", 1)[1])
            body = media.split(b"\r\n\r\n", 1)[1].removesuffix(b"\r\n")
            name = sent.get("name") or q["name"]
            if world.before_write:
                world.before_write(bucket, name)
            if not self._wait(name):
                return
            with world.lock:
                now = world.objects.get((bucket, name))
                world.calls["replace" if now else "create"] += 1
                world.asked.append(("write", name))
                if not self._allowed(bucket, "create", *(["delete"] if now and "ifGenerationMatch" not in q else [])):
                    return
                if "ifGenerationMatch" in q and int(q["ifGenerationMatch"]) != (now[1] if now else 0):
                    return self._error(412, "At least one of the pre-conditions you specified did not hold.")
                if now and not self._allowed(bucket, "delete"):
                    return
                world.save(bucket, name, body, sent.get("metadata"))
                if world.lose_replies > 0:
                    world.lose_replies -= 1
                    return self._error(503, "the reply was lost")
                return self._reply(200, self._meta(bucket, name))

        def do_DELETE(self) -> None:
            bucket, name, q = self._route()
            with world.lock:
                world.calls["delete"] += 1
                world.asked.append(("delete", name))
            if not self._wait(name) or not self._allowed(bucket, "delete"):
                return
            with world.lock:
                now = world.objects.get((bucket, name))
                if now is None:
                    return self._error(404, "No such object")
                if "ifGenerationMatch" in q and int(q["ifGenerationMatch"]) != now[1]:
                    return self._error(412, "At least one of the pre-conditions you specified did not hold.")
                del world.objects[(bucket, name)]
                return self._reply(204)

    return Handler
