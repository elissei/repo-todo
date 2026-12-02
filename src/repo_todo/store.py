"""Tehtävien tallennus repon juuren .todo.json-tiedostoon."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

TIEDOSTONIMI = ".todo.json"
PRIORITEETIT = ("korkea", "normaali", "matala")
_PRIO_JARJESTYS = {p: i for i, p in enumerate(PRIORITEETIT)}


class TodoVirhe(Exception):
    """Käyttäjälle näytettävä virhe."""


@dataclass
class Tehtava:
    id: int
    teksti: str
    prioriteetti: str = "normaali"
    tagit: list[str] = field(default_factory=list)
    luotu: str = ""
    valmis: str | None = None
    lahde: str | None = None  # esim. "src/app.py:12", jos tuotu koodista

    @property
    def on_valmis(self) -> bool:
        return self.valmis is not None


def etsi_juuri(alku: Path) -> Path:
    """Palauttaa lähimmän git-repon juuren tai alkukansion, jos repoa ei löydy."""
    alku = alku.resolve()
    for kansio in (alku, *alku.parents):
        if (kansio / ".git").exists():
            return kansio
    return alku


class Varasto:
    def __init__(self, polku: Path):
        self.polku = polku
        self.tehtavat: list[Tehtava] = []
        if polku.exists():
            self._lue()

    def _lue(self) -> None:
        try:
            data = json.loads(self.polku.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise TodoVirhe(f"{self.polku} ei ole kelvollista JSONia: {e}") from e
        self.tehtavat = [Tehtava(**t) for t in data.get("tehtavat", [])]

    def tallenna(self) -> None:
        data = {"versio": 1, "tehtavat": [asdict(t) for t in self.tehtavat]}
        teksti = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        valiaikainen = self.polku.with_suffix(".tmp")
        valiaikainen.write_text(teksti, encoding="utf-8", newline="\n")
        os.replace(valiaikainen, self.polku)

    def _seuraava_id(self) -> int:
        return max((t.id for t in self.tehtavat), default=0) + 1

    def lisaa(
        self,
        teksti: str,
        prioriteetti: str = "normaali",
        tagit: list[str] | None = None,
        lahde: str | None = None,
        paiva: date | None = None,
    ) -> Tehtava:
        teksti = teksti.strip()
        if not teksti:
            raise TodoVirhe("Tehtävän teksti on tyhjä.")
        if prioriteetti not in PRIORITEETIT:
            raise TodoVirhe(f"Tuntematon prioriteetti: {prioriteetti}")
        t = Tehtava(
            id=self._seuraava_id(),
            teksti=teksti,
            prioriteetti=prioriteetti,
            tagit=sorted(set(tagit or [])),
            luotu=(paiva or date.today()).isoformat(),
            lahde=lahde,
        )
        self.tehtavat.append(t)
        return t

    def hae(self, tunniste: int) -> Tehtava:
        for t in self.tehtavat:
            if t.id == tunniste:
                return t
        raise TodoVirhe(f"Tehtävää #{tunniste} ei löydy.")

    def merkitse_valmiiksi(self, tunniste: int, paiva: date | None = None) -> Tehtava:
        t = self.hae(tunniste)
        t.valmis = (paiva or date.today()).isoformat()
        return t

    def palauta(self, tunniste: int) -> Tehtava:
        t = self.hae(tunniste)
        t.valmis = None
        return t

    def poista(self, tunniste: int) -> Tehtava:
        t = self.hae(tunniste)
        self.tehtavat.remove(t)
        return t

    def listaa(self, kaikki: bool = False, tagi: str | None = None) -> list[Tehtava]:
        tulos = [
            t
            for t in self.tehtavat
            if (kaikki or not t.on_valmis) and (tagi is None or tagi in t.tagit)
        ]
        return sorted(tulos, key=lambda t: (t.on_valmis, _PRIO_JARJESTYS[t.prioriteetti], t.id))
