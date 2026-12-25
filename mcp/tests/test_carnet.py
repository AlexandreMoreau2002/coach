import os
import pytest
import hashlib
import unicodedata
from pathlib import Path
from datetime import datetime
from carnet import Carnet, CarnetError


def nfc(s):
    return unicodedata.normalize("NFC", s)


def nfd(s):
    return unicodedata.normalize("NFD", s)


def put(root: Path, rel: str, data: str | bytes = "x\n", mtime: float | None = None) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data.encode() if isinstance(data, str) else data)
    if mtime is not None:
        os.utime(p, (mtime, mtime))
    return p


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def temps(root: Path) -> list[Path]:
    return list(root.rglob(".tmp-*"))


def snapshot(root: Path) -> dict:
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "carnet"
    r.mkdir()
    return r


@pytest.fixture
def carnet(root):
    return Carnet(root)


def test_read_note(root, carnet):
    put(root, "seances/a.md", "bonjour\n")
    assert carnet.read_note("seances/a.md") == {
        "path": "seances/a.md", "content": "bonjour\n", "version": sha(b"bonjour\n")}


def test_read_csv_and_uppercase_extension(root, carnet):
    put(root, "a.csv", "1,2\n")
    put(root, "B.MD", "b")
    assert carnet.read_note("a.csv")["content"] == "1,2\n"
    assert carnet.read_note("B.MD")["content"] == "b"


@pytest.mark.parametrize("bad", [
    "", "/etc/passwd.md", "../a.md", "s/../../a.md", "s/../a.md", "./a.md", ".obsidian/a.md",
    "s/.cache/a.md", ".a.md", "a\0.md", "a.txt", "a", "a.md.exe", "s//a.md", "a.md/",
])
def test_bad_paths(root, carnet, bad):
    put(root, "a.md")
    put(root, "s/a.md")
    put(root.parent, "a.md", "dehors")
    before = snapshot(root.parent)
    for call in (lambda: carnet.read_note(bad), lambda: carnet.create_note(bad, "c"),
                 lambda: carnet.edit_note(bad, "x", "y", "0")):
        with pytest.raises(CarnetError):
            call()
    assert snapshot(root.parent) == before


@pytest.mark.parametrize("bad", ["/", "..", ".git", "a/../..", "a\0", "absent", "note.md"])
def test_bad_folders(root, carnet, bad):
    put(root, "note.md")
    put(root, ".git/a.md")
    with pytest.raises(CarnetError):
        carnet.list_notes(bad)


def test_symlinks_refused_and_ignored(root, carnet):
    outside = root.parent / "dehors"
    put(outside, "secret.md", "secret")
    put(root, "vrai/a.md", "interne")
    (root / "lien.md").symlink_to(outside / "secret.md")
    (root / "interne.md").symlink_to(root / "vrai/a.md")
    (root / "liendir").symlink_to(outside)
    (root / "interndir").symlink_to(root / "vrai")
    (root / "casse.md").symlink_to(root / "absent.md")
    for p in ["lien.md", "interne.md", "liendir/secret.md", "interndir/a.md", "casse.md"]:
        with pytest.raises(CarnetError, match="lien"):
            carnet.read_note(p)
        with pytest.raises(CarnetError):
            carnet.create_note(p, "c")
        with pytest.raises(CarnetError):
            carnet.edit_note(p, "secret", "y", sha(b"secret"))
    with pytest.raises(CarnetError):
        carnet.create_note("liendir/neuf.md", "c")
    with pytest.raises(CarnetError):
        carnet.list_notes("interndir")
    assert [n["path"] for n in carnet.list_notes()] == ["vrai/a.md"]
    assert carnet.search_notes("secret") == []
    assert [p.name for p in outside.iterdir()] == ["secret.md"]
    assert (outside / "secret.md").read_text() == "secret"


def test_directory_where_file_expected(root, carnet):
    (root / "d.md").mkdir()
    for call in (lambda: carnet.read_note("d.md"), lambda: carnet.create_note("d.md", "c"),
                 lambda: carnet.edit_note("d.md", "a", "b", "0")):
        with pytest.raises(CarnetError, match="dossier"):
            call()


def test_file_where_folder_expected(root, carnet):
    put(root, "a.md")
    with pytest.raises(CarnetError):
        carnet.create_note("a.md/b.md", "c")


def test_missing_note_and_missing_root(carnet, tmp_path):
    with pytest.raises(CarnetError, match="introuvable"):
        carnet.read_note("rien.md")
    absent = Carnet(tmp_path / "absent")
    with pytest.raises(CarnetError):
        absent.list_notes()
    with pytest.raises(CarnetError):
        absent.create_note("a.md", "c")
    assert not (tmp_path / "absent").exists()


def test_list_notes(root, carnet):
    put(root, "vieux.md", "1", mtime=1_700_000_000)
    put(root, "s/recent.csv", "123", mtime=1_800_000_000)
    put(root, "s/t/milieu.md", "12", mtime=1_750_000_000)
    put(root, ".obsidian/x.md")
    put(root, "s/.cache.md")
    put(root, "image.png")
    notes = carnet.list_notes()
    assert [n["path"] for n in notes] == ["s/recent.csv", "s/t/milieu.md", "vieux.md"]
    assert notes[0]["size"] == 3
    assert notes[2]["modified"] == "2023-11-14T23:13:20+01:00"
    assert datetime.fromisoformat(notes[1]["modified"]).utcoffset() is not None
    assert [n["path"] for n in carnet.list_notes("s/")] == ["s/recent.csv", "s/t/milieu.md"]
    assert [n["path"] for n in carnet.list_notes(limit=1)] == ["s/recent.csv"]
    with pytest.raises(CarnetError):
        carnet.list_notes(limit=0)


def test_search(root, carnet):
    put(root, "vieux.md", "rien\r\nSéance ÉPAULES\r\n", mtime=1_700_000_000)
    put(root, "recent.md", nfd("séance du jour") + "\n" + "x" * 10 + " seance " + "y" * 400, mtime=1_800_000_000)
    put(root, ".cache/a.md", "seance")
    put(root, "binaire.md", b"\xff\xfe seance")
    hits = carnet.search_notes("SEANCE")
    assert [(h["path"], h["line"]) for h in hits] == [("recent.md", 1), ("recent.md", 2), ("vieux.md", 2)]
    assert hits[2]["text"] == "Séance ÉPAULES"
    assert len(hits[1]["text"]) == 300
    assert [h["path"] for h in carnet.search_notes("épaules")] == ["vieux.md"]
    assert len(carnet.search_notes("seance", limit=2)) == 2


@pytest.mark.parametrize("query", ["", "   ", "\u0301"])
def test_search_empty(carnet, query):
    with pytest.raises(CarnetError):
        carnet.search_notes(query)


def test_create_note(root, carnet):
    res = carnet.create_note("neuf/sous/a.md", "é\r\nb\n")
    data = (root / "neuf/sous/a.md").read_bytes()
    assert data == "é\r\nb\n".encode()
    assert res == {"path": "neuf/sous/a.md", "version": sha(data)}
    assert (root / "neuf/sous/a.md").stat().st_mode & 0o777 == 0o644
    assert temps(root) == []


def test_create_existing(root, carnet):
    put(root, "a.md", "original")
    with pytest.raises(CarnetError, match="existe"):
        carnet.create_note("a.md", "autre")
    assert (root / "a.md").read_text() == "original"
    assert temps(root) == []


def test_create_does_not_overwrite_a_concurrent_file(root, carnet, monkeypatch):
    real = os.link

    def link(src, dst, **kw):
        Path(dst).write_text("arrivé entre temps")
        return real(src, dst, **kw)

    monkeypatch.setattr(os, "link", link)
    with pytest.raises(CarnetError, match="existe"):
        carnet.create_note("a.md", "moi")
    assert (root / "a.md").read_text() == "arrivé entre temps"
    assert temps(root) == []


@pytest.mark.parametrize("path", ["seances/note.md", "Seances/Note.md", "Seances/autre.md", "SEANCES/note.md"])
def test_create_case_conflict(root, carnet, path):
    put(root, "seances/Note.md")
    with pytest.raises(CarnetError, match="casse|existe"):
        carnet.create_note(path, "c")
    assert list(snapshot(root)) == ["seances/Note.md"]


def test_nfd_on_disk(root, carnet):
    disk_dir, disk_name = nfd("séances"), nfd("été à vélo.md")
    put(root, f"{disk_dir}/{disk_name}", "avant")
    wanted = nfc("séances/été à vélo.md")
    note = carnet.read_note(wanted)
    assert note["path"] == wanted and note["content"] == "avant"
    assert carnet.list_notes()[0]["path"] == wanted
    assert carnet.list_notes(nfc("séances"))[0]["path"] == wanted
    assert carnet.search_notes("avant")[0]["path"] == wanted
    with pytest.raises(CarnetError, match="existe"):
        carnet.create_note(wanted, "c")
    assert carnet.edit_note(wanted, "avant", "après", note["version"])["path"] == wanted
    carnet.create_note(nfc("séances/") + nfd("côte.md"), "c")
    assert os.listdir(root) == [disk_dir]
    assert sorted(os.listdir(root / disk_dir)) == sorted([disk_name, nfc("côte.md")])
    assert (root / disk_dir / disk_name).read_text() == "après"


def test_ambiguous_names(root, carnet, monkeypatch):
    # APFS ne permet pas deux formes du même nom : on simule un système qui le permet.
    put(root, nfc("é.md"))
    real = os.scandir

    class Twin:
        name = nfd("é.md")

    class Scan(list):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def scandir(path):
        with real(path) as it:
            return Scan([*it, Twin()])

    monkeypatch.setattr(os, "scandir", scandir)
    with pytest.raises(CarnetError, match="Plusieurs"):
        carnet.read_note("é.md")


def test_edit_preserves_crlf(root, carnet):
    put(root, "a.md", b"un\r\ndeux\r\ntrois\r\n")
    note = carnet.read_note("a.md")
    assert note["content"] == "un\r\ndeux\r\ntrois\r\n"
    res = carnet.edit_note("a.md", "deux", "2", note["version"])
    data = (root / "a.md").read_bytes()
    assert data == b"un\r\n2\r\ntrois\r\n"
    assert res == {"path": "a.md", "version": sha(data)}
    assert (root / "a.md").stat().st_mode & 0o777 == 0o644
    assert temps(root) == []


@pytest.mark.parametrize("old,match", [("", "vide"), ("absent", "introuvable"), ("la", "plusieurs"),
                                       ("aa", "plusieurs")])
def test_edit_bad_old_text(root, carnet, old, match):
    put(root, "a.md", "la la aaa")
    with pytest.raises(CarnetError, match=match):
        carnet.edit_note("a.md", old, "z", sha(b"la la aaa"))
    assert (root / "a.md").read_text() == "la la aaa"


def test_edit_stale_version(root, carnet):
    put(root, "a.md", "un")
    version = carnet.read_note("a.md")["version"]
    put(root, "a.md", "un modifié ailleurs")
    with pytest.raises(CarnetError, match="relis"):
        carnet.edit_note("a.md", "un", "deux", version)
    assert (root / "a.md").read_text() == "un modifié ailleurs"


def test_edit_rechecks_version_before_replace(root, carnet, monkeypatch):
    put(root, "a.md", "un")
    real = os.fsync

    def fsync(fd):
        real(fd)
        (root / "a.md").write_text("synchro")

    monkeypatch.setattr(os, "fsync", fsync)
    with pytest.raises(CarnetError, match="relis"):
        carnet.edit_note("a.md", "un", "deux", sha(b"un"))
    assert (root / "a.md").read_text() == "synchro"
    assert temps(root) == []


@pytest.mark.parametrize("target", ["fsync", "replace", "link"])
def test_temp_cleaned_on_error(root, carnet, monkeypatch, target):
    put(root, "a.md", "un")

    def boom(*a, **k):
        raise OSError(28, "disque plein")

    monkeypatch.setattr(os, target, boom)
    with pytest.raises(CarnetError):
        if target == "replace":
            carnet.edit_note("a.md", "un", "deux", sha(b"un"))
        else:
            carnet.create_note("b.md", "c")
    assert snapshot(root) == {"a.md": b"un"}


def test_size_limit(root, carnet):
    big = "a" * (1024 * 1024)
    carnet.create_note("ok.md", big)
    with pytest.raises(CarnetError, match="1 Mo"):
        carnet.create_note("trop.md", big + "a")
    with pytest.raises(CarnetError, match="1 Mo"):
        carnet.edit_note("ok.md", big, big + "é", sha(big.encode()))
    put(root, "gros.md", big + "a")
    with pytest.raises(CarnetError, match="1 Mo"):
        carnet.read_note("gros.md")
    assert not (root / "trop.md").exists()
    assert temps(root) == []


def test_invalid_utf8(root, carnet):
    put(root, "a.md", b"\xff")
    with pytest.raises(CarnetError, match="UTF-8"):
        carnet.read_note("a.md")
    with pytest.raises(CarnetError):
        carnet.create_note("b.md", "\ud800")
    assert not (root / "b.md").exists()


def test_name_too_long(carnet):
    with pytest.raises(CarnetError):
        carnet.create_note("a" * 400 + ".md", "c")


def test_sessions_sorted_by_name_date(tmp_path):
    for age, name in enumerate(("24.12.2026 - b.md", "12.04.2024 - a.md", "_profil.md",
                                "31.02.2026 - x.md", "03.01.2027.md")):
        (tmp_path / name).write_text("x", encoding="utf-8")
        os.utime(tmp_path / name, (1000 + age, 1000 + age))
    carnet = Carnet(tmp_path)
    assert [n["path"] for n in carnet.list_notes()] == [
        "03.01.2027.md", "24.12.2026 - b.md", "12.04.2024 - a.md", "31.02.2026 - x.md", "_profil.md"]
    assert [d.isoformat() for d, _ in carnet.sessions()] == ["2027-01-03", "2026-12-24", "2024-04-12"]


def test_delete_session(root, carnet):
    path = "2026/Décembre/25.12.2026 - course.md"
    file = put(root, path, "séance annulée")
    other = put(root, "2026/Décembre/26.12.2026 - salle.md", "prévue")
    version = carnet.read_note(path)["version"]
    assert carnet.delete_session(path, version) == {"path": path, "deleted": True}
    assert not file.exists()
    assert other.read_text() == "prévue"
    assert [n["path"] for n in carnet.list_notes()] == ["2026/Décembre/26.12.2026 - salle.md"]
    assert [p for _, p in carnet.sessions()] == ["2026/Décembre/26.12.2026 - salle.md"]
    assert carnet.search_notes("annulée") == []
    with pytest.raises(CarnetError, match="introuvable"):
        carnet.delete_session(path, version)


def test_delete_session_stale(root, carnet):
    path = "25.12.2026 - course.md"
    file = put(root, path, "prévue")
    version = carnet.read_note(path)["version"]
    file.write_text("réalisée")
    with pytest.raises(CarnetError, match="relis"):
        carnet.delete_session(path, version)
    assert file.read_text() == "réalisée"


@pytest.mark.parametrize("path", ["_profil.md", "_programme.md", "25.12.2026 - stats.csv",
                                 "31.02.2026 - séance.md", "notes.md",
                                 ".obsidian/25.12.2026 - note.md"])
def test_delete_session_protected(root, carnet, path):
    file = put(root, path, "à protéger")
    with pytest.raises(CarnetError):
        carnet.delete_session(path, sha("à protéger".encode()))
    assert file.read_text() == "à protéger"


def test_delete_session_does_not_follow_links(root, carnet):
    outside = put(root.parent, "25.12.2026 - séance.md", "externe")
    (root / "25.12.2026 - séance.md").symlink_to(outside)
    (root / "externe").symlink_to(root.parent, target_is_directory=True)
    for path in ("25.12.2026 - séance.md", "externe/25.12.2026 - séance.md",
                 "../25.12.2026 - séance.md", str(outside)):
        with pytest.raises(CarnetError):
            carnet.delete_session(path, sha(b"externe"))
    assert outside.read_text() == "externe"
