# repo-todo

[![Testit](https://github.com/elissei/repo-todo/actions/workflows/testit.yml/badge.svg)](https://github.com/elissei/repo-todo/actions/workflows/testit.yml)

Projektikohtainen todo-lista komentoriville. Tehtävät tallentuvat git-repon juureen tiedostoon `.todo.json`, joten jokaisella projektilla on oma listansa, joka kulkee koodin mukana (tai jätetään `.gitignore`en, jos lista on vain omaan käyttöön).

- `todo lisaa` lisää tehtävän, jolle voi antaa prioriteetin, tageja ja määräpäivän (`--mennessa 2026-12-20`, `tanaan`, `huomenna` tai `+7`).
- `todo lista` näyttää määräpäivät ja merkitsee myöhässä olevat avoimet tehtävät sanalla `MYÖHÄSSÄ`. `--myohassa` näyttää vain ne.
- `todo muokkaa` muuttaa tehtävän tekstiä, prioriteettia, tageja tai määräpäivää.
- `todo skannaa` etsii koodista `TODO`-, `FIXME`-, `HACK`- ja `XXX`-kommentit. `--tuo` lisää ne tehtäviksi, eikä sama kommentti tule toiseen kertaan, vaikka sen rivinumero muuttuisi.
- `todo vie` tulostaa listan Markdown-tarkistuslistana, jonka voi liittää esimerkiksi PR:n kuvaukseen tai issueen.
- Komennot toimivat repon missä tahansa alikansiossa, koska juuri haetaan `.git`-kansion perusteella. Repon ulkopuolella käytetään nykyistä kansiota.

Henkilökohtaiset tehtävät ja muistutukset hoitaa erillinen `telegram-avustaja`. Tämä työkalu on pelkästään koodiprojektien tehtäville.

![Animaatio: kolme tehtävää lisätään, listataan, yksi muokataan ja yksi merkitään valmiiksi](docs/demo.svg)

Animaatio on tehty ajamalla oikeat komennot keksityllä datalla (`python scripts/demo_svg.py`).

Toteutus on Python 3.11+ ja pelkkä vakiokirjasto (argparse, json, re, subprocess). Ajonaikaisia riippuvuuksia ei ole. Skannaus käyttää komentoa `git ls-files`, joten `.gitignore`ssa olevat tiedostot ohitetaan. Jos git puuttuu, käydään läpi kaikki tiedostot paitsi esimerkiksi `.venv` ja `node_modules`.

## Asennus

Pelkkä käyttö (vaatii gitin ja Python 3.11+):

```powershell
pip install git+https://github.com/elissei/repo-todo@v0.2.0
```

Komento kannattaa asentaa venviin tai `pipx`:llä (`pipx install git+https://github.com/elissei/repo-todo@v0.2.0`), jotta `todo` ei sekoitu muihin samannimisiin komentoihin.

### Kehitys (Windows, PowerShell)

```powershell
git clone https://github.com/elissei/repo-todo
```
```powershell
cd repo-todo
```
```powershell
py -3 -m venv .venv
```
```powershell
.\.venv\Scripts\Activate.ps1
```
```powershell
python -m pip install -e ".[dev]"
```

Asennuksen jälkeen komento `todo` on käytettävissä, kun venv on aktiivinen. Ilman asennusta saman saa komennolla `python -m repo_todo`.

## Käyttöesimerkki

Esimerkin data on keksittyä, ja se on ajettu 3.12.2026. Siksi `huomenna` on 2026-12-04, ja 2026-12-01 on jo myöhässä.

```text
> todo lisaa "Lisää asiakasnumero laskun PDF:ään" -p korkea -t laskutus --mennessa 2026-12-20
Lisätty #1: Lisää asiakasnumero laskun PDF:ään

> todo lisaa "Päivitä README:n asennusohje" -t docs --mennessa 2026-12-01
Lisätty #2: Päivitä README:n asennusohje

> todo lisaa "Korjaa ALV-pyöristys" -t laskutus --mennessa huomenna
Lisätty #3: Korjaa ALV-pyöristys

> todo lisaa "Kokeile tummaa teemaa" -p matala
Lisätty #4: Kokeile tummaa teemaa

> todo lista
  1 [ ] ! Lisää asiakasnumero laskun PDF:ään  (mennessä 2026-12-20)  #laskutus
  2 [ ]   Päivitä README:n asennusohje  MYÖHÄSSÄ (mennessä 2026-12-01)  #docs
  3 [ ]   Korjaa ALV-pyöristys  (mennessä 2026-12-04)  #laskutus
  4 [ ] · Kokeile tummaa teemaa

> todo lista --myohassa
  2 [ ]   Päivitä README:n asennusohje  MYÖHÄSSÄ (mennessä 2026-12-01)  #docs

> todo muokkaa 3 -p korkea --mennessa +7
Muokattu: 3 [ ] ! Korjaa ALV-pyöristys  (mennessä 2026-12-10)  #laskutus

> todo muokkaa 4 -t ui --mennessa 2026-12-31
Muokattu: 4 [ ] · Kokeile tummaa teemaa  (mennessä 2026-12-31)  #ui

> todo valmis 2
Valmis #2: Päivitä README:n asennusohje

> todo vie --kaikki
- [ ] Korjaa ALV-pyöristys **(korkea)** (mennessä 2026-12-10) `#laskutus`
- [ ] Lisää asiakasnumero laskun PDF:ään **(korkea)** (mennessä 2026-12-20) `#laskutus`
- [ ] Kokeile tummaa teemaa (mennessä 2026-12-31) `#ui`
- [x] Päivitä README:n asennusohje (mennessä 2026-12-01) `#docs`
```

Lista järjestetään näin: avoimet ensin, sitten prioriteetti (`!` korkea, tyhjä normaali, `·` matala), sitten määräpäivä (tehtävät ilman määräpäivää viimeisinä) ja lopuksi numero. Tehtävä on myöhässä vasta määräpäivän jälkeisenä päivänä, ja valmiita tehtäviä ei merkitä myöhästyneiksi. `vie` lihavoi myöhässä olevat avoimet tehtävät.

`todo skannaa` listaa koodin `TODO`-, `FIXME`-, `HACK`- ja `XXX`-kommentit muodossa `tiedosto:rivi: MERKKI teksti`. `todo skannaa --tuo` lisää ne tehtäviksi tagilla `#koodi`. FIXME saa korkean prioriteetin, ja muut saavat normaalin.

## Komennot

| Komento | Kuvaus |
|---|---|
| `todo lisaa TEKSTI [-p korkea\|normaali\|matala] [-t TAGI ...] [--mennessa PVM]` | lisää tehtävä |
| `todo lista [-a] [-t TAGI] [--myohassa]` | avoimet tehtävät (`-a` näyttää myös valmiit, `--myohassa` vain myöhässä olevat) |
| `todo muokkaa ID [--teksti TEKSTI] [-p PRIO] [-t TAGI ...] [--poista-tagi TAGI ...] [--mennessa PVM \| --ei-maarapaivaa]` | muuta tehtävää, vähintään yksi muutos |
| `todo valmis ID [ID ...]` | merkitse valmiiksi |
| `todo palauta ID [ID ...]` | palauta avoimeksi |
| `todo poista ID [ID ...]` | poista pysyvästi |
| `todo skannaa [--tuo]` | listaa kommentit koodista, `--tuo` lisää ne tehtäviksi |
| `todo vie [-a] [-t TAGI]` | Markdown-tarkistuslista |
| `todo -C KANSIO ...` | aja kuin annetusta kansiosta |

`PVM` on ISO-päivä (`2026-12-20`), `tanaan`, `huomenna` tai `+N` (N päivän päästä).

Jos yksikin annetuista numeroista on tuntematon tai muutos on virheellinen, mitään ei muuteta.

## Tiedostomuoto

`.todo.json` on luettavaa JSONia, joten sen muutokset näkyvät selkeästi git-diffissä:

```json
{
  "versio": 1,
  "tehtavat": [
    {
      "id": 1,
      "teksti": "Lisää asiakasnumero laskun PDF:ään",
      "prioriteetti": "korkea",
      "tagit": ["laskutus"],
      "luotu": "2026-12-03",
      "valmis": null,
      "lahde": null,
      "mennessa": "2026-12-20"
    }
  ]
}
```

Kenttä `mennessa` tuli versiossa 0.2.0. Vanhat tiedostot, joista se puuttuu, toimivat sellaisinaan, ja tiedostomuodon versio on yhä 1.

Tiedosto kirjoitetaan ensin väliaikaistiedostoon ja vaihdetaan sitten paikalleen, joten keskeytetty ajo ei riko sitä.

## Testit

```powershell
python -m pytest -q
```

Jos oletusväliaikaiskansio on estetty, lisää komentoon `--basetemp` ja kansio, johon sinulla on kirjoitusoikeus.

## Rakenne

```
src/repo_todo/
  store.py   Tehtava, Varasto ja repon juuren haku
  scan.py    TODO/FIXME/HACK/XXX-kommenttien haku
  cli.py     argparse-komennot
tests/       pytest
scripts/demo_svg.py  README:n animaatio (docs/demo.svg)
```

## Lisenssi

MIT
