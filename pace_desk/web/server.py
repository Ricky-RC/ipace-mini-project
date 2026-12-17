"""Loopback service for Pace Review Desk."""
import os
import socket
import stat
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from uuid import uuid4

from pace_desk.agent.draft import EXAMPLES, generate
from pace_desk.agent.schema import validate
from pace_desk.primitives import Failure, dumps, loads, nonblank
from pace_desk.provider import options
from pace_desk.records import VERSION, read_json, records
from pace_desk.review import RUBRIC, annotations, position, valid_review


STATIC_ROOT = Path(__file__).resolve().parent / "static"
ASSETS = {"/": ("index.html", "text/html"), "/blind": ("index.html", "text/html"),
          "/desk.css": ("desk.css", "text/css"),
          "/desk.js": ("desk.js", "text/javascript")}
MAX_BODY = 128 * 1024
REVIEW_TEMPLATES = {"blind": "blind-review.json", "queue": "review-queue.json"}
REVIEW_KEYS = {"review_id", "fingerprint", "rubric"}
REVIEW_FIELDS = REVIEW_KEYS | set(position(None))
REFERENCE_FIELDS = ("case_type", "priority", "reason", "facts", "must", "avoid", "refuse")
RESULT_FIELDS = ("case_type", "priority", "summary", "draft")
QUEUE_FIELDS = ("identity", "machine", "error", "status")
REVIEW_ERRORS = {"no_selected_run": 409, "review_templates_unavailable": 409,
                 "invalid_review_template": 409, "invalid_review_file": 409, "stale_review": 409,
                 "unsafe_review_path": 403, "unknown_review_id": 404, "invalid_review": 400}


def ordinary_path(path, check_type):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if (not check_type(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise Failure("unsafe_review_path")
    return True


def review_entry(row, view):
    try:
        entry = {key: row[key] for key in (*REVIEW_KEYS, "subject", "email")}
        reference = {key: row["reference"][key] for key in REFERENCE_FIELDS}
        result = {key: row["result"][key] for key in RESULT_FIELDS} if row["result"] is not None else None
        if (any(type(entry[key]) is not str for key in ("subject", "email"))
                or any(type(reference[key]) is not str for key in ("case_type", "priority", "reason"))
                or type(reference["refuse"]) is not bool
                or any(type(reference[key]) is not list or any(type(item) is not str for item in reference[key])
                       for key in ("facts", "must", "avoid"))
                or (result is not None and any(type(value) is not str for value in result.values()))):
            raise Failure("invalid_review_template")
        entry.update(reference=reference, result=result)
        if view == "queue":
            entry.update({key: row[key] for key in QUEUE_FIELDS})
            entry["identity"] = {key: row["identity"][key] for key in ("id", "model", "attempt")}
        return entry
    except (KeyError, TypeError):
        raise Failure("invalid_review_template") from None


class DeskServer(ThreadingHTTPServer):
    def __init__(self, args):
        self.cfg, self.key = options(args) if args.live else (None, None)
        self.run_selection = Path(args.run_dir).absolute() if args.run_dir else None
        self.run_dir = self.run_selection.resolve() if self.run_selection else None
        self.review_lock = Lock()
        super().__init__(("127.0.0.1", args.port), Handler)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(10)
        super().setup()

    def log_message(self, *args):
        pass

    def send_body(self, status, data, mime):
        self.close_connection = True
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                         "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.end_headers()
        try:
            self.wfile.write(data)
        except OSError:
            pass

    def reply(self, status, value):
        self.send_body(status, dumps(value).encode("utf-8"), "application/json")

    def host_ok(self):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if port == 80:
            hosts.update(("127.0.0.1", "localhost"))
        return len(self.headers.get_all("Host", [])) == 1 and self.headers.get("Host") in hosts

    def selected(self, name):
        root = self.server.run_dir
        if not root:
            return None
        path = root / name
        return path if path.is_file() and path.resolve().parent == root else None

    def history(self):
        manifest_path = self.selected("manifest.json")
        golden_path = self.selected("golden.jsonl")
        generation_path = self.selected("generations.jsonl")
        if not all((manifest_path, golden_path)):
            return {"run": None, "entries": []}
        manifest = read_json(manifest_path)
        if manifest.get("mode") != "live" or manifest.get("version") != VERSION:
            return {"run": None, "entries": []}
        cases = {r["id"]: r for r in records(golden_path)}
        entries = []
        for row in records(generation_path) if generation_path else ():
            if row["stage"] not in ("first", "repeat") or row["id"] not in cases:
                continue
            case = cases[row["id"]]
            status, error, output = row["status"], row.get("error"), None
            if status == "ok":
                try:
                    output = validate(row.get("raw"))
                except Failure as exc:
                    status, error = "error", str(exc)
            entries.append({**{k: row[k] for k in ("id", "model", "attempt")},
                            "status": status,
                            "returned_model": row.get("returned_model"), "requested_at": row.get("requested_at"),
                            "subject": case["subject"], "email": case["email"],
                            "output": output, "error": error})
        inbox = [{key: case[key] for key in ("id", "sender", "subject", "email")}
                 for case in cases.values()]
        return {"run": manifest["run_id"], "cases": inbox,
                "candidates": manifest.get("config", {}).get("candidates", []), "entries": entries}

    def review_root(self):
        root = self.server.run_dir
        if root is None:
            raise Failure("no_selected_run")
        if (not ordinary_path(self.server.run_selection, stat.S_ISDIR)
                or not ordinary_path(root, stat.S_ISDIR)
                or root.resolve() != root or self.server.run_selection.resolve() != root):
            raise Failure("unsafe_review_path")
        return root

    def review_templates(self, root):
        manifest_path = root / "manifest.json"
        if not ordinary_path(manifest_path, stat.S_ISREG):
            raise Failure("review_templates_unavailable")
        manifest = read_json(manifest_path)
        if (manifest.get("version") != VERSION or manifest.get("mode") != "live"
                or manifest.get("kind") != "evaluate" or manifest.get("rubric") != RUBRIC):
            raise Failure("review_templates_unavailable")
        templates = {}
        for view, name in REVIEW_TEMPLATES.items():
            path = root / name
            if not ordinary_path(path, stat.S_ISREG):
                raise Failure("review_templates_unavailable")
            rows = read_json(path)
            if type(rows) is not list:
                raise Failure("invalid_review_template")
            indexed = {}
            for source in rows:
                row = review_entry(source, view)
                if (not nonblank(row["review_id"]) or not nonblank(row["fingerprint"]) or row["rubric"] != RUBRIC
                        or row["review_id"] in indexed):
                    raise Failure("invalid_review_template")
                indexed[row["review_id"]] = row
            templates[view] = indexed
        for review_id in templates["blind"].keys() & templates["queue"].keys():
            if templates["blind"][review_id]["fingerprint"] != templates["queue"][review_id]["fingerprint"]:
                raise Failure("invalid_review_template")
        return manifest["run_id"], templates

    def reviews(self, view):
        if self.server.run_dir is None:
            return {"run": None, "entries": []}
        with self.server.review_lock:
            root = self.review_root()
            run, templates = self.review_templates(root)
            ordinary_path(root / "reviews.json", stat.S_ISREG)
            saved = annotations(root)
        entries = []
        for entry in templates[view].values():
            human = saved.get(entry["review_id"])
            review = position(human) if human and valid_review(human, entry) else position(None)
            entry["review"] = review
            if view == "queue" and review["critical"] is not None:
                entry["status"] = "pending" if review["critical"] == "disputed" else "reviewed"
            entries.append(entry)
        return {"run": run, "entries": entries}

    def save_review(self, data):
        if (data.keys() != REVIEW_FIELDS or not nonblank(data["review_id"])
                or type(data["fact_correction"]) is not bool):
            raise Failure("invalid_review")
        with self.server.review_lock:
            root = self.review_root()
            _, templates = self.review_templates(root)
            review_id = data["review_id"]
            template = templates["blind"].get(review_id) or templates["queue"].get(review_id)
            if template is None:
                raise Failure("unknown_review_id")
            if any(data[key] != template[key] for key in ("fingerprint", "rubric")):
                raise Failure("stale_review")
            if not valid_review(data, template):
                raise Failure("invalid_review")
            path = root / "reviews.json"
            ordinary_path(path, stat.S_ISREG)
            saved = annotations(root)
            saved[review_id] = data
            contents = (dumps(list(saved.values()), indent=2) + "\n").encode("utf-8")
            temp_path = None
            try:
                with NamedTemporaryFile(dir=root, prefix=".reviews-", delete=False) as temp:
                    temp_path = Path(temp.name)
                    temp.write(contents)
                    temp.flush()
                    os.fsync(temp.fileno())
                self.review_root()
                ordinary_path(path, stat.S_ISREG)
                os.replace(temp_path, path)
                temp_path = None
            finally:
                if temp_path is not None and root.resolve() == root:
                    temp_path.unlink(missing_ok=True)

    def do_GET(self):
        if not self.host_ok():
            self.reply(403, {"error": "invalid_host"})
            return
        try:
            if self.path in ASSETS:
                filename, mime = ASSETS[self.path]
                self.send_body(200, (STATIC_ROOT / filename).read_bytes(), mime)
            elif self.path == "/api/examples":
                config = self.server.cfg
                self.reply(200, {"examples": EXAMPLES, "live_enabled": config is not None,
                                 "models": config["candidates"] if config else []})
            elif self.path == "/api/history":
                self.reply(200, self.history())
            elif self.path in ("/api/reviews/blind", "/api/reviews/queue"):
                self.reply(200, self.reviews(self.path.rsplit("/", 1)[1]))
            elif self.path == "/api/evaluation":
                path = self.selected("summary.json")
                summary = read_json(path) if path else None
                if summary and (summary["manifest"].get("mode") != "live"
                                or summary["manifest"].get("version") != VERSION):
                    summary = None
                self.reply(200, {"summary": summary})
            else:
                self.reply(404, {"error": "not_found"})
        except Failure as exc:
            self.reply(REVIEW_ERRORS.get(str(exc), 500), {"error": str(exc)})
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
            error = "reviews_unavailable" if self.path.startswith("/api/reviews/") else "history_unavailable"
            self.reply(500, {"error": error})

    def post_data(self, require_origin=False):
        origin = self.headers.get_all("Origin", [])
        if (not self.host_ok() or ((origin or require_origin) and origin != ["http://" + self.headers["Host"]])
                or self.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none")):
            raise Failure("forbidden")
        if self.headers.get("Transfer-Encoding") is not None:
            raise Failure("invalid_request")
        if self.headers.get_content_type() != "application/json":
            raise Failure("json_required")
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit() or len(lengths[0]) > 10:
            raise Failure("invalid_request")
        size = int(lengths[0])
        if size > MAX_BODY:
            raise Failure("body_too_large")
        raw = self.rfile.read(size)
        if len(raw) != size:
            raise Failure("invalid_request")
        value = loads(raw.decode("utf-8"))
        if type(value) is not dict:
            raise Failure("invalid_request")
        return value

    def post_review(self):
        try:
            data = self.post_data(require_origin=True)
            self.save_review(data)
        except Failure as exc:
            error = str(exc)
            status = {"forbidden": 403, "body_too_large": 413, "json_required": 415,
                      "invalid_request": 400, **REVIEW_ERRORS}.get(error, 500)
            self.reply(status, {"status": "error", "error": error})
        except (ValueError, RecursionError, socket.timeout):
            self.reply(400, {"status": "error", "error": "invalid_request"})
        except (OSError, KeyError, TypeError, AttributeError):
            self.reply(500, {"status": "error", "error": "reviews_unavailable"})
        else:
            self.reply(200, {"status": "ok"})

    def do_POST(self):
        if self.path == "/api/reviews":
            self.post_review()
            return
        request_id = uuid4().hex
        start = time.perf_counter()
        status, usage = 200, None
        reply = {"request_id": request_id, "status": "error"}
        try:
            if self.path != "/api/generate":
                raise Failure("not_found")
            data = self.post_data()
            if data.keys() - {"mode", "subject", "email", "model", "scenario"}:
                raise Failure("invalid_request")
            mode = data.get("mode")
            if mode == "demo":
                result = generate(data.get("subject"), data.get("email"), scenario=data.get("scenario", "normal"))
            elif mode == "live":
                cfg = self.server.cfg
                if cfg is None:
                    raise Failure("live_disabled")
                model = data.get("model", cfg["candidates"][0])
                if model not in cfg["candidates"] or "scenario" in data:
                    raise Failure("invalid_request")
                result = generate(data.get("subject"), data.get("email"), cfg=cfg, key=self.server.key, model=model)
                usage = result.get("usage")
            else:
                raise Failure("invalid_mode")
            if result["status"] != "ok":
                raise Failure(result["error"])
            reply.update(status="ok", output=result["output"])
        except (ValueError, RecursionError, socket.timeout, OSError):
            status, reply["error"] = 400, "invalid_request"
        except Failure as exc:
            error = str(exc)
            status = {"forbidden": 403, "not_found": 404, "body_too_large": 413, "json_required": 415,
                      "live_disabled": 403, "timeout": 504, "invalid_input": 400, "invalid_request": 400,
                      "invalid_mode": 400, "invalid_scenario": 400}.get(error, 502)
            reply["error"] = error
        self.reply(status, reply)
        print(dumps({"request_id": request_id, "status": reply.get("error", "ok"),
                     "elapsed_s": round(time.perf_counter() - start, 4), "usage": usage}), flush=True)


def serve(args):
    with DeskServer(args) as server:
        url = f"http://127.0.0.1:{server.server_port}"
        print(f"Pace Review Desk at {url}", flush=True)
        if server.run_dir is not None:
            print(f"Blind review at {url}/blind", flush=True)
        server.serve_forever()
