#!/usr/bin/env python3
"""Compare deux dossiers de carnet : noms normalisés en NFC et contenus en SHA-256.

Usage : compare-carnet.py DOSSIER_A DOSSIER_B   (code 0 si identiques)
Les dossiers cachés (.obsidian, .git...) et les fichiers cachés sont ignorés.
"""

import os
import sys
import hashlib
import unicodedata
from pathlib import Path


def scan(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in files:
            if name.startswith("."):
                continue
            p = Path(base) / name
            key = unicodedata.normalize("NFC", str(p.relative_to(root)))
            if key in out:
                sys.exit(f"Doublon après normalisation : {key}")
            out[key] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


a, b = scan(Path(sys.argv[1])), scan(Path(sys.argv[2]))
diffs = [f"absent de B : {k}" for k in sorted(a.keys() - b.keys())]
diffs += [f"absent de A : {k}" for k in sorted(b.keys() - a.keys())]
diffs += [f"contenu différent : {k}" for k in sorted(a.keys() & b.keys()) if a[k] != b[k]]
print("\n".join(diffs) or f"IDENTIQUES : {len(a)} fichiers")
sys.exit(bool(diffs) or not a)
