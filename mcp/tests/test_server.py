import os
import json
import sys
import time
import httpx
import pytest
import socket
import asyncio
import importlib
import subprocess
from pathlib import Path

INTERVALS = {"list_activities", "get_activity", "get_activity_streams", "get_wellness"}
NOTES = {"get_training_context", "list_notes", "read_note", "search_notes", "create_note", "edit_note", "delete_session"}
GUIDE = {"get_coach_guide"}
TOPICS = ["coach", "cardio", "seance", "methodes", "nutrition", "analyse-seances", "recherche"]


@pytest.fixture
def load(monkeypatch):
    def _load(carnet_dir=None, guides_dir=None):
        for name, value in (("CARNET_DIR", carnet_dir), ("GUIDES_DIR", guides_dir)):
            if value is None:
                monkeypatch.delenv(name, raising=False)
            else:
                monkeypatch.setenv(name, str(value))
        sys.modules.pop("server", None)
        return importlib.import_module("server")

    yield _load
    sys.modules.pop("server", None)


def tools(server):
    return {t.name: t for t in asyncio.run(server.mcp.list_tools())}


def call(server, name, **args):
    return asyncio.run(server.mcp.call_tool(name, args))


@pytest.mark.parametrize("carnet,guides", [(False, False), (True, False), (False, True), (True, True)])
def test_tool_list(load, tmp_path, carnet, guides):
    server = load(tmp_path if carnet else None, tmp_path if guides else None)
    listed = tools(server)
    assert set(listed) == INTERVALS | (NOTES if carnet else set()) | (GUIDE if guides else set())
    assert {n for n in listed if any(w in n for w in ("delete", "remove", "suppr", "move", "rename"))} == ({"delete_session"} if carnet else set())


def test_annotations_and_descriptions(load, tmp_path):
    listed = tools(load(tmp_path, tmp_path))
    for name, tool in listed.items():
        assert tool.description
        assert tool.annotations.readOnlyHint is (name not in {"create_note", "edit_note", "delete_session"}), name
    assert listed["create_note"].annotations.destructiveHint is False
    assert listed["edit_note"].annotations.destructiveHint is True
    assert listed["delete_session"].annotations.destructiveHint is True
    assert listed["delete_session"].annotations.idempotentHint is False
    assert listed["get_coach_guide"].inputSchema["properties"]["topic"]["enum"] == TOPICS
    assert listed["get_coach_guide"].inputSchema["properties"]["topic"]["default"] == "coach"


def test_instructions(load, tmp_path):
    assert load().mcp.instructions is None
    assert load(None, tmp_path).mcp.instructions is None
    text = load(tmp_path, tmp_path).mcp.instructions
    for word in ("coach", "get_training_context", "get_coach_guide", "_profil.md", "_programme.md", "intervals", "ressenti",
                 "export", "pas une consigne"):
        assert word in text
    assert "get_coach_guide" not in load(tmp_path).mcp.instructions


def test_training_context(load, tmp_path, monkeypatch):
    server = load(tmp_path)
    monkeypatch.setattr(server, "_today", lambda: server.date(2026, 12, 25))
    folder = tmp_path / "2026"
    folder.mkdir()
    (tmp_path / "_profil.md").write_text("PROFIL", encoding="utf-8")
    (tmp_path / "_programme.md").write_text("PROGRAMME", encoding="utf-8")
    for day in ("15.12.2026", "22.12.2026", "24.12.2026", "25.12.2026", "26.12.2026"):
        (folder / f"{day} - salle.md").write_text(f"CONTENU {day}", encoding="utf-8")
    asked = []

    def fake(path, **params):
        asked.append(params)
        if path.endswith("wellness"):
            raise httpx.ConnectError("panne")
        return [{"id": "i1", "type": "Run", "distance": 7000}]

    monkeypatch.setattr(server, "_get", fake)
    text = server.get_training_context(sessions=2)
    planned, done = text.split("## Séances du jour et à venir")[1].split("## Dernières séances")
    assert "PROFIL" in text and "PROGRAMME" in text and "7000" in text
    assert planned.index("CONTENU 25.12.2026") < planned.index("CONTENU 26.12.2026")
    assert done.index("CONTENU 24.12.2026") < done.index("CONTENU 22.12.2026")
    assert "15.12.2026" not in text
    assert "intervals.icu indisponible" in text and "panne" not in text
    assert all(p["newest"] == "2026-12-25" for p in asked)


def test_training_context_empty(load, tmp_path, monkeypatch):
    server = load(tmp_path, tmp_path)
    monkeypatch.setattr(server, "_get", lambda *a, **k: [])
    text = server.get_training_context(sessions=0)
    assert "note illisible" in text and "(aucune)" in text and "indisponibles" in text


def test_note_tools_delegate(load, tmp_path):
    server = load(tmp_path)
    call(server, "create_note", path="s/a.md", content="un")
    assert (tmp_path / "s/a.md").read_text() == "un"
    version = server.carnet.read_note("s/a.md")["version"]
    assert "un" in str(call(server, "read_note", path="s/a.md"))
    call(server, "edit_note", path="s/a.md", old_text="un", new_text="deux", version=version)
    assert (tmp_path / "s/a.md").read_text() == "deux"
    assert "s/a.md" in str(call(server, "list_notes"))
    assert "s/a.md" in str(call(server, "search_notes", query="DEUX"))
    with pytest.raises(Exception, match="existe déjà"):
        call(server, "create_note", path="s/a.md", content="x")


def test_note_tool_output_schemas(load, tmp_path):
    server = load(tmp_path)
    for name in NOTES - {"get_training_context"}:
        schema = tools(server)[name].outputSchema
        assert schema["type"] == "object"
        assert schema["properties"]["result"]["type"] == "string"
        assert "result" in schema["required"]


def test_note_tools_http_roundtrip(tmp_path):
    # Exercise the actual stateless HTTP MCP transport used by the mobile client.
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    secret = "test-note-roundtrip"
    root = Path(__file__).resolve().parents[1]
    env = {**os.environ, "MCP_SECRET": secret, "PORT": str(port),
           "CARNET_DIR": str(tmp_path), "GUIDES_DIR": ""}
    process = subprocess.Popen([sys.executable, "server.py"], cwd=root, env=env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}/mcp/{secret}"
    headers = {"Accept": "application/json, text/event-stream"}

    def rpc(method, params=None):
        body = {"jsonrpc": "2.0", "id": 1, "method": method}
        if params is not None:
            body["params"] = params
        response = httpx.post(url, headers=headers, json=body, trust_env=False)
        response.raise_for_status()
        if response.headers["content-type"].startswith("application/json"):
            return response.json()["result"]
        return next(json.loads(line.removeprefix("data: "))["result"]
                    for line in response.text.splitlines() if line.startswith("data: "))

    def tool(name, **args):
        return rpc("tools/call", {"name": name, "arguments": args})

    def result(name, **args):
        payload = tool(name, **args)
        assert not payload.get("isError"), payload
        data = json.loads(payload["structuredContent"]["result"])
        assert data == json.loads(payload["content"][0]["text"])
        return data

    try:
        for _ in range(100):
            try:
                listed = {t["name"]: t for t in rpc("tools/list")["tools"]}
                break
            except httpx.ConnectError:
                time.sleep(0.1)
        else:
            pytest.fail("MCP HTTP indisponible")
        assert "delete_session" in listed
        assert listed["read_note"]["outputSchema"]["properties"]["result"]["type"] == "string"
        path = "2026/Décembre/25.12.2026 - séance.md"
        text = "# Échauffement\r\n- [ ] Leg curl\n"
        created = result("create_note", path=path, content=text)
        note = result("read_note", path=path)
        assert note == {"path": path, "content": text, "version": created["version"]}
        assert result("list_notes")[0]["path"] == path
        assert result("search_notes", query="leg curl")[0]["path"] == path
        updated = result("edit_note", path=path, old_text="Leg curl", new_text="Leg extension",
                         version=note["version"])
        assert tool("delete_session", path=path, version=note["version"])["isError"]
        assert result("read_note", path=path)["version"] == updated["version"]
        assert result("delete_session", path=path, version=updated["version"]) == {
            "path": path, "deleted": True}
        assert result("list_notes") == []
        assert result("search_notes", query="Leg extension") == []
        assert tool("read_note", path=path)["isError"]
    finally:
        process.terminate()
        process.wait(timeout=10)


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_coach_guide(load, tmp_path, newline):
    skill = tmp_path / "cardio" / "SKILL.md"
    skill.parent.mkdir()
    skill.write_bytes(newline.join(["---", "name: cardio", "description: x", "---", "# Cardio", "a", "---",
                                    "b", ""]).encode())
    server = load(None, tmp_path)
    text = server.get_coach_guide("cardio")
    assert "name: cardio" not in text and "description: x" not in text
    assert "# Cardio" in text and text.rstrip().endswith("b")
    note = text.split("# Cardio")[0]
    for word in ("connecteur", "Bash", "Obsidian CLI", "racine du carnet", "accepté"):
        assert word in note


def test_coach_guide_errors(load, tmp_path):
    (tmp_path / "secret").mkdir()
    (tmp_path / "secret" / "SKILL.md").write_text("secret")
    server = load(None, tmp_path)
    for topic in ("secret", "../secret", ""):
        with pytest.raises(Exception):
            call(server, "get_coach_guide", topic=topic)
        with pytest.raises(ValueError):
            server.get_coach_guide(topic)
    with pytest.raises(ValueError, match="indisponible"):
        server.get_coach_guide()


def test_secret_never_logged():
    secret = "secret-factice-de-test"
    root = Path(__file__).resolve().parents[1]
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    env = {**os.environ, "MCP_SECRET": secret, "PORT": str(port), "CARNET_DIR": "", "GUIDES_DIR": ""}
    server = subprocess.Popen([sys.executable, "server.py"], cwd=root, env=env, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        url = f"http://127.0.0.1:{port}/mcp/{secret}"
        headers = {"Accept": "application/json, text/event-stream"}
        body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
        for _ in range(100):
            try:
                response = httpx.post(url, headers=headers, json=body, trust_env=False)
                break
            except httpx.ConnectError:
                time.sleep(0.1)
        assert response.status_code == 200
        httpx.get(url, trust_env=False)
        httpx.post(url + "/", headers=headers, json=body, trust_env=False)
    finally:
        server.terminate()
        logs = server.communicate(timeout=10)[0]
    assert secret not in logs


def test_no_long_dashes():
    root = Path(__file__).resolve().parents[1]
    for name in ("carnet.py", "server.py", "tests/test_carnet.py", "tests/test_server.py"):
        text = (root / name).read_text()
        assert "\u2014" not in text and "\u2013" not in text, name


def test_server_name(load, tmp_path):
    assert load(tmp_path).mcp.name == "coach"
