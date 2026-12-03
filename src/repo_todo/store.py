"""Tehtävien tallennus repon juuren .todo.json-tiedostoon."""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from pathlib import Path

TIEDOSTONIMI = ".todo.json"
PRIORITEETIT = ("korkea", "normaali", "matala")
_PRIO_JARJESTYS = {p: i for i, p in enumerate(PRIORITEETIT)}


class TodoVirhe(Exception):
    """Käyttäjälle näytettävä virhe."""


_ISO_PAIVA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SUHTEELLINEN = re.compile(r"^\+(\d+)$")


def jasenna_paiva(teksti: str, tanaan: date) -> date:
    """Muuttaa käyttäjän antaman päivän päivämääräksi.

    Hyväksytyt muodot: ISO-päivä (2026-12-20), `tanaan`, `huomenna` ja `+N` (N päivän päästä).
    """
    arvo = teksti.strip().lower()
    if arvo in ("tanaan", "tänään"):
        return tanaan
    if arvo == "huomenna":
        return tanaan + timedelta(days=1)
    osuma = _SUHTEELLINEN.match(arvo)
    if osuma:
        return tanaan + timedelta(days=int(osuma.group(1)))
    if _ISO_PAIVA.match(arvo):
        try:
            return date.fromisoformat(arvo)
        except ValueError:
            pass
    raise TodoVirhe(
        f"Tuntematon päivä: {teksti!r}. Käytä muotoa 2026-12-20, tanaan, huomenna tai +N."
    )


@dataclass
class Tehtava:
    id: int
    teksti: str
    prioriteetti: str = "normaali"
    tagit: list[str] = field(default_factory=list)
    luotu: str = ""
    valmis: str | None = None
    lahde: str | None = None  # esim. "src/app.py:12", jos tuotu koodista
    mennessa: str | None = None  # määräpäivä ISO-muodossa; puuttuu vanhoista tiedostoista

    @property
    def on_valmis(self) -> bool:
        return self.valmis is not None

    def on_myohassa(self, tanaan: date) -> bool:
        """Avoin tehtävä, jonka määräpäivä on ennen tätä päivää. Määräpäivänä ei vielä ole myöhässä."""
        return not self.on_valmis and self.mennessa is not None and self.mennessa < tanaan.isoformat()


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
        mennessa: date | None = None,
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
            mennessa=mennessa.isoformat() if mennessa else None,
        )
        self.tehtavat.append(t)
        return t

    def hae(self, tunniste: int) -> Tehtava:
        for t in self.tehtavat:
            if t.id == tunniste:
                return t
        raise TodoVirhe(f"Tehtävää #{tunniste} ei löydy.")

    def muokkaa(
        self,
        tunniste: int,
        teksti: str | None = None,
        prioriteetti: str | None = None,
        lisaa_tagit: list[str] | None = None,
        poista_tagit: list[str] | None = None,
        mennessa: date | None = None,
        poista_mennessa: bool = False,
    ) -> Tehtava:
        """Muuttaa annetut kentät. Kaikki tarkistetaan ennen kuin mitään muutetaan."""
        t = self.hae(tunniste)
        lisaa_tagit = lisaa_tagit or []
        poista_tagit = poista_tagit or []
        muutoksia = (
            teksti is not None
            or prioriteetti is not None
            or lisaa_tagit
            or poista_tagit
            or mennessa is not None
            or poista_mennessa
        )
        if not muutoksia:
            raise TodoVirhe("Anna vähintään yksi muutos.")
        if mennessa is not None and poista_mennessa:
            raise TodoVirhe("Määräpäivää ei voi sekä asettaa että poistaa.")
        if teksti is not None:
            teksti = teksti.strip()
            if not teksti:
                raise TodoVirhe("Tehtävän teksti on tyhjä.")
        if prioriteetti is not None and prioriteetti not in PRIORITEETIT:
            raise TodoVirhe(f"Tuntematon prioriteetti: {prioriteetti}")
        ristiin = set(lisaa_tagit) & set(poista_tagit)
        if ristiin:
            raise TodoVirhe(f"Tagia ei voi sekä lisätä että poistaa: {', '.join(sorted(ristiin))}")
        puuttuvat = set(poista_tagit) - set(t.tagit)
        if puuttuvat:
            raise TodoVirhe(f"Tehtävällä #{t.id} ei ole tagia: {', '.join(sorted(puuttuvat))}")

        if teksti is not None:
            t.teksti = teksti
        if prioriteetti is not None:
            t.prioriteetti = prioriteetti
        if lisaa_tagit or poista_tagit:
            t.tagit = sorted((set(t.tagit) | set(lisaa_tagit)) - set(poista_tagit))
        if mennessa is not None:
            t.mennessa = mennessa.isoformat()
        elif poista_mennessa:
            t.mennessa = None
        return t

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

    def listaa(
        self,
        kaikki: bool = False,
        tagi: str | None = None,
        myohassa: bool = False,
        paiva: date | None = None,
    ) -> list[Tehtava]:
        """Järjestys: avoimet ensin, sitten prioriteetti, määräpäivä (puuttuva viimeisenä) ja id.

        `myohassa=True` rajaa avoimiin tehtäviin, joiden määräpäivä on ennen päivää `paiva`.
        """
        tanaan = paiva or date.today()
        tulos = [
            t
            for t in self.tehtavat
            if (kaikki or not t.on_valmis)
            and (tagi is None or tagi in t.tagit)
            and (not myohassa or t.on_myohassa(tanaan))
        ]
        return sorted(
            tulos,
            key=lambda t: (
                t.on_valmis,
                _PRIO_JARJESTYS[t.prioriteetti],
                t.mennessa is None,
                t.mennessa or "",
                t.id,
            ),
        )
