"""A loopback test relay for synchronizing Java mutations with real llama streams."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from secrets import token_urlsafe, compare_digest
from threading import Event, Thread
from time import monotonic_ns
from urllib.request import Request, build_opener, ProxyHandler

LOOPBACK = build_opener(ProxyHandler({}))


class Relay:
    def __init__(self, model_manager):
        self.manager = model_manager
        self.key = token_urlsafe(24)
        self.reset()

    def reset(self, mode=None):
        self.mode = mode
        self.state = {}
        self.release = Event()


@contextmanager
def model_relay(model_manager, *, timeout_hold_seconds=18):
    relay = Relay(model_manager)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def send_json(self, data, status=200):
            encoded = json.dumps(data).encode()
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)
            except ConnectionError:
                pass

        def authorized(self):
            header = self.headers.get("Authorization", "").encode()
            return compare_digest(header, ("Bearer " + relay.key).encode())

        def do_GET(self):
            if self.path == "/state" and self.authorized():
                self.send_json(dict(relay.state))
            else:
                self.send_json({}, 404)

        def do_POST(self):
            if not self.authorized():
                self.send_json({}, 401)
                return
            if self.path in {"/arm/race", "/arm/kill", "/arm/timeout"}:
                relay.reset(self.path.split("/")[-1])
            elif self.path == "/mutation":
                relay.state["mutation"] = monotonic_ns()
                relay.release.set()
            elif self.path == "/restart":
                relay.manager.restart()
            elif self.path == "/v1/chat/completions":
                self.infer()
                return
            else:
                self.send_json({}, 404)
                return
            self.send_json({})

        def infer(self):
            try:
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                mode = relay.mode
                relay.mode = None
                manager = relay.manager
                headers = {"Content-Type": "application/json", "Authorization": "Bearer " + manager.token}
                if mode:
                    payload["stream"] = True
                request = Request(f"http://127.0.0.1:{manager.port}/v1/chat/completions",
                                  data=json.dumps(payload).encode(), headers=headers)
                pieces = []
                finish_reason = None
                with LOOPBACK.open(request, timeout=20) as upstream:
                    if not mode:
                        self.send_json(json.load(upstream))
                        return
                    for line in upstream:
                        if not line.startswith(b"data: ") or line.strip() == b"data: [DONE]":
                            continue
                        choice = json.loads(line[6:])["choices"][0]
                        piece = choice["delta"].get("content", "")
                        if piece:
                            pieces.append(piece)
                            if "first_token" not in relay.state:
                                relay.state["first_token"] = monotonic_ns()
                                if mode == "kill":
                                    manager.stop_process()
                                    relay.state["killed"] = monotonic_ns()
                                    self.send_json({}, 503)
                                    return
                                if mode == "timeout":
                                    relay.release.wait(timeout_hold_seconds)
                                    self.send_json({}, 503)
                                    return
                                # Keep the model HTTP response in flight until Java mutates the contract or consent.
                                if mode == "race" and not relay.release.wait(8):
                                    self.send_json({}, 503)
                                    return
                        finish_reason = choice["finish_reason"] or finish_reason
                relay.state["stream_read_finished"] = monotonic_ns()
                if not pieces or finish_reason is None:
                    self.send_json({}, 503)
                    return
                self.send_json({"choices": [{"message": {"content": "".join(pieces)},
                                              "finish_reason": finish_reason}]})
            except (OSError, ValueError, KeyError, IndexError):
                self.send_json({}, 503)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield relay.key, server.server_port
        finally:
            relay.release.set()
            server.shutdown()
            thread.join(timeout=3)
