"""Loopback-only product server with same-origin and CSRF protection."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets
import sqlite3
from dataclasses import dataclass, field
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from ..dashboard import markdown_report, results_summary
from ..store import Store
from ..web import Handler
from .database import WorkspaceDB
from .pilot_api import Pilot, evidence_runs
from .platform_api import Platform, read_platform_json
from .service import check_pair, create_case, example_project, export_project, new_project
from .views import GUIDE, case_view, home, page, project_view, report_view

ID = r"([0-9a-f]{32})"


@dataclass
class WorkspaceState:
    database: WorkspaceDB
    pilot: Pilot | None = None
    frontend: Path | None = None
    evidence_dir: Path | None = None
    platform: Platform | None = None
    auth_digest: bytes | None = field(default=None, repr=False)
    csrf: str = field(default_factory=lambda: secrets.token_urlsafe(32))


class WorkspaceServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(
        self,
        port: int,
        database: Path,
        *,
        suite: Path | None = None,
        frontend: Path | None = None,
        evidence_dir: Path | None = None,
        hub_path: Path | None = None,
        workspace_passphrase: str | None = None,
    ):
        pilot = Pilot(suite) if suite is not None and suite.is_file() else None
        if frontend is not None and not (frontend / "index.html").is_file():
            raise ValueError("Frontend not built. Run npm run build inside web/ first.")
        evidence_dir = evidence_dir or database.parent / "evidence"
        digest = None
        if workspace_passphrase is not None:
            if len(workspace_passphrase) < 8 or len(workspace_passphrase) > 256:
                raise ValueError("A local workspace passphrase must contain 8–256 characters.")
            digest = hashlib.sha256(("shruti:" + workspace_passphrase).encode("utf-8")).digest()
        self.state = WorkspaceState(
            database=WorkspaceDB(database),
            pilot=pilot,
            frontend=frontend,
            evidence_dir=evidence_dir,
            platform=Platform(hub_path or database.parent / "hub.sqlite3", evidence_dir),
            auth_digest=digest,
        )
        super().__init__(("127.0.0.1", port), WorkspaceHandler)


class WorkspaceHandler(Handler):
    server: WorkspaceServer
    max_request_size = 65536

    def _headers(self, status=200, typ="text/html; charset=utf-8", length=None):
        self.send_response(status)
        self.send_header("Content-Type", typ)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("X-Frame-Options", "DENY")
        if status == 401:
            self.send_header(
                "WWW-Authenticate", 'Basic realm="Shruti local workspace", charset="UTF-8"'
            )
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; media-src 'self' blob:; "
            "form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.send_header("Permissions-Policy", "camera=(), microphone=(self), geolocation=()")
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.end_headers()

    def _authorized(self):
        digest = self.server.state.auth_digest
        if digest is None:
            return True
        value = self.headers.get("Authorization", "")
        if not value.startswith("Basic ") or len(value) > 2048:
            return False
        try:
            raw = base64.b64decode(value[6:], validate=True)
        except ValueError:
            return False
        return secrets.compare_digest(hashlib.sha256(raw).digest(), digest)

    def _json(self, data, status=200):
        return self._send(
            json.dumps(data, ensure_ascii=False).encode(),
            status,
            typ="application/json; charset=utf-8",
        )

    def _asset(self, route):
        # Only Vite's built index and hashed JS/CSS assets, never arbitrary files.
        root = self.server.state.frontend
        if root is None:
            return self._reject(404)
        if route == "/":
            path, typ = root / "index.html", "text/html; charset=utf-8"
        else:
            match = re.fullmatch(r"/assets/([A-Za-z0-9_.-]+\.(?:js|css))", route)
            if not match:
                return self._reject(404)
            path = root / "assets" / match[1]
            typ = (
                "text/javascript; charset=utf-8"
                if path.suffix == ".js"
                else "text/css; charset=utf-8"
            )
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 8 * 1024 * 1024:
            return self._reject(404)
        return self._send(path.read_bytes(), typ=typ)

    def _reject(self, status=400):
        self._send(
            page(
                "Request unavailable",
                "<h1>Request unavailable.</h1>"
                "<p>Only valid local workspace requests are accepted.</p>"
                '<a class="button" href="/">Return to projects</a>',
            ),
            status,
        )

    def _go(self, path):
        self.send_response(303)
        self.send_header("Location", path)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def do_GET(self):
        if not self._safe_host():
            return self._reject(403)
        if not self._authorized():
            return self._reject(401)
        route = urlsplit(self.path).path
        db = self.server.state.database
        csrf = self.server.state.csrf
        try:
            if route == "/" and self.server.state.frontend is not None:
                return self._asset(route)
            if route.startswith("/assets/"):
                return self._asset(route)
            if route in ("/", "/library"):
                return self._send(home(db.projects(), csrf))
            if route == "/api/studio":
                pilot = self.server.state.pilot
                return self._json(
                    {
                        "mode": "offline",
                        "workspace_lock": self.server.state.auth_digest is not None,
                        "csrf": csrf,
                        "pilot_ready": pilot is not None,
                        "dataset_sha256": pilot.digest if pilot else None,
                        "cases": pilot.public_cases if pilot else [],
                        "saved": db.pilot_check_summary(),
                    }
                )
            if route == "/api/projects":
                return self._json({"projects": db.projects()})
            if m := re.fullmatch(r"/api/projects/" + ID, route):
                try:
                    return self._json(export_project(db, m[1]))
                except LookupError:
                    return self._json({"error": "Project not found."}, 404)
            if route == "/api/hub" or route.startswith("/api/hub/"):
                try:
                    payload, media_type = self.server.state.platform.get(route)
                    if media_type == "json":
                        return self._json(payload)
                    return self._send(payload, typ=media_type)
                except LookupError:
                    return self._json({"error": "Private resource not found."}, 404)
                except ValueError as e:
                    return self._json({"error": str(e)}, 400)
            if route in ("/results.json", "/report.md", "/api/runs"):
                evidence = Store(self.server.state.evidence_dir)
                try:
                    if route == "/api/runs":
                        return self._json(evidence_runs(evidence))
                    report = results_summary(evidence)
                    if route == "/results.json":
                        return self._json(report)
                    return self._send(
                        markdown_report(report).encode("utf-8"), typ="text/markdown; charset=utf-8"
                    )
                finally:
                    evidence.close()
            if m := re.fullmatch(r"/audio/" + ID, route):
                evidence = Store(self.server.state.evidence_dir)
                try:
                    evidence._has_run(m[1])
                    path = evidence.audio / (m[1] + ".wav")
                    if (
                        path.is_symlink()
                        or not path.is_file()
                        or path.stat().st_size > 32 * 1024 * 1024
                    ):
                        return self._reject(404)
                    return self._send(path.read_bytes(), typ="audio/wav")
                except ValueError:
                    return self._reject(404)
                finally:
                    evidence.close()
            if route == "/guide":
                return self._send(page("How it works", GUIDE, active="guide"))
            if route == "/health":
                return self._send(b'{"status":"ready","mode":"offline"}', typ="application/json")
            if m := re.fullmatch(r"/projects/" + ID + r"/export", route):
                p = export_project(db, m[1])
                return self._send(
                    json.dumps(p, ensure_ascii=False, indent=2).encode(),
                    typ="application/json; charset=utf-8",
                )
            if m := re.fullmatch(r"/projects/" + ID + r"/report", route):
                return self._send(report_view(export_project(db, m[1])))
            if m := re.fullmatch(r"/projects/" + ID, route):
                return self._send(project_view(db.project(m[1]), csrf))
            if m := re.fullmatch(r"/cases/" + ID, route):
                return self._send(case_view(db.case(m[1]), db.checks(m[1]), csrf))
            return self._reject(404)
        except LookupError:
            return self._reject(404)
        except (sqlite3.Error, ValueError, OSError):
            return self._reject(500)

    def do_POST(self):
        if not self._safe_host():
            return self._reject(403)
        if not self._authorized():
            return self._reject(401)
        route = urlsplit(self.path).path
        if (
            route == "/api/projects"
            or route.startswith("/api/projects/")
            or route.startswith("/api/cases/")
        ):
            try:
                data = read_platform_json(self, route)
                if any(not isinstance(value, str) for value in data.values()):
                    raise ValueError("Project form values must be text.")
                db = self.server.state.database
                if route == "/api/projects":
                    return self._json({"id": new_project(db, data)})
                if route == "/api/projects/example":
                    return self._json({"id": example_project(db)})
                if m := re.fullmatch(r"/api/projects/" + ID + r"/cases", route):
                    return self._json({"id": create_case(db, m[1], data)})
                if m := re.fullmatch(r"/api/cases/" + ID + r"/checks", route):
                    return self._json({"id": check_pair(db, m[1], data)})
                return self._json({"error": "Project action not found."}, 404)
            except PermissionError as e:
                return self._json({"error": str(e)}, 403)
            except LookupError:
                return self._json({"error": "Project resource not found."}, 404)
            except (ValueError, TypeError, UnicodeError) as e:
                return self._json({"error": str(e)}, 400)
            except (sqlite3.Error, OSError):
                return self._json({"error": "Local storage operation failed."}, 500)
        if route.startswith("/api/hub/"):
            try:
                data = read_platform_json(self, route)
                return self._json(self.server.state.platform.post(route, data))
            except PermissionError as e:
                return self._json({"error": str(e)}, 403)
            except LookupError:
                return self._json({"error": "Private resource not found."}, 404)
            except (ValueError, TypeError, UnicodeError) as e:
                return self._json({"error": str(e)}, 400)
            except (sqlite3.Error, OSError):
                return self._json({"error": "Local storage operation failed."}, 500)
        data = self._read_form()
        if data is None:
            return self._reject(403)
        route = urlsplit(self.path).path
        db = self.server.state.database
        csrf = self.server.state.csrf
        try:
            if route == "/api/check":
                pilot = self.server.state.pilot
                if pilot is None:
                    return self._json({"error": "No local pilot suite configured."}, 503)
                try:
                    return self._json(pilot.check(db, data))
                except ValueError as e:
                    return self._json({"error": str(e)}, 400)
            if route == "/projects":
                return self._go("/projects/" + new_project(db, data))
            if route == "/example":
                return self._go("/projects/" + example_project(db))
            if m := re.fullmatch(r"/projects/" + ID + r"/cases", route):
                try:
                    cid = create_case(db, m[1], data)
                except ValueError as e:
                    return self._send(project_view(db.project(m[1]), csrf, message=str(e)), 400)
                return self._go("/cases/" + cid)
            if m := re.fullmatch(r"/cases/" + ID + r"/checks", route):
                try:
                    check_pair(db, m[1], data)
                except ValueError as e:
                    return self._send(
                        case_view(db.case(m[1]), db.checks(m[1]), csrf, message=str(e)), 400
                    )
                return self._go("/cases/" + m[1])
            return self._reject(404)
        except LookupError:
            return self._reject(404)
        except ValueError:
            return self._reject(400)
        except (sqlite3.Error, OSError):
            return self._reject(500)


def serve(
    port: int,
    database: Path,
    *,
    suite=None,
    frontend=None,
    evidence_dir=None,
    hub_path=None,
    workspace_passphrase=None,
):
    server = WorkspaceServer(
        port,
        database,
        suite=suite,
        frontend=frontend,
        evidence_dir=evidence_dir,
        hub_path=hub_path,
        workspace_passphrase=workspace_passphrase,
    )
    print(f"Shruti Studio: http://127.0.0.1:{server.server_port}/ (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
