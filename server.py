# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp>=1.2,<2", "httpx>=0.27"]
# ///
"""MCP minimal pour lire ses données intervals.icu (synchro Garmin) depuis Claude.

Variables d'environnement :
  INTERVALS_API_KEY     clé API (intervals.icu > Settings > Developer Settings)
  INTERVALS_ATHLETE_ID  optionnel, ex. "i123456" ; "0" = l'athlète de la clé
  MCP_SECRET            si défini : serveur HTTP sur /mcp/<MCP_SECRET> (mode serveur) ;
                        sinon : stdio (mode local)
  PORT                  port HTTP, 8000 par défaut
"""

import os
import httpx
from datetime import date, timedelta
from mcp.server.fastmcp import FastMCP

BASE = "https://intervals.icu/api/v1"
ATHLETE = os.environ.get("INTERVALS_ATHLETE_ID", "0")
SECRET = os.environ.get("MCP_SECRET", "")

ACTIVITY_FIELDS = [
    "id", "start_date_local", "type", "name", "distance", "moving_time",
    "elapsed_time", "total_elevation_gain", "average_speed", "average_heartrate",
    "max_heartrate", "average_cadence", "icu_training_load", "icu_intensity",
    "icu_efficiency_factor", "icu_hr_zone_times", "pace", "gap", "description",
]
INTERVAL_FIELDS = [
    "type", "label", "distance", "moving_time", "average_speed", "average_heartrate",
    "max_heartrate", "average_cadence", "total_elevation_gain", "intensity",
]
WELLNESS_FIELDS = [
    "id", "ctl", "atl", "rampRate", "restingHR", "hrv", "sleepSecs",
    "sleepScore", "weight", "readiness", "steps",
]

mcp = FastMCP(
    "intervals-icu",
    host="0.0.0.0",
    port=int(os.environ.get("PORT", "8000")),
    streamable_http_path=f"/mcp/{SECRET}",
    stateless_http=True,
)


def _get(path: str, **params) -> object:
    key = os.environ.get("INTERVALS_API_KEY")
    if not key:
        raise RuntimeError("INTERVALS_API_KEY manquante dans la config du MCP.")
    r = httpx.get(f"{BASE}{path}", params=params, auth=("API_KEY", key), timeout=30)
    r.raise_for_status()
    return r.json()


def _pick(d: dict, fields: list[str]) -> dict:
    return {k: d[k] for k in fields if d.get(k) not in (None, "", [])}


def _range(days: int, oldest: str | None, newest: str | None) -> tuple[str, str]:
    end = newest or date.today().isoformat()
    start = oldest or (date.fromisoformat(end) - timedelta(days=days)).isoformat()
    return start, end


@mcp.tool()
def list_activities(days: int = 14, oldest: str | None = None, newest: str | None = None) -> list[dict]:
    """Liste les activités (course, muscu, escalade...) sur une période.
    Dates au format YYYY-MM-DD ; par défaut les `days` derniers jours.
    Distances en m, durées en s, vitesses en m/s, charge = icu_training_load."""
    start, end = _range(days, oldest, newest)
    acts = _get(f"/athlete/{ATHLETE}/activities", oldest=start, newest=end)
    return [_pick(a, ACTIVITY_FIELDS) for a in acts]


@mcp.tool()
def get_activity(activity_id: str) -> dict:
    """Détail d'une activité avec ses intervalles/tours détectés (utile pour le fractionné)."""
    a = _get(f"/activity/{activity_id}", intervals="true")
    out = _pick(a, ACTIVITY_FIELDS)
    out["intervals"] = [_pick(i, INTERVAL_FIELDS) for i in a.get("icu_intervals") or []]
    return out


@mcp.tool()
def get_activity_streams(activity_id: str, step_seconds: int = 15,
                         types: str = "time,heartrate,velocity_smooth,cadence,altitude,distance") -> dict:
    """Données point par point d'une activité, échantillonnées toutes les `step_seconds`
    pour rester léger. velocity_smooth en m/s."""
    streams = _get(f"/activity/{activity_id}/streams.json", types=types)
    step = max(1, step_seconds)
    return {s["type"]: (s.get("data") or [])[::step] for s in streams}


@mcp.tool()
def get_wellness(days: int = 28, oldest: str | None = None, newest: str | None = None) -> list[dict]:
    """Suivi quotidien : forme (ctl), fatigue (atl), FC repos, VFC, sommeil, poids.
    Fraîcheur = ctl - atl."""
    start, end = _range(days, oldest, newest)
    rows = _get(f"/athlete/{ATHLETE}/wellness", oldest=start, newest=end)
    return [_pick(w, WELLNESS_FIELDS) for w in rows]


if __name__ == "__main__":
    mcp.run(transport="streamable-http" if SECRET else "stdio")
