"""TODO-, FIXME- ja HACK-kommenttien etsiminen lähdekoodista."""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .store import TIEDOSTONIMI

MERKIT = ("TODO", "FIXME", "HACK", "XXX")
# Merkin edessä pitää olla kommentin alku, jotta esim. muuttuja "todo_lista" ei osu.
_KOMMENTTI = re.compile(
    r"(?:#|//|--|;|/\*|<!--)\s*(" + "|".join(MERKIT) + r")\b[:\s]*(.*)"
)
_LOPPU = re.compile(r"\s*(?:\*/|-->)\s*$")
_OHITETTAVAT_KANSIOT = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build"}
_MAKSIMIKOKO = 1_000_000  # tavua


@dataclass(frozen=True)
class Loyto:
    tiedosto: str  # repon juuresta, kauttaviivoin
    rivi: int
    merkki: str
    teksti: str

    @property
    def sijainti(self) -> str:
        return f"{self.tiedosto}:{self.rivi}"


def _git_tiedostot(juuri: Path) -> list[str] | None:
    try:
        tulos = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=juuri,
            capture_output=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return [p for p in tulos.stdout.decode("utf-8").split("\0") if p]


def _kaikki_tiedostot(juuri: Path) -> list[str]:
    tulos = []
    for kansio, alikansiot, tiedostot in os.walk(juuri):
        alikansiot[:] = sorted(
            k for k in alikansiot if k not in _OHITETTAVAT_KANSIOT and not k.startswith(".")
        )
        for nimi in sorted(tiedostot):
            tulos.append(Path(kansio, nimi).relative_to(juuri).as_posix())
    return tulos


def etsi_rivilta(rivi: str) -> tuple[str, str] | None:
    osuma = _KOMMENTTI.search(rivi)
    if not osuma:
        return None
    teksti = _LOPPU.sub("", osuma.group(2)).strip()
    return osuma.group(1), teksti


def skannaa(juuri: Path) -> list[Loyto]:
    """Käy läpi gitin tuntemat tiedostot (tai kaikki, jos git puuttuu)."""
    tiedostot = _git_tiedostot(juuri)
    if tiedostot is None:
        tiedostot = _kaikki_tiedostot(juuri)
    loydot: list[Loyto] = []
    for suhteellinen in sorted(tiedostot):
        if Path(suhteellinen).name == TIEDOSTONIMI:
            continue
        polku = juuri / suhteellinen
        try:
            if not polku.is_file() or polku.stat().st_size > _MAKSIMIKOKO:
                continue
            sisalto = polku.read_bytes()
        except OSError:
            continue
        if b"\0" in sisalto[:8000]:
            continue  # binääritiedosto
        teksti = sisalto.decode("utf-8", errors="replace")
        for numero, rivi in enumerate(teksti.splitlines(), start=1):
            osuma = etsi_rivilta(rivi)
            if osuma:
                merkki, kuvaus = osuma
                loydot.append(Loyto(suhteellinen, numero, merkki, kuvaus))
    return loydot
