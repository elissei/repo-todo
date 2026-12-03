# repo-todo

[![Testit](https://github.com/elissei/repo-todo/actions/workflows/testit.yml/badge.svg)](https://github.com/elissei/repo-todo/actions/workflows/testit.yml)

Projektikohtainen todo-lista komentoriville. Tehtävät tallentuvat git-repon juureen tiedostoon `.todo.json`, joten jokaisella projektilla on oma listansa, joka kulkee koodin mukana (tai jätetään `.gitignore`en, jos lista on vain omaan käyttöön).

- `todo lisaa` lisää tehtävän, jolle voi antaa prioriteetin ja tageja.
- `todo skannaa` etsii koodista `TODO`-, `FIXME`-, `HACK`- ja `XXX`-kommentit. `--tuo` lisää ne tehtäviksi, eikä sama kommentti tule toiseen kertaan, vaikka sen rivinumero muuttuisi.
- `todo vie` tulostaa listan Markdown-tarkistuslistana, jonka voi liittää esimerkiksi PR:n kuvaukseen tai issueen.
- Komennot toimivat repon missä tahansa alikansiossa, koska juuri haetaan `.git`-kansion perusteella. Repon ulkopuolella käytetään nykyistä kansiota.

Henkilökohtaiset tehtävät ja muistutukset hoitaa erillinen `telegram-avustaja`. Tämä työkalu on pelkästään koodiprojektien tehtäville.

Toteutus on Python 3.11+ ja pelkkä vakiokirjasto (argparse, json, re, subprocess). Ajonaikaisia riippuvuuksia ei ole. Skannaus käyttää komentoa `git ls-files`, joten `.gitignore`ssa olevat tiedostot ohitetaan. Jos git puuttuu, käydään läpi kaikki tiedostot paitsi esimerkiksi `.venv` ja `node_modules`.

## Asennus

Pelkkä käyttö (vaatii gitin ja Python 3.11+):

```powershell
pip install git+https://github.com/elissei/repo-todo@v0.1.0
```

Komento kannattaa asentaa venviin tai `pipx`:llä (`pipx install git+https://github.com/elissei/repo-todo@v0.1.0`), jotta `todo` ei sekoitu muihin samannimisiin komentoihin.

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

Esimerkin data on keksittyä. Kuvitellussa laskutusprojektissa on tiedosto `src/laskut.py`, jossa on yksi FIXME- ja yksi TODO-kommentti, sekä README, jossa on TODO-kommentti.

```text
> todo lisaa "Lisää asiakasnumero laskun PDF:ään" -p korkea -t laskutus
Lisätty #1: Lisää asiakasnumero laskun PDF:ään

> todo lisaa "Päivitä README:n asennusohje" -t docs
Lisätty #2: Päivitä README:n asennusohje

> todo lisaa "Kokeile tummaa teemaa" -p matala
Lisätty #3: Kokeile tummaa teemaa

> todo skannaa
README.md:1: TODO lisää kuvakaappaus
src/laskut.py:2: FIXME pyöristys sentteihin ennen summausta
src/laskut.py:5: TODO lue ALV-kanta asetuksista
Löytöjä 3.

> todo skannaa --tuo
Lisätty #4: lisää kuvakaappaus  (README.md:1)
Lisätty #5: pyöristys sentteihin ennen summausta  (src/laskut.py:2)
Lisätty #6: lue ALV-kanta asetuksista  (src/laskut.py:5)
Löytöjä 3, uusia tehtäviä 3.

> todo lista
  1 [ ] ! Lisää asiakasnumero laskun PDF:ään  #laskutus
  5 [ ] ! pyöristys sentteihin ennen summausta  #koodi  (src/laskut.py:2)
  2 [ ]   Päivitä README:n asennusohje  #docs
  4 [ ]   lisää kuvakaappaus  #koodi  (README.md:1)
  6 [ ]   lue ALV-kanta asetuksista  #koodi  (src/laskut.py:5)
  3 [ ] · Kokeile tummaa teemaa

> todo valmis 2
Valmis #2: Päivitä README:n asennusohje

> todo vie --kaikki
- [ ] Lisää asiakasnumero laskun PDF:ään **(korkea)** `#laskutus`
- [ ] pyöristys sentteihin ennen summausta **(korkea)** `#koodi` — `src/laskut.py:2`
- [ ] lisää kuvakaappaus `#koodi` — `README.md:1`
- [ ] lue ALV-kanta asetuksista `#koodi` — `src/laskut.py:5`
- [ ] Kokeile tummaa teemaa
- [x] Päivitä README:n asennusohje `#docs`
```

Lista järjestetään prioriteetin (`!` korkea, tyhjä normaali, `·` matala) ja numeron mukaan. Koodista tuodut FIXME-kommentit saavat korkean prioriteetin ja muut normaalin. Kaikki tuodut tehtävät saavat tagin `#koodi`.

## Komennot

| Komento | Kuvaus |
|---|---|
| `todo lisaa TEKSTI [-p korkea\|normaali\|matala] [-t TAGI ...]` | lisää tehtävä |
| `todo lista [-a] [-t TAGI]` | avoimet tehtävät (`-a` näyttää myös valmiit) |
| `todo valmis ID [ID ...]` | merkitse valmiiksi |
| `todo palauta ID [ID ...]` | palauta avoimeksi |
| `todo poista ID [ID ...]` | poista pysyvästi |
| `todo skannaa [--tuo]` | listaa kommentit koodista, `--tuo` lisää ne tehtäviksi |
| `todo vie [-a] [-t TAGI]` | Markdown-tarkistuslista |
| `todo -C KANSIO ...` | aja kuin annetusta kansiosta |

Jos yksikin annetuista numeroista on tuntematon, mitään ei muuteta.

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
      "lahde": null
    }
  ]
}
```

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
```

## Lisenssi

MIT
