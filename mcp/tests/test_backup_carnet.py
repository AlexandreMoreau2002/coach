"""Tests de deploy/carnet/backup-carnet.sh, sur des dossiers temporaires et un remote git local.

Le script vise Linux (flock, date -d) : sur macOS, lancer ces tests dans un conteneur.
"""

import os
import fcntl
import shutil
import pytest
import subprocess
from pathlib import Path
from datetime import datetime, timezone, timedelta

SCRIPT = Path(__file__).resolve().parents[1] / "deploy" / "carnet" / "backup-carnet.sh"

pytestmark = pytest.mark.skipif(shutil.which("flock") is None, reason="flock absent (Linux requis)")

NOTE = "Séances été/Développé couché 4 × 6.md"


class Carnet:
    """Un carnet jetable : dossier de notes, dépôt séparé et remote bare."""

    def __init__(self, tmp: Path):
        self.tmp = tmp
        self.vault = tmp / "vault"
        self.repo = tmp / "git"
        self.remote = tmp / "remote.git"
        self.status = tmp / "last-backup"
        self.vault.mkdir()
        home = tmp / "home"
        home.mkdir()
        self.env = {
            "PATH": os.environ["PATH"],
            "HOME": str(home),
            "VAULT": str(self.vault),
            "GIT_DIR": str(self.repo),
            "REMOTE": str(self.remote),
            "STATUS_FILE": str(self.status),
            "SSH_KEY": str(tmp / "cle"),
            "KNOWN_HOSTS": str(tmp / "known-hosts"),
        }
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.remote)], check=True)

    def run(self, *args, **env):
        return subprocess.run(
            ["bash", str(SCRIPT), *args],
            env={**self.env, **env},
            capture_output=True,
            text=True,
            timeout=60,
        )

    def ok(self, *args, **env):
        result = self.run(*args, **env)
        assert result.returncode == 0, result.stderr
        return result

    def write(self, name, text="contenu\n"):
        path = self.vault / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def delete(self, *names):
        for name in names:
            (self.vault / name).unlink()

    def git(self, *args, repo=None):
        return subprocess.run(
            ["git", "-c", "core.quotepath=false", "--git-dir", str(repo or self.remote), *args],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def files(self, ref="main"):
        return set(filter(None, self.git("ls-tree", "-r", "-z", "--name-only", ref).split("\0")))

    def commits(self, ref="main"):
        return int(self.git("rev-list", "--count", ref))

    def alerts(self, repo=None):
        out = self.git("for-each-ref", "--format=%(refname:short)", "refs/heads/alerte-*", repo=repo)
        return out.split()


@pytest.fixture
def carnet(tmp_path):
    c = Carnet(tmp_path)
    c.ok("init")
    return c


def remplir(c, total):
    names = [f"note-{i:03d}.md" for i in range(total)]
    for i, name in enumerate(names):
        c.write(name, f"note {i}\n")
    c.ok()
    return names


def test_init_idempotente_sans_toucher_au_dossier(tmp_path):
    c = Carnet(tmp_path)
    c.ok("init")
    c.ok("init")
    assert (c.repo / "HEAD").read_text().strip() == "ref: refs/heads/main"
    assert list(c.vault.iterdir()) == []


def test_init_depuis_un_distant_qui_a_deja_un_historique(carnet, tmp_path):
    carnet.write("a.md")
    carnet.ok()
    carnet.ok("init", GIT_DIR=str(tmp_path / "git2"))
    carnet.write("b.md")
    carnet.ok(GIT_DIR=str(tmp_path / "git2"))
    assert carnet.commits() == 2
    assert carnet.files() == {"a.md", "b.md"}


def test_premier_passage(carnet):
    carnet.write(NOTE)
    carnet.write("Index.md")
    carnet.ok()
    assert carnet.files() == {NOTE, "Index.md"}
    assert carnet.git("log", "-1", "--format=%an <%ae>") == "carnet-vps <carnet-vps@localhost>"
    message = carnet.git("log", "-1", "--format=%s")
    assert message.startswith("sauvegarde automatique ")
    datetime.strptime(message.removeprefix("sauvegarde automatique "), "%Y-%m-%d %H:%M")
    assert carnet.status.read_text().strip()


def test_exclusions_et_gitignore_du_dossier_ignore(carnet):
    carnet.write("a.md")
    carnet.write(".gitignore", "*.md\n")
    for name in (
        ".DS_Store",
        "sous/.DS_Store",
        ".tmp-123",
        ".livesync/etat.json",
        ".obsidian/workspace.json",
        ".obsidian/workspace-mobile.json",
        ".trash/vieux.md",
    ):
        carnet.write(name)
    carnet.write(".obsidian/app.json")
    carnet.ok()
    assert carnet.files() == {"a.md", ".gitignore", ".obsidian/app.json"}


def test_contenu_conserve_a_l_octet_pres(carnet):
    (carnet.vault / ".gitattributes").write_text("* text eol=lf\n")
    (carnet.vault / "crlf.md").write_bytes(b"a\r\nb\r\n")
    carnet.ok()
    blob = subprocess.run(
        ["git", "--git-dir", str(carnet.remote), "cat-file", "blob", "main:crlf.md"],
        capture_output=True,
        check=True,
    ).stdout
    assert blob == b"a\r\nb\r\n"


def test_sans_changement(carnet):
    carnet.write("a.md")
    carnet.ok()
    carnet.status.write_text("2000-01-01T00:00:00Z\n")
    carnet.ok()
    assert carnet.commits() == 1
    # Le distant a été vérifié à jour : la réussite est rafraîchie.
    assert not carnet.status.read_text().startswith("2000")


def test_modification(carnet):
    carnet.write(NOTE, "v1\n")
    carnet.ok()
    carnet.write(NOTE, "v2\n")
    carnet.ok()
    assert carnet.commits() == 2
    assert carnet.git("show", f"main:{NOTE}") == "v2"


def test_suppression_simple(carnet):
    names = remplir(carnet, 20)
    carnet.delete(*names[:3])
    carnet.ok()
    assert carnet.files() == set(names[3:])


@pytest.mark.parametrize("total, disparus", [(20, 10), (200, 20)])
def test_sous_les_seuils(carnet, total, disparus):
    names = remplir(carnet, total)
    carnet.delete(*names[:disparus])
    carnet.ok()
    assert carnet.files() == set(names[disparus:])


def test_suppression_massive(carnet):
    names = remplir(carnet, 30)
    carnet.delete(*names[:11])
    main = carnet.git("rev-parse", "main")
    carnet.status.write_text("2000-01-01T00:00:00Z\n")

    result = carnet.run()
    assert result.returncode != 0
    assert "suppression" in result.stderr.lower()
    assert carnet.git("rev-parse", "main") == main
    alerts = carnet.alerts()
    assert len(alerts) == 1
    assert alerts[0].startswith("alerte-suppressions-")
    assert carnet.files(alerts[0]) == set(names[11:])
    assert carnet.status.read_text().startswith("2000")

    # Même état : pas de branche en plus.
    assert carnet.run().returncode != 0
    assert carnet.alerts() == alerts

    carnet.ok(ACCEPT_DELETIONS="1")
    assert carnet.files() == set(names[11:])


def test_alerte_poussee_apres_panne(carnet):
    names = remplir(carnet, 30)
    carnet.delete(*names[:11])
    hors_ligne = carnet.tmp / "hors-ligne.git"
    carnet.remote.rename(hors_ligne)
    assert carnet.run().returncode != 0
    hors_ligne.rename(carnet.remote)
    assert carnet.run().returncode != 0
    assert len(carnet.alerts()) == 1
    assert carnet.alerts() == carnet.alerts(repo=carnet.repo)


def test_renommage_massif_accepte(carnet):
    names = remplir(carnet, 30)
    (carnet.vault / "archive").mkdir()
    for name in names:
        (carnet.vault / name).rename(carnet.vault / "archive" / name)
    carnet.ok()
    assert carnet.files() == {f"archive/{name}" for name in names}


def test_dossier_vide(carnet):
    carnet.write("a.md")
    carnet.ok()
    carnet.delete("a.md")
    for env in ({}, {"ACCEPT_DELETIONS": "1"}):
        assert carnet.run(**env).returncode != 0
    assert carnet.commits() == 1
    assert carnet.git("rev-list", "--count", "main", repo=carnet.repo) == "1"


def test_dossier_absent(carnet):
    carnet.write("a.md")
    carnet.ok()
    shutil.rmtree(carnet.vault)
    result = carnet.run()
    assert result.returncode != 0
    assert result.stderr
    assert carnet.commits() == 1
    assert not carnet.vault.exists()


def test_premier_passage_sur_dossier_sans_fichier(carnet):
    carnet.ok()
    assert not carnet.status.exists()


def test_push_echoue_puis_repris(carnet):
    carnet.write("a.md")
    hors_ligne = carnet.tmp / "hors-ligne.git"
    carnet.remote.rename(hors_ligne)
    result = carnet.run()
    assert result.returncode != 0
    assert result.stderr
    assert not carnet.status.exists()
    hors_ligne.rename(carnet.remote)
    carnet.ok()
    assert carnet.commits() == 1
    assert carnet.status.exists()


@pytest.mark.parametrize("changement_local", [True, False])
def test_divergence(carnet, tmp_path, changement_local):
    carnet.write("a.md")
    carnet.ok()
    autre = tmp_path / "autre"
    ident = ["-c", "user.name=x", "-c", "user.email=x@localhost"]
    subprocess.run(["git", "clone", "-q", str(carnet.remote), str(autre)], check=True)
    subprocess.run(["git", "-C", str(autre), *ident, "commit", "-q", "--allow-empty", "-m", "x"], check=True)
    subprocess.run(["git", "-C", str(autre), "push", "-q"], check=True)
    distant = carnet.git("rev-parse", "main")
    if changement_local:
        carnet.write("b.md")

    result = carnet.run()
    assert result.returncode != 0
    assert "divergé" in result.stderr
    assert carnet.git("rev-parse", "main") == distant


def test_verrou(carnet):
    carnet.write("a.md")
    with open(f"{carnet.repo}.lock", "w") as verrou:
        fcntl.flock(verrou, fcntl.LOCK_EX)
        result = carnet.run()
    assert result.returncode != 0
    assert "en cours" in result.stderr
    assert not carnet.status.exists()
    carnet.ok()


def test_check(carnet):
    assert carnet.run("check").returncode != 0
    carnet.write("a.md")
    carnet.ok()
    carnet.ok("check")
    for heures, attendu in ((2, 0), (4, 1)):
        date = datetime.now(timezone.utc) - timedelta(hours=heures)
        carnet.status.write_text(date.strftime("%Y-%m-%dT%H:%M:%SZ\n"))
        assert carnet.run("check").returncode == attendu
    carnet.status.write_text("n'importe quoi\n")
    assert carnet.run("check").returncode != 0


def test_rien_ecrit_dans_le_dossier(carnet):
    carnet.write(NOTE)
    for i in range(30):
        carnet.write(f"n{i}.md", f"{i}\n")

    def photo():
        return {
            str(p.relative_to(carnet.vault)): (p.stat().st_mtime_ns, p.stat().st_mode, p.stat().st_uid)
            for p in [carnet.vault, *carnet.vault.rglob("*")]
        }

    avant = photo()
    carnet.ok("init")
    carnet.ok()
    carnet.ok()
    carnet.ok("check")
    assert photo() == avant


def test_sortie_sans_nom_de_note(carnet):
    secrets = [f"Secret perso × {i}.md" for i in range(30)]
    for i, name in enumerate(secrets):
        carnet.write(name, f"contenu-confidentiel {i}\n")
    sorties = [carnet.run()]
    carnet.write(secrets[0], "contenu-confidentiel modifié\n")
    sorties.append(carnet.run())
    carnet.delete(*secrets[:12])
    sorties.append(carnet.run())
    sorties.append(carnet.run(ACCEPT_DELETIONS="1"))
    for result in sorties:
        texte = result.stdout + result.stderr
        assert "Secret" not in texte
        assert "confidentiel" not in texte


def test_depot_git_imbrique_refuse(carnet):
    carnet.write("a.md")
    temoin = carnet.tmp / "execute"
    sous = carnet.vault / "piege"
    subprocess.run(["git", "init", "-q", str(sous)], check=True)
    subprocess.run(["git", "-C", str(sous), "config", "core.fsmonitor", f"touch {temoin}"], check=True)
    result = carnet.run()
    assert result.returncode != 0
    assert "piege" not in result.stdout + result.stderr
    assert not temoin.exists()


def test_config_git_et_hooks_ignores(carnet):
    temoin = carnet.tmp / "execute"
    hooks = carnet.repo / "hooks"
    hooks.mkdir(exist_ok=True)
    for nom in ("pre-push", "reference-transaction"):
        (hooks / nom).write_text(f"#!/bin/sh\ntouch {temoin}\n")
        (hooks / nom).chmod(0o755)
    carnet.write(".git/config", f"[core]\n\tfsmonitor = touch {temoin}\n")
    carnet.write("a.md")
    carnet.ok()
    assert not temoin.exists()
    assert carnet.files() == {"a.md"}


def test_options_ssh(carnet):
    bin_dir = carnet.tmp / "bin"
    bin_dir.mkdir()
    trace = carnet.tmp / "ssh.txt"
    (bin_dir / "ssh").write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" >> "{trace}"\nexit 255\n')
    (bin_dir / "ssh").chmod(0o755)
    subprocess.run(
        ["git", "--git-dir", str(carnet.repo), "remote", "set-url", "origin", "git@exemple.invalid:x/y.git"],
        check=True,
    )
    carnet.write("a.md")
    env = {"PATH": f"{bin_dir}:{os.environ['PATH']}", "REMOTE": ""}
    assert carnet.run(**env).returncode != 0
    args = trace.read_text().splitlines()
    assert carnet.env["SSH_KEY"] in args
    assert "IdentitiesOnly=yes" in args
    assert "StrictHostKeyChecking=yes" in args
    assert f"UserKnownHostsFile={carnet.env['KNOWN_HOSTS']}" in args


@pytest.mark.parametrize("commande", ["ls-files", "update-index"])
def test_lecture_partielle_rien_enregistre(carnet, commande):
    carnet.write("a.md")
    carnet.write("b.md")
    carnet.ok()
    carnet.write("c.md")
    bin_dir = carnet.tmp / "bin"
    bin_dir.mkdir()
    vrai = shutil.which("git")
    # Faux git : ne traite que le premier fichier puis échoue, comme une lecture interrompue.
    partiel = {
        "ls-files": f'{vrai} "$@" | head -z -n 1',
        "update-index": f'head -z -n 1 | {vrai} "$@"',
    }[commande]
    (bin_dir / "git").write_text(
        f'#!/bin/sh\nfor a in "$@"; do\n  if [ "$a" = {commande} ]; then {partiel}; exit 128; fi\n'
        f'done\nexec {vrai} "$@"\n'
    )
    (bin_dir / "git").chmod(0o755)
    result = carnet.run(PATH=f"{bin_dir}:{os.environ['PATH']}")
    assert result.returncode != 0
    assert result.stderr
    assert carnet.commits() == 1
