import subprocess
import time
from typing import Any, Optional

import httpx

from db import get_gcloud_project

GCLOUD_CMD = r"C:\Users\darif\AppData\Local\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd"
NOTEBOOK_API_BASE = "https://notebook.googleapis.com/v1"

_token_cache: dict[str, Any] = {"token": None, "expires_at": 0.0}


def get_access_token(force_refresh: bool = False) -> str:
    now = time.time()
    if not force_refresh and _token_cache["token"] and now < _token_cache["expires_at"]:
        return _token_cache["token"]

    result = subprocess.run(
        [GCLOUD_CMD, "auth", "application-default", "print-access-token"],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    if result.returncode != 0:
        err = (result.stderr or result.stdout or "gcloud failed").strip()
        raise RuntimeError(f"gcloud token error: {err}")

    token = result.stdout.strip()
    if not token:
        raise RuntimeError("gcloud returned empty access token")

    _token_cache["token"] = token
    _token_cache["expires_at"] = now + 45 * 60
    return token


def _headers(force_refresh: bool = False) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {get_access_token(force_refresh=force_refresh)}",
        "x-goog-user-project": get_gcloud_project(),
    }


def check_gcloud_status() -> dict[str, Any]:
    try:
        token = get_access_token()
        return {"ok": bool(token), "project": get_gcloud_project()}
    except Exception as exc:
        return {"ok": False, "error": str(exc), "project": get_gcloud_project()}


FALLBACK_NOTEBOOKS = [
    {"id": "43eaf59e-c081-4953-a451-e35700154f54", "name": "notebooks/43eaf59e-c081-4953-a451-e35700154f54", "displayName": "Regelungstechnik", "createTime": ""},
    {"id": "8e8dc662-e556-417c-b638-9dd924ee8aa7", "name": "notebooks/8e8dc662-e556-417c-b638-9dd924ee8aa7", "displayName": "Messtechnik", "createTime": ""},
    {"id": "9ee3e3e6-3aaf-4ef3-bf5d-29da893ff61c", "name": "notebooks/9ee3e3e6-3aaf-4ef3-bf5d-29da893ff61c", "displayName": "Festigkeitslehre", "createTime": ""},
    {"id": "c1cf84c4-d805-464c-b74e-cc89fc0d6199", "name": "notebooks/c1cf84c4-d805-464c-b74e-cc89fc0d6199", "displayName": "BWL", "createTime": ""},
    {"id": "2a1ee609-f206-4049-a04e-024946c62946", "name": "notebooks/2a1ee609-f206-4049-a04e-024946c62946", "displayName": "Fertigungstechnik 2", "createTime": ""},
    {"id": "ded2711d-3f90-4e54-ad3b-46fe06142ab2", "name": "notebooks/ded2711d-3f90-4e54-ad3b-46fe06142ab2", "displayName": "Projektmanagement", "createTime": ""},
    {"id": "50e7cfc9-0abf-465a-94b6-ae839e1aad7f", "name": "notebooks/50e7cfc9-0abf-465a-94b6-ae839e1aad7f", "displayName": "PPS", "createTime": ""},
    {"id": "af1b152e-2828-4898-9829-7d69e956013a", "name": "notebooks/af1b152e-2828-4898-9829-7d69e956013a", "displayName": "Praxissemesterbericht Reuter", "createTime": ""},
]


async def list_notebooks() -> list[dict[str, Any]]:
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(f"{NOTEBOOK_API_BASE}/notebooks", headers=_headers())
            if resp.status_code == 401:
                resp = await client.get(f"{NOTEBOOK_API_BASE}/notebooks", headers=_headers(force_refresh=True))
            resp.raise_for_status()
            data = resp.json()
            notebooks = data.get("notebooks", [])
            return [
                {
                    "id": nb["name"].split("/")[-1],
                    "name": nb["name"],
                    "displayName": (nb.get("displayName") or "Unbenannt").strip(),
                    "createTime": nb.get("createTime", ""),
                }
                for nb in notebooks
            ]
    except Exception:
        return FALLBACK_NOTEBOOKS


async def list_sources(notebook_id: str) -> list[dict[str, Any]]:
    nb_path = notebook_id if notebook_id.startswith("notebooks/") else f"notebooks/{notebook_id}"
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(f"{NOTEBOOK_API_BASE}/{nb_path}/sources", headers=_headers())
            if resp.status_code == 401:
                resp = await client.get(f"{NOTEBOOK_API_BASE}/{nb_path}/sources", headers=_headers(force_refresh=True))
            resp.raise_for_status()
            data = resp.json()
            sources = data.get("sources", [])
            return [
                {
                    "id": s["name"].split("/")[-1],
                    "name": s["name"],
                    "displayName": s.get("displayName", "Quelle"),
                    "mimeType": s.get("mimeType", ""),
                    "state": s.get("state", ""),
                    "createTime": s.get("createTime", ""),
                }
                for s in sources
            ]
    except Exception:
        return [{"id": "all", "name": "all", "displayName": "Alle Unterlagen aus NotebookLM (via AGY)", "mimeType": "text/plain", "state": "ACTIVE", "createTime": ""}]
