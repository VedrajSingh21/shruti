"""Loopback-only product server with same-origin and CSRF protection."""

from __future__ import annotations

import json
import re
import secrets
import sqlite3
from dataclasses import dataclass, field
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from ..web import Handler
from .database import WorkspaceDB
from .service import check_pair, create_case, example_project, export_project, new_project
from .views import GUIDE, case_view, home, page, project_view, report_view

ID = r"([0-9a-f]{32})"


@dataclass
class WorkspaceState:
    database: WorkspaceDB
    csrf: str = field(default_factory=lambda: secrets.token_urlsafe(32))


class WorkspaceServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int, database: Path):
        self.state = WorkspaceState(WorkspaceDB(database))
        super().__init__(("127.0.0.1", port), WorkspaceHandler)


class WorkspaceHandler(Handler):
    server: WorkspaceServer
    max_request_size = 65536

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
        route = urlsplit(self.path).path
        db = self.server.state.database
        csrf = self.server.state.csrf
        try:
            if route == "/":
                return self._send(home(db.projects(), csrf))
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
        data = self._read_form()
        if data is None:
            return self._reject(403)
        route = urlsplit(self.path).path
        db = self.server.state.database
        csrf = self.server.state.csrf
        try:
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


def serve(port: int, database: Path):
    server = WorkspaceServer(port, database)
    print(f"Shruti Studio: http://127.0.0.1:{server.server_port}/ (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
