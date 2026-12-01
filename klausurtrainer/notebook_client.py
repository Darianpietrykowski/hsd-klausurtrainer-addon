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


async def list_notebooks() -> list[dict[str, Any]]:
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


async def list_sources(notebook_id: str) -> list[dict[str, Any]]:
    nb_path = notebook_id if notebook_id.startswith("notebooks/") else f"notebooks/{notebook_id}"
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
