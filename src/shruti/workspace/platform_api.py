"""Private four-pillar platform routes, separate from live provider execution."""

from __future__ import annotations

import base64
import binascii
import csv
import io
import json
import re
import secrets
import threading
from pathlib import Path

from ..acoustic_model import inspect_signal, model_info
from ..acoustics import analyze_wav
from ..comparison import compare_audio, comparison_csv
from ..store import Store
from ..stress import analyze_series, stress_csv
from .demo import seed_demo
from .hub import HubDB

MAX_WAV_BYTES = 16 * 1024 * 1024
MAX_UPLOAD_JSON = 23 * 1024 * 1024
ID = r"([0-9a-f]{32})"


class Platform:
    def __init__(self, path: Path, evidence_dir: Path):
        self.hub = HubDB(path)
        self.evidence_dir = evidence_dir
        self.analysis_slot = threading.BoundedSemaphore(1)
        self.demo_lock = threading.Lock()

    def summary(self):
        return {
            "datasets": self.hub.datasets(),
            "samples": self.hub.samples(),
            "profiles": self.hub.profiles(),
            "comparisons": self.hub.comparisons(),
            "scope": "Private local workspace. No public uploads or provider requests.",
        }

    @staticmethod
    def required(data, field):
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field.replace('_', ' ').capitalize()} is required.")
        return value.strip()

    @staticmethod
    def rights(data):
        if data.get("rights_confirmed") is not True:
            raise ValueError("Confirm permission to use this recording privately.")

    def _analyse(self, raw):
        if len(raw) > MAX_WAV_BYTES:
            raise ValueError("Audio exceeds the 16 MiB upload limit.")
        if not self.analysis_slot.acquire(blocking=False):
            raise ValueError("An acoustic analysis is underway; try again when finished.")
        try:
            return analyze_wav(raw)
        finally:
            self.analysis_slot.release()

    def upload(self, data):
        self.rights(data)
        encoded = self.required(data, "wav_base64")
        if len(encoded) > ((MAX_WAV_BYTES + 2) // 3) * 4:
            raise ValueError("Audio exceeds the 16 MiB upload limit.")
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error) as e:
            raise ValueError("Invalid encoded WAV data.") from e
        report = self._analyse(raw)
        return self.hub.add_sample(
            self.required(data, "dataset_id"),
            self.required(data, "name"),
            raw,
            report,
            source=data.get("source", "unknown"),
            rights_confirmed=True,
            transcript=data.get("transcript", ""),
            provenance={"origin": "upload"},
        )

    def import_run(self, data):
        self.rights(data)
        rid = self.required(data, "run_id")
        if not re.fullmatch(ID, rid):
            raise ValueError("Invalid run identifier.")
        s = Store(self.evidence_dir)
        try:
            s._has_run(rid)
            path = s.audio / (rid + ".wav")
            if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_WAV_BYTES:
                raise ValueError("A supported saved WAV is not available for this run.")
            raw = path.read_bytes()
        finally:
            s.close()
        report = self._analyse(raw)
        return self.hub.add_sample(
            self.required(data, "dataset_id"),
            self.required(data, "name"),
            raw,
            report,
            source="synthetic",
            rights_confirmed=True,
            transcript=data.get("transcript", ""),
            provenance={"origin": "research_ledger", "run_id": rid},
        )

    def _arm(self, kind, ident):
        if kind == "sample":
            s = self.hub.sample(ident)
            context = {
                "type": "sample",
                "id": ident,
                "source": s["source"],
                "sha256": s["sha256"],
                "name": s["name"],
                "provenance": s.get("provenance"),
            }
            return s["analysis"], s["annotations"], s["name"], context
        if kind == "profile":
            p = self.hub.profile(ident)
            context = {"type": "profile", "id": ident, "source": "profile", "name": p["name"]}
            return p, None, p["name"], context
        raise ValueError("Choose a recording or a saved acoustic reference profile.")

    def compare(self, data):
        lt = self.required(data, "left_type")
        rt = self.required(data, "right_type")
        li = self.required(data, "left_id")
        ri = self.required(data, "right_id")
        if lt == rt and li == ri:
            raise ValueError("Choose two distinct references.")
        left, la, ll, lc = self._arm(lt, li)
        right, ra, rl, rc = self._arm(rt, ri)
        report = compare_audio(
            left,
            right,
            left_annotations=la,
            right_annotations=ra,
            left_label=ll,
            right_label=rl,
            context={
                "comparison_type": f"{lt}_vs_{rt}",
                "left_source": lc.get("source"),
                "right_source": rc.get("source"),
                "left_id": li,
                "right_id": ri,
                "left_sha256": lc.get("sha256"),
                "right_sha256": rc.get("sha256"),
            },
        )
        return self.hub.create_comparison(self.required(data, "name"), lt, li, rt, ri, report)

    def get(self, route):
        """Return (payload, media type) for a validated local platform path."""
        if route == "/api/hub/model":
            return model_info(), "json"
        if route == "/api/hub":
            return self.summary(), "json"
        if m := re.fullmatch(r"/api/hub/dataset/" + ID + r"/validate", route):
            return self.hub.validate_dataset(m[1]), "json"
        if m := re.fullmatch(r"/api/hub/dataset/" + ID, route):
            return self.hub.dataset(m[1]), "json"
        if m := re.fullmatch(r"/api/hub/sample/" + ID, route):
            return self.hub.sample(m[1]), "json"
        if m := re.fullmatch(r"/api/hub/audio/" + ID, route):
            return self.hub.read_audio(m[1]), "audio/wav"
        if m := re.fullmatch(r"/api/hub/sample/" + ID + r"/report.csv", route):
            s = self.hub.sample(m[1])
            stream = io.StringIO()
            w = csv.writer(stream)
            w.writerow(["metric", "value"])
            w.writerow(["analysis_version", s["analysis"]["version"]])
            w.writerow(["sha256", s["sha256"]])
            w.writerow(["duration_seconds", s["analysis"]["duration_seconds"]])
            for metric, value in sorted(s["analysis"]["metrics"].items()):
                w.writerow([metric, value])
            w.writerow(["breath_evidence", "Candidates require independent human verification"])
            return stream.getvalue().encode("utf-8"), "text/csv; charset=utf-8"
        if m := re.fullmatch(r"/api/hub/profile/" + ID, route):
            return self.hub.profile(m[1]), "json"
        if m := re.fullmatch(r"/api/hub/comparison/" + ID, route):
            return self.hub.comparison(m[1]), "json"
        if m := re.fullmatch(r"/api/hub/comparison/" + ID + r"/report.csv", route):
            result = self.hub.comparison(m[1])
            return comparison_csv(result["report"]).encode("utf-8"), "text/csv; charset=utf-8"
        raise LookupError("No such private platform resource.")

    def post(self, route, data):
        if route == "/api/hub/model-inspect":
            sid = self.required(data, "sample_id")
            if not re.fullmatch(ID, sid):
                raise ValueError("Invalid sample identifier.")
            if not self.analysis_slot.acquire(blocking=False):
                raise ValueError("An acoustic analysis is underway; try again when finished.")
            try:
                return inspect_signal(self.hub.read_audio(sid))
            finally:
                self.analysis_slot.release()
        if route == "/api/hub/demo":
            if data.get("confirm") is not True:
                raise ValueError("Confirm adding the clearly labelled artificial demo recordings.")
            with self.demo_lock:
                return seed_demo(self.hub, self._analyse)
        if route == "/api/hub/datasets":
            return self.hub.create_dataset(
                self.required(data, "name"),
                data.get("description", ""),
                data.get("language", "und"),
                data.get("license_note", "Private / not licensed for redistribution"),
            )
        if route == "/api/hub/upload":
            return self.upload(data)
        if route == "/api/hub/import-run":
            return self.import_run(data)
        if route == "/api/hub/profiles":
            return self.hub.create_profile(
                self.required(data, "name"), data.get("sample_ids", []), data.get("description", "")
            )
        if route == "/api/hub/annotations":
            if data.get("attested") is not True:
                raise ValueError("Confirm the actual human listening annotation.")
            return self.hub.annotate(
                self.required(data, "sample_id"),
                data.get("start_seconds"),
                data.get("end_seconds"),
                self.required(data, "label"),
                data.get("notes", ""),
                self.required(data, "reviewer"),
            )
        if route == "/api/hub/compare":
            return self.compare(data)
        if route == "/api/hub/stress":
            ids = data.get("sample_ids")
            if (
                not isinstance(ids, list)
                or not 2 <= len(ids) <= 32
                or any(not isinstance(x, str) or not re.fullmatch(ID, x) for x in ids)
            ):
                raise ValueError("Select two to 32 saved recordings.")
            report = analyze_series(
                [self.hub.sample(x) for x in ids],
                name=self.required(data, "name"),
                context=data.get("context"),
            )
            return {"report": report, "csv": stress_csv(report)}

        if route in (
            "/api/hub/delete-sample",
            "/api/hub/delete-dataset",
            "/api/hub/delete-profile",
            "/api/hub/delete-annotation",
            "/api/hub/delete-comparison",
        ):
            if data.get("confirm") is not True:
                raise ValueError("Confirm the deletion explicitly.")
            action = {
                "/api/hub/delete-sample": self.hub.delete_sample,
                "/api/hub/delete-dataset": self.hub.delete_dataset,
                "/api/hub/delete-profile": self.hub.delete_profile,
                "/api/hub/delete-annotation": self.hub.delete_annotation,
                "/api/hub/delete-comparison": self.hub.delete_comparison,
            }[route]
            action(self.required(data, "id"))
            return {"deleted": True}
        raise LookupError("No such private platform action.")


def read_platform_json(handler, route: str):
    """Strict same-origin JSON; never accept CSRF through URL parameters."""
    if (
        not handler._safe_host()
        or handler.headers.get("Origin") != f"http://{handler.headers['Host']}"
    ):
        raise PermissionError("Local same-origin request required.")
    if handler.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"):
        raise PermissionError("Cross-site request blocked.")
    if not secrets.compare_digest(
        handler.headers.get("X-Shruti-CSRF", ""), handler.server.state.csrf
    ):
        raise PermissionError("Session expired. Reload Studio.")
    if handler.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
        raise ValueError("JSON request required.")
    try:
        length = int(handler.headers.get("Content-Length", "0"))
    except ValueError:
        raise ValueError("Invalid request length.") from None
    limit = MAX_UPLOAD_JSON if route == "/api/hub/upload" else 65536
    if not 0 < length <= limit:
        raise ValueError("Request exceeds allowed size.")
    data = json.loads(handler.rfile.read(length).decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("JSON object required.")
    return data
