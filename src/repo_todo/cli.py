"""Komentorivikäyttöliittymä: `todo lisaa|lista|muokkaa|valmis|palauta|poista|skannaa|vie`."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from . import __version__
from .scan import skannaa
from .store import (
    PRIORITEETIT,
    TIEDOSTONIMI,
    Tehtava,
    TodoVirhe,
    Varasto,
    etsi_juuri,
    jasenna_paiva,
)

_PRIO_MERKKI = {"korkea": "!", "normaali": " ", "matala": "·"}
_PVM_OHJE = "määräpäivä: 2026-12-20, tanaan, huomenna tai +N (päivää)"


def _muotoile(t: Tehtava, tanaan: date) -> str:
    ruutu = "[x]" if t.on_valmis else "[ ]"
    osat = [f"{t.id:>3} {ruutu} {_PRIO_MERKKI[t.prioriteetti]} {t.teksti}"]
    if t.mennessa:
        if t.on_myohassa(tanaan):
            osat.append(f"MYÖHÄSSÄ (mennessä {t.mennessa})")
        else:
            osat.append(f"(mennessä {t.mennessa})")
    if t.tagit:
        osat.append(" ".join(f"#{tagi}" for tagi in t.tagit))
    if t.lahde:
        osat.append(f"({t.lahde})")
    return "  ".join(osat)


def _markdown(tehtavat: list[Tehtava], tanaan: date) -> str:
    rivit = []
    for t in tehtavat:
        ruutu = "x" if t.on_valmis else " "
        lisa = ""
        if t.prioriteetti == "korkea":
            lisa += " **(korkea)**"
        if t.mennessa:
            if t.on_myohassa(tanaan):
                lisa += f" **myöhässä, mennessä {t.mennessa}**"
            else:
                lisa += f" (mennessä {t.mennessa})"
        if t.tagit:
            lisa += " " + " ".join(f"`#{tagi}`" for tagi in t.tagit)
        if t.lahde:
            lisa += f" — `{t.lahde}`"
        rivit.append(f"- [{ruutu}] {t.teksti}{lisa}")
    return "\n".join(rivit)


def rakenna_jasennin() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="todo",
        description=f"Projektikohtainen todo-lista. Tehtävät tallennetaan repon juureen tiedostoon {TIEDOSTONIMI}.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    p.add_argument("-C", "--kansio", type=Path, default=None, help="aja kuin tästä kansiosta (oletus: nykyinen)")
    ali = p.add_subparsers(dest="komento", required=True, metavar="KOMENTO")

    s = ali.add_parser("lisaa", help="lisää tehtävä")
    s.add_argument("teksti", nargs="+")
    s.add_argument("-p", "--prio", choices=PRIORITEETIT, default="normaali")
    s.add_argument("-t", "--tagi", action="append", default=[], help="voi antaa useamman kerran")
    s.add_argument("--mennessa", metavar="PVM", help=_PVM_OHJE)

    s = ali.add_parser("lista", help="näytä avoimet tehtävät")
    s.add_argument("-a", "--kaikki", action="store_true", help="näytä myös valmiit")
    s.add_argument("-t", "--tagi")
    s.add_argument("--myohassa", action="store_true", help="vain avoimet, joiden määräpäivä on mennyt")

    s = ali.add_parser("muokkaa", help="muuta tehtävän tekstiä, prioriteettia, tageja tai määräpäivää")
    s.add_argument("id", type=int)
    s.add_argument("--teksti", nargs="+", help="uusi teksti")
    s.add_argument("-p", "--prio", choices=PRIORITEETIT, default=None)
    s.add_argument("-t", "--tagi", action="append", default=[], help="lisää tagi (voi antaa useamman kerran)")
    s.add_argument("--poista-tagi", action="append", default=[], metavar="TAGI", help="poista tagi (voi antaa useamman kerran)")
    ryhma = s.add_mutually_exclusive_group()
    ryhma.add_argument("--mennessa", metavar="PVM", help=_PVM_OHJE)
    ryhma.add_argument("--ei-maarapaivaa", action="store_true", help="poista määräpäivä")

    for nimi, ohje in (("valmis", "merkitse valmiiksi"), ("palauta", "palauta avoimeksi"), ("poista", "poista pysyvästi")):
        s = ali.add_parser(nimi, help=ohje)
        s.add_argument("id", type=int, nargs="+")

    s = ali.add_parser("skannaa", help="etsi TODO/FIXME/HACK-kommentit koodista")
    s.add_argument("--tuo", action="store_true", help="lisää uudet löydöt tehtäviksi tagilla #koodi")

    s = ali.add_parser("vie", help="tulosta lista Markdown-tarkistuslistana (esim. PR-kuvaukseen)")
    s.add_argument("-a", "--kaikki", action="store_true")
    s.add_argument("-t", "--tagi")
    return p


def _tuo(varasto: Varasto, juuri: Path, out) -> None:
    loydot = skannaa(juuri)
    # Rivinumero muuttuu helposti, joten duplikaatti tunnistetaan tiedostosta ja tekstistä.
    olemassa = {
        (t.lahde.rsplit(":", 1)[0], t.teksti) for t in varasto.tehtavat if t.lahde
    }
    uusia = 0
    for l in loydot:
        teksti = l.teksti or l.merkki
        if (l.tiedosto, teksti) in olemassa:
            continue
        prio = "korkea" if l.merkki == "FIXME" else "normaali"
        t = varasto.lisaa(teksti, prioriteetti=prio, tagit=["koodi"], lahde=l.sijainti)
        olemassa.add((l.tiedosto, teksti))
        print(f"Lisätty #{t.id}: {teksti}  ({l.sijainti})", file=out)
        uusia += 1
    print(f"Löytöjä {len(loydot)}, uusia tehtäviä {uusia}.", file=out)


def main(argv: list[str] | None = None, out=None, tanaan: date | None = None) -> int:
    """`tanaan` korvaa järjestelmän päivämäärän (testejä varten)."""
    if tanaan is None:
        tanaan = date.today()
    if out is None:
        out = sys.stdout
        # Vanha Windows-konsoli ei välttämättä osaa kaikkia merkkejä; älä kaadu niihin.
        if hasattr(out, "reconfigure"):
            out.reconfigure(errors="replace")
    args = rakenna_jasennin().parse_args(argv)
    juuri = etsi_juuri(args.kansio or Path.cwd())
    try:
        varasto = Varasto(juuri / TIEDOSTONIMI)
        k = args.komento
        if k == "lisaa":
            mennessa = jasenna_paiva(args.mennessa, tanaan) if args.mennessa else None
            t = varasto.lisaa(" ".join(args.teksti), args.prio, args.tagi, paiva=tanaan, mennessa=mennessa)
            varasto.tallenna()
            print(f"Lisätty #{t.id}: {t.teksti}", file=out)
        elif k == "lista":
            tehtavat = varasto.listaa(args.kaikki, args.tagi, myohassa=args.myohassa, paiva=tanaan)
            if not tehtavat:
                print("Ei myöhässä olevia tehtäviä." if args.myohassa else "Ei tehtäviä.", file=out)
            for t in tehtavat:
                print(_muotoile(t, tanaan), file=out)
        elif k == "muokkaa":
            t = varasto.muokkaa(
                args.id,
                teksti=" ".join(args.teksti) if args.teksti else None,
                prioriteetti=args.prio,
                lisaa_tagit=args.tagi,
                poista_tagit=args.poista_tagi,
                mennessa=jasenna_paiva(args.mennessa, tanaan) if args.mennessa else None,
                poista_mennessa=args.ei_maarapaivaa,
            )
            varasto.tallenna()
            print(f"Muokattu: {_muotoile(t, tanaan).strip()}", file=out)
        elif k in ("valmis", "palauta", "poista"):
            toiminto = {
                "valmis": (lambda i: varasto.merkitse_valmiiksi(i, paiva=tanaan), "Valmis"),
                "palauta": (varasto.palauta, "Palautettu"),
                "poista": (varasto.poista, "Poistettu"),
            }[k]
            # Tarkistetaan kaikki tunnisteet ennen muutoksia, ettei tiedosto jää puolivalmiiksi.
            for tunniste in args.id:
                varasto.hae(tunniste)
            for tunniste in args.id:
                t = toiminto[0](tunniste)
                print(f"{toiminto[1]} #{t.id}: {t.teksti}", file=out)
            varasto.tallenna()
        elif k == "skannaa":
            if args.tuo:
                _tuo(varasto, juuri, out)
                varasto.tallenna()
            else:
                loydot = skannaa(juuri)
                for l in loydot:
                    print(f"{l.sijainti}: {l.merkki} {l.teksti}".rstrip(), file=out)
                print(f"Löytöjä {len(loydot)}.", file=out)
        elif k == "vie":
            print(_markdown(varasto.listaa(args.kaikki, args.tagi, paiva=tanaan), tanaan), file=out)
    except TodoVirhe as e:
        print(f"Virhe: {e}", file=sys.stderr)
        return 1
    return 0
