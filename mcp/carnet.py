"""Accès sûr au dossier du carnet d'entraînement (notes .md et .csv).

Les chemins sont relatifs à la racine, au format POSIX, et renvoyés en NFC. Les fichiers
cachés et les liens symboliques ne sont jamais suivis. Les écritures sont atomiques.
"""

import os
import re
import stat
import hashlib
import tempfile
import threading
import unicodedata
from pathlib import Path
from functools import wraps
from datetime import date, datetime
from zoneinfo import ZoneInfo
from contextlib import suppress
from collections.abc import Iterator

EXTENSIONS = (".md", ".csv")
MAX_BYTES = 1024 * 1024
MAX_LINE = 300
TIMEZONE = ZoneInfo("Europe/Paris")
SESSION_DATE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})(?!\d)")


class CarnetError(ValueError):
    """Demande refusée : le message dit quoi corriger."""


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _caseless(name: str) -> str:
    return _nfc(_nfc(name).casefold())


def _fold(text: str) -> str:
    """Forme de recherche : sans accents ni casse."""
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def _version(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _session_date(path: str) -> date | None:
    """Date d'une séance, lue au début du nom de fichier (JJ.MM.AAAA)."""
    found = SESSION_DATE.match(path.rsplit("/", 1)[-1])
    if not found:
        return None
    day, month, year = map(int, found.groups())
    with suppress(ValueError):
        return date(year, month, day)
    return None


def _is_note(name: str) -> bool:
    return name.lower().endswith(EXTENSIONS)


def _parts(path: str) -> list[str]:
    if not path:
        raise CarnetError("Chemin vide : donne un chemin relatif, ex. « dossier/note.md ».")
    if "\0" in path:
        raise CarnetError("Octet nul interdit dans un chemin.")
    if path.startswith("/"):
        raise CarnetError("Chemin absolu interdit : donne un chemin relatif à la racine du carnet.")
    parts = [_nfc(p) for p in path.split("/")]
    for part in parts:
        if not part:
            raise CarnetError("Chemin mal formé : « / » en trop.")
        if part.startswith("."):
            raise CarnetError("« .. » et les noms commençant par un point sont interdits.")
    return parts


def _encode(content: str) -> bytes:
    try:
        data = content.encode("utf-8")
    except UnicodeEncodeError:
        raise CarnetError("Contenu invalide : il ne peut pas être écrit en UTF-8.") from None
    if len(data) > MAX_BYTES:
        raise CarnetError("Contenu trop long : 1 Mo au maximum par note.")
    return data


def _read_bytes(file: Path) -> bytes:
    fd = os.open(file, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise CarnetError("Ce chemin n'est pas un fichier ordinaire.")
        data = f.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise CarnetError("Note trop grosse : 1 Mo au maximum.")
    return data


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise CarnetError("Ce fichier n'est pas du texte UTF-8.") from None


def _write_temp(folder: Path, data: bytes) -> Path:
    fd, name = tempfile.mkstemp(prefix=".tmp-", dir=folder)
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fchmod(f.fileno(), 0o644)
            os.fsync(f.fileno())
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
    return temp


def _sync_dir(folder: Path) -> None:
    """Rend le renommage durable ; la note est déjà en place, un échec n'est pas bloquant."""
    with suppress(OSError):
        fd = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _guard(method):
    """Transforme les erreurs système en CarnetError, sans montrer les chemins du serveur."""
    @wraps(method)
    def wrapper(*args, **kwargs):
        try:
            return method(*args, **kwargs)
        except FileNotFoundError:
            raise CarnetError("Note introuvable : vérifie le chemin avec list_notes.") from None
        except OSError as e:
            raise CarnetError(f"Erreur d'accès au carnet : {e.strerror or 'inconnue'}.") from None
    return wrapper


class Carnet:
    def __init__(self, root: Path):
        self.root = Path(root)
        self._lock = threading.Lock()

    def _resolve(self, parts: list[str], *, folder: bool = False, create: bool = False) -> Path:
        """Chemin réel sur disque : l'orthographe existante est reprise, le reste est en NFC."""
        if not self.root.is_dir():
            raise CarnetError("Carnet introuvable sur le serveur : signale-le à l'utilisateur.")
        current, exists = self.root, True
        for index, part in enumerate(parts):
            if not exists:
                current = current / part
                continue
            with os.scandir(current) as scan:
                entries = list(scan)
            matches = [e for e in entries if _nfc(e.name) == part]
            if len(matches) > 1:
                raise CarnetError(f"Plusieurs entrées s'appellent « {part} » : à régler dans Obsidian.")
            if not matches:
                if create:
                    for entry in entries:
                        if _caseless(entry.name) == _caseless(part):
                            raise CarnetError(f"« {_nfc(entry.name)} » existe déjà et ne diffère que "
                                              "par la casse : reprends exactement ce nom.")
                current, exists = current / part, False
                continue
            current = current / matches[0].name
            mode = os.lstat(current).st_mode
            if stat.S_ISLNK(mode):
                raise CarnetError("Les liens symboliques sont interdits.")
            if index < len(parts) - 1 or folder:
                if not stat.S_ISDIR(mode):
                    raise CarnetError(f"« {part} » n'est pas un dossier.")
            elif stat.S_ISDIR(mode):
                raise CarnetError(f"« {part} » est un dossier : donne le chemin d'une note.")
        return current

    def _note(self, path: str, *, create: bool = False) -> tuple[Path, str]:
        parts = _parts(path)
        if not _is_note(parts[-1]):
            raise CarnetError("Seuls les fichiers .md et .csv sont accessibles.")
        return self._resolve(parts, create=create), "/".join(parts)

    def _walk(self, folder: Path, prefix: str) -> Iterator[tuple[str, Path, os.stat_result]]:
        with os.scandir(folder) as scan:
            entries = list(scan)
        for entry in entries:
            if entry.name.startswith(".") or entry.is_symlink():
                continue
            name = _nfc(entry.name)
            try:
                name.encode("utf-8")
                if entry.is_dir(follow_symlinks=False):
                    yield from self._walk(Path(entry.path), f"{prefix}{name}/")
                elif entry.is_file(follow_symlinks=False) and _is_note(name):
                    yield prefix + name, Path(entry.path), entry.stat(follow_symlinks=False)
            except (FileNotFoundError, UnicodeEncodeError):
                continue  # disparu pendant la synchro, ou nom illisible

    def _recent(self, folder: str = "") -> list[tuple[str, Path, os.stat_result]]:
        folder = folder.rstrip("/") if folder.strip("/") else folder
        parts = _parts(folder) if folder else []
        start = self._resolve(parts, folder=True)
        if not start.is_dir():
            raise CarnetError("Dossier introuvable : appelle list_notes sans dossier pour les voir.")
        notes = self._walk(start, "".join(f"{p}/" for p in parts))
        # La date du fichier ne dit rien de la séance (import, synchro) : le nom prime.
        return sorted(notes, key=lambda n: (
            -(_session_date(n[0]) or date.min).toordinal(), -n[2].st_mtime_ns, n[0]))

    @_guard
    def list_notes(self, folder: str = "", limit: int = 200) -> list[dict]:
        if limit < 1:
            raise CarnetError("limit doit être supérieur à 0.")
        return [
            {"path": path,
             "modified": datetime.fromtimestamp(info.st_mtime, TIMEZONE).isoformat(timespec="seconds"),
             "size": info.st_size}
            for path, _, info in self._recent(folder)[:limit]
        ]

    @_guard
    def sessions(self) -> list[tuple[date, str]]:
        """Séances datées, de la plus récente (ou future) à la plus ancienne."""
        dated = ((_session_date(path), path) for path, _, _ in self._recent())
        return [(day, path) for day, path in dated if day]

    @_guard
    def read_note(self, path: str) -> dict:
        file, rel = self._note(path)
        data = _read_bytes(file)
        return {"path": rel, "content": _decode(data), "version": _version(data)}

    @_guard
    def search_notes(self, query: str, limit: int = 30) -> list[dict]:
        wanted = _fold(query.strip())
        if not wanted:
            raise CarnetError("Recherche vide : donne un mot ou un passage.")
        if limit < 1:
            raise CarnetError("limit doit être supérieur à 0.")
        hits = []
        for path, file, _ in self._recent():
            try:
                text = _decode(_read_bytes(file))
            except (CarnetError, OSError):
                continue  # une note illisible ne doit pas bloquer la recherche
            for number, line in enumerate(text.split("\n"), 1):
                if wanted in _fold(line):
                    hits.append({"path": path, "line": number, "text": line.rstrip("\r")[:MAX_LINE]})
                    if len(hits) == limit:
                        return hits
        return hits

    @_guard
    def create_note(self, path: str, content: str) -> dict:
        data = _encode(content)
        with self._lock:
            file, rel = self._note(path, create=True)
            exists = CarnetError("Cette note existe déjà : lis-la avec read_note puis utilise edit_note.")
            if os.path.lexists(file):
                raise exists
            missing = [p for p in file.parents if p.is_relative_to(self.root) and not p.exists()]
            for folder in reversed(missing):
                folder.mkdir(exist_ok=True)
                folder.chmod(0o755)
            temp = _write_temp(file.parent, data)
            try:
                os.link(temp, file)  # échoue si la cible est apparue entre-temps
            except FileExistsError:
                raise exists from None
            finally:
                temp.unlink(missing_ok=True)
            _sync_dir(file.parent)
        return {"path": rel, "version": _version(data)}

    @_guard
    def edit_note(self, path: str, old_text: str, new_text: str, version: str) -> dict:
        if not old_text:
            raise CarnetError("old_text vide : copie le passage exact à remplacer.")
        stale = CarnetError("La note a changé depuis ta lecture : relis-la avec read_note et recommence.")
        with self._lock:
            file, rel = self._note(path)
            current = _read_bytes(file)
            if _version(current) != version:
                raise stale
            text = _decode(current)
            first = text.find(old_text)
            if first < 0:
                raise CarnetError("Passage introuvable : copie-le exactement depuis read_note "
                                  "(espaces et fins de ligne compris).")
            if text.find(old_text, first + 1) >= 0:
                raise CarnetError("Passage présent plusieurs fois : ajoute du contexte à old_text.")
            data = _encode(text[:first] + new_text + text[first + len(old_text):])
            temp = _write_temp(file.parent, data)
            try:
                if _version(_read_bytes(file)) != version:
                    raise stale
                os.replace(temp, file)
            finally:
                temp.unlink(missing_ok=True)
            _sync_dir(file.parent)
        return {"path": rel, "version": _version(data)}

    @_guard
    def delete_session(self, path: str, version: str) -> dict:
        """Supprime uniquement une note de séance Markdown datée, après contrôle de version."""
        stale = CarnetError("La note a changé depuis ta lecture : relis-la avec read_note et recommence.")
        with self._lock:
            file, rel = self._note(path)
            if not rel.lower().endswith(".md") or _session_date(rel) is None:
                raise CarnetError("Seules les notes Markdown de séances datées peuvent être supprimées.")
            current = _read_bytes(file)
            if _version(current) != version:
                raise stale
            # Revalider juste avant de supprimer, comme pour edit_note.
            if _version(_read_bytes(file)) != version:
                raise stale
            file.unlink()
            _sync_dir(file.parent)
        return {"path": rel, "deleted": True}
