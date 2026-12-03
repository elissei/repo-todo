import io
import json
import shutil
import subprocess
from datetime import date

import pytest

from repo_todo.cli import main
from repo_todo.scan import etsi_rivilta, skannaa
from repo_todo.store import TIEDOSTONIMI, TodoVirhe, Varasto, etsi_juuri, jasenna_paiva

# Merkit kootaan paloista, jotta `todo skannaa` ei löydä tämän tiedoston testidataa.
TODO = "TO" + "DO"
FIXME = "FIX" + "ME"


# Kiinteä "tämä päivä", jotta päivämäärätestit eivät riipu oikeasta kellosta.
TANAAN = date(2026, 12, 10)


def aja(kansio, *argv, tanaan=TANAAN):
    out = io.StringIO()
    koodi = main(["-C", str(kansio), *argv], out=out, tanaan=tanaan)
    return koodi, out.getvalue()


# --- varasto ---------------------------------------------------------------


def test_lisaa_tallenna_ja_lue(tmp_path):
    v = Varasto(tmp_path / TIEDOSTONIMI)
    t = v.lisaa("Korjaa laskun PDF", "korkea", ["laskutus"], paiva=date(2026, 12, 1))
    v.tallenna()

    data = json.loads((tmp_path / TIEDOSTONIMI).read_text(encoding="utf-8"))
    assert data["versio"] == 1
    assert data["tehtavat"][0]["teksti"] == "Korjaa laskun PDF"

    uusi = Varasto(tmp_path / TIEDOSTONIMI)
    assert uusi.hae(t.id).tagit == ["laskutus"]
    assert uusi.hae(t.id).luotu == "2026-12-01"


def test_idt_kasvavat_poiston_jalkeenkin(tmp_path):
    v = Varasto(tmp_path / TIEDOSTONIMI)
    v.lisaa("a")
    v.lisaa("b")
    v.poista(2)
    v.lisaa("c")
    assert [t.id for t in v.tehtavat] == [1, 2]
    v.poista(1)
    assert v.lisaa("d").id == 3


def test_lista_jarjestys_ja_suodatus(tmp_path):
    v = Varasto(tmp_path / TIEDOSTONIMI)
    v.lisaa("matala", "matala")
    v.lisaa("normaali", tagit=["ui"])
    v.lisaa("korkea", "korkea")
    v.merkitse_valmiiksi(2)
    assert [t.teksti for t in v.listaa()] == ["korkea", "matala"]
    assert [t.teksti for t in v.listaa(kaikki=True)] == ["korkea", "matala", "normaali"]
    assert [t.teksti for t in v.listaa(kaikki=True, tagi="ui")] == ["normaali"]


def test_virheet(tmp_path):
    v = Varasto(tmp_path / TIEDOSTONIMI)
    with pytest.raises(TodoVirhe):
        v.lisaa("   ")
    with pytest.raises(TodoVirhe):
        v.lisaa("x", "kiireellinen")
    with pytest.raises(TodoVirhe):
        v.hae(99)
    (tmp_path / TIEDOSTONIMI).write_text("{rikki", encoding="utf-8")
    with pytest.raises(TodoVirhe):
        Varasto(tmp_path / TIEDOSTONIMI)


def test_etsi_juuri_loytaa_git_kansion(tmp_path):
    (tmp_path / ".git").mkdir()
    syva = tmp_path / "src" / "paketti"
    syva.mkdir(parents=True)
    assert etsi_juuri(syva) == tmp_path.resolve()


def test_etsi_juuri_ilman_repoa_on_alkukansio(tmp_path):
    # tmp_path ei ole git-repon sisällä tavallisissa ympäristöissä
    if any((p / ".git").exists() for p in (tmp_path, *tmp_path.parents)):
        pytest.skip("väliaikaiskansio on git-repon sisällä")
    assert etsi_juuri(tmp_path) == tmp_path.resolve()


# --- skannaus --------------------------------------------------------------


@pytest.mark.parametrize(
    "rivi, odotettu",
    [
        (f"x = 1  # {TODO}: lisää validointi", (TODO, "lisää validointi")),
        (f"// {FIXME} pyöristys väärin", (FIXME, "pyöristys väärin")),
        (f"/* {TODO}: siivoa */", (TODO, "siivoa")),
        (f"<!-- {TODO} lisää kuva -->", (TODO, "lisää kuva")),
        (f"-- {TODO} indeksi", (TODO, "indeksi")),
        ("todo_lista = []", None),
        (f'print("{TODO}")', None),
    ],
)
def test_etsi_rivilta(rivi, odotettu):
    assert etsi_rivilta(rivi) == odotettu


def test_skannaa_ilman_gitia(tmp_path, monkeypatch):
    monkeypatch.setattr("repo_todo.scan._git_tiedostot", lambda juuri: None)
    (tmp_path / "app.py").write_text(f"def f():\n    pass  # {TODO}: kirjoita\n", encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "x.js").write_text(f"// {TODO} ei näy\n", encoding="utf-8")
    (tmp_path / "kuva.bin").write_bytes(b"\0\0# " + TODO.encode())
    loydot = skannaa(tmp_path)
    assert [(l.sijainti, l.teksti) for l in loydot] == [("app.py:2", "kirjoita")]


@pytest.mark.skipif(shutil.which("git") is None, reason="git puuttuu")
def test_skannaa_noudattaa_gitignorea(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text("vanha/\n", encoding="utf-8")
    (tmp_path / "vanha").mkdir()
    (tmp_path / "vanha" / "a.py").write_text(f"# {TODO} piilossa\n", encoding="utf-8")
    (tmp_path / "b.py").write_text(f"# {FIXME} näkyy\n", encoding="utf-8")
    assert [l.sijainti for l in skannaa(tmp_path)] == ["b.py:1"]


# --- komentorivi -----------------------------------------------------------


def test_cli_perusvirta(tmp_path):
    (tmp_path / ".git").mkdir()
    assert aja(tmp_path, "lisaa", "Lisää", "ALV-erittely", "-p", "korkea", "-t", "laskutus")[0] == 0
    aja(tmp_path, "lisaa", "Päivitä README")
    _, out = aja(tmp_path, "lista")
    assert out.splitlines()[0].startswith("  1 [ ] ! Lisää ALV-erittely")
    assert "#laskutus" in out

    _, out = aja(tmp_path, "valmis", "1")
    assert "Valmis #1" in out
    _, out = aja(tmp_path, "lista")
    assert "ALV" not in out

    _, out = aja(tmp_path, "vie", "--kaikki")
    assert "- [x] Lisää ALV-erittely **(korkea)** `#laskutus`" in out
    assert "- [ ] Päivitä README" in out


def test_cli_alikansiosta_kayttaa_repon_juurta(tmp_path):
    (tmp_path / ".git").mkdir()
    ali = tmp_path / "src"
    ali.mkdir()
    aja(ali, "lisaa", "testi")
    assert (tmp_path / TIEDOSTONIMI).exists()
    assert not (ali / TIEDOSTONIMI).exists()


def test_cli_tuntematon_id_ei_muuta_mitaan(tmp_path, capsys):
    (tmp_path / ".git").mkdir()
    aja(tmp_path, "lisaa", "a")
    koodi, _ = aja(tmp_path, "poista", "1", "7")
    assert koodi == 1
    assert "#7" in capsys.readouterr().err
    assert len(Varasto(tmp_path / TIEDOSTONIMI).tehtavat) == 1


def test_cli_skannaa_tuo_ei_tee_duplikaatteja(tmp_path, monkeypatch):
    monkeypatch.setattr("repo_todo.scan._git_tiedostot", lambda juuri: None)
    (tmp_path / ".git").mkdir()
    koodi = tmp_path / "laskut.py"
    koodi.write_text(f"# {FIXME}: pyöristys sentteihin\n", encoding="utf-8")

    _, out = aja(tmp_path, "skannaa", "--tuo")
    assert "uusia tehtäviä 1" in out

    # rivinumero muuttuu, mutta sama kommentti ei tule uudestaan
    koodi.write_text(f"import math\n\n# {FIXME}: pyöristys sentteihin\n", encoding="utf-8")
    _, out = aja(tmp_path, "skannaa", "--tuo")
    assert "uusia tehtäviä 0" in out

    (t,) = Varasto(tmp_path / TIEDOSTONIMI).tehtavat
    assert t.prioriteetti == "korkea"
    assert t.tagit == ["koodi"]
    assert t.lahde == "laskut.py:1"


def test_cli_tyhja_lista(tmp_path):
    (tmp_path / ".git").mkdir()
    assert aja(tmp_path, "lista") == (0, "Ei tehtäviä.\n")


# --- määräpäivät -----------------------------------------------------------


@pytest.mark.parametrize(
    "teksti, odotettu",
    [
        ("2026-12-20", date(2026, 12, 20)),
        ("tanaan", TANAAN),
        ("Tänään", TANAAN),
        ("huomenna", date(2026, 12, 11)),
        ("+0", TANAAN),
        ("+30", date(2027, 1, 9)),
        ("2028-02-29", date(2028, 2, 29)),
    ],
)
def test_jasenna_paiva(teksti, odotettu):
    assert jasenna_paiva(teksti, TANAAN) == odotettu


@pytest.mark.parametrize(
    "teksti", ["", "eilen", "-1", "+", "+x", "20261220", "2026-W51-1", "2026-02-30", "2026-13-01", "20.12.2026"]
)
def test_jasenna_paiva_virheet(teksti):
    with pytest.raises(TodoVirhe):
        jasenna_paiva(teksti, TANAAN)


def test_myohassa_raja(tmp_path):
    v = Varasto(tmp_path / TIEDOSTONIMI)
    eilen = v.lisaa("eilen", mennessa=date(2026, 12, 9))
    tanaan = v.lisaa("tänään", mennessa=TANAAN)
    ilman = v.lisaa("ilman")
    assert eilen.on_myohassa(TANAAN)
    assert not tanaan.on_myohassa(TANAAN)
    assert not ilman.on_myohassa(TANAAN)
    v.merkitse_valmiiksi(eilen.id)
    assert not eilen.on_myohassa(TANAAN)


def test_vanha_tiedosto_ilman_maarapaivaa(tmp_path):
    vanha = {
        "versio": 1,
        "tehtavat": [
            {
                "id": 1,
                "teksti": "vanha tehtävä",
                "prioriteetti": "normaali",
                "tagit": [],
                "luotu": "2026-12-01",
                "valmis": None,
                "lahde": None,
            }
        ],
    }
    polku = tmp_path / TIEDOSTONIMI
    polku.write_text(json.dumps(vanha), encoding="utf-8")
    v = Varasto(polku)
    assert v.hae(1).mennessa is None
    assert [t.teksti for t in v.listaa(paiva=TANAAN)] == ["vanha tehtävä"]
    v.tallenna()
    data = json.loads(polku.read_text(encoding="utf-8"))
    assert data["versio"] == 1
    assert data["tehtavat"][0]["mennessa"] is None


def test_jarjestys_maarapaivan_mukaan(tmp_path):
    v = Varasto(tmp_path / TIEDOSTONIMI)
    v.lisaa("ilman")  # 1
    v.lisaa("myöhemmin", mennessa=date(2026, 12, 30))  # 2
    v.lisaa("pian", mennessa=date(2026, 12, 12))  # 3
    v.lisaa("korkea ilman", "korkea")  # 4
    v.lisaa("matala pian", "matala", mennessa=date(2026, 12, 11))  # 5
    v.lisaa("valmis pian", mennessa=date(2026, 12, 1))  # 6
    v.lisaa("ilman 2")  # 7
    v.merkitse_valmiiksi(6)
    assert [t.id for t in v.listaa(kaikki=True, paiva=TANAAN)] == [4, 3, 2, 1, 7, 5, 6]


def test_listaa_myohassa(tmp_path):
    v = Varasto(tmp_path / TIEDOSTONIMI)
    v.lisaa("myöhässä", tagit=["ui"], mennessa=date(2026, 12, 1))
    v.lisaa("tänään", mennessa=TANAAN)
    v.lisaa("valmis ja myöhässä", mennessa=date(2026, 12, 2))
    v.lisaa("myöhässä 2", mennessa=date(2026, 12, 5))
    v.merkitse_valmiiksi(3)
    assert [t.id for t in v.listaa(myohassa=True, paiva=TANAAN)] == [1, 4]
    assert [t.id for t in v.listaa(kaikki=True, myohassa=True, paiva=TANAAN)] == [1, 4]
    assert [t.id for t in v.listaa(myohassa=True, tagi="ui", paiva=TANAAN)] == [1]


# --- muokkaus --------------------------------------------------------------


def test_muokkaa_kentat(tmp_path):
    v = Varasto(tmp_path / TIEDOSTONIMI)
    v.lisaa("vanha", tagit=["a", "b"])
    t = v.muokkaa(1, teksti="  uusi  ", prioriteetti="korkea", lisaa_tagit=["c"], poista_tagit=["a"],
                  mennessa=date(2026, 12, 24))
    assert (t.teksti, t.prioriteetti, t.tagit, t.mennessa) == ("uusi", "korkea", ["b", "c"], "2026-12-24")
    v.muokkaa(1, poista_mennessa=True)
    assert t.mennessa is None
    assert t.teksti == "uusi"


@pytest.mark.parametrize(
    "muutos",
    [
        {},
        {"teksti": "  "},
        {"prioriteetti": "kiireellinen"},
        {"poista_tagit": ["ei-ole"]},
        {"lisaa_tagit": ["a"], "poista_tagit": ["a"]},
        {"mennessa": date(2026, 12, 24), "poista_mennessa": True},
    ],
)
def test_muokkaa_virhe_ei_muuta_mitaan(tmp_path, muutos):
    v = Varasto(tmp_path / TIEDOSTONIMI)
    v.lisaa("teksti", tagit=["a"], mennessa=date(2026, 12, 20))
    ennen = json.dumps([vars(t) for t in v.tehtavat])
    # Virheellisen muutoksen rinnalla on kelvollinen, joka ei saa jäädä voimaan.
    kutsu = {"lisaa_tagit": ["uusi"], **muutos} if muutos else {}
    with pytest.raises(TodoVirhe):
        v.muokkaa(1, **kutsu)
    assert json.dumps([vars(t) for t in v.tehtavat]) == ennen


def test_cli_lisaa_mennessa_ja_lista(tmp_path):
    (tmp_path / ".git").mkdir()
    aja(tmp_path, "lisaa", "Myöhässä", "--mennessa", "2026-12-01")
    aja(tmp_path, "lisaa", "Huomenna", "--mennessa", "huomenna", "-p", "matala")
    aja(tmp_path, "lisaa", "Ilman päivää")
    aja(tmp_path, "lisaa", "Viikon päästä", "--mennessa", "+7")

    v = Varasto(tmp_path / TIEDOSTONIMI)
    assert [t.mennessa for t in v.tehtavat] == ["2026-12-01", "2026-12-11", None, "2026-12-17"]
    assert all(t.luotu == "2026-12-10" for t in v.tehtavat)

    _, out = aja(tmp_path, "lista")
    rivit = out.splitlines()
    assert rivit == [
        "  1 [ ]   Myöhässä  MYÖHÄSSÄ (mennessä 2026-12-01)",
        "  4 [ ]   Viikon päästä  (mennessä 2026-12-17)",
        "  3 [ ]   Ilman päivää",
        "  2 [ ] · Huomenna  (mennessä 2026-12-11)",
    ]

    # Kun sama lista katsotaan aiemmin, mikään ei ole myöhässä.
    _, out = aja(tmp_path, "lista", tanaan=date(2026, 11, 30))
    assert "MYÖHÄSSÄ" not in out

    _, out = aja(tmp_path, "lista", "--myohassa")
    assert out == "  1 [ ]   Myöhässä  MYÖHÄSSÄ (mennessä 2026-12-01)\n"

    aja(tmp_path, "valmis", "1")
    _, out = aja(tmp_path, "lista", "--myohassa")
    assert out == "Ei myöhässä olevia tehtäviä.\n"
    _, out = aja(tmp_path, "lista", "-a")
    assert "  1 [x]   Myöhässä  (mennessä 2026-12-01)" in out
    assert "MYÖHÄSSÄ" not in out
    assert Varasto(tmp_path / TIEDOSTONIMI).hae(1).valmis == "2026-12-10"


def test_cli_lisaa_virheellinen_paiva(tmp_path, capsys):
    (tmp_path / ".git").mkdir()
    koodi, _ = aja(tmp_path, "lisaa", "x", "--mennessa", "ensi viikolla")
    assert koodi == 1
    assert "Tuntematon päivä" in capsys.readouterr().err
    assert not (tmp_path / TIEDOSTONIMI).exists()


def test_cli_vie_nayttaa_maarapaivan(tmp_path):
    (tmp_path / ".git").mkdir()
    aja(tmp_path, "lisaa", "Julkaise", "-p", "korkea", "--mennessa", "2026-12-20")
    aja(tmp_path, "lisaa", "Myöhässä", "--mennessa", "2026-12-01")
    _, out = aja(tmp_path, "vie")
    assert out.splitlines() == [
        "- [ ] Julkaise **(korkea)** (mennessä 2026-12-20)",
        "- [ ] Myöhässä **myöhässä, mennessä 2026-12-01**",
    ]


def test_cli_muokkaa(tmp_path):
    (tmp_path / ".git").mkdir()
    aja(tmp_path, "lisaa", "Vanha", "teksti", "-t", "docs", "-t", "ui", "--mennessa", "2026-12-20")
    koodi, out = aja(
        tmp_path, "muokkaa", "1", "--teksti", "Uusi", "teksti", "-p", "korkea",
        "-t", "julkaisu", "--poista-tagi", "ui", "--mennessa", "+2",
    )
    assert koodi == 0
    assert out == "Muokattu: 1 [ ] ! Uusi teksti  (mennessä 2026-12-12)  #docs #julkaisu\n"

    _, out = aja(tmp_path, "muokkaa", "1", "--ei-maarapaivaa")
    t = Varasto(tmp_path / TIEDOSTONIMI).hae(1)
    assert (t.teksti, t.prioriteetti, t.tagit, t.mennessa) == ("Uusi teksti", "korkea", ["docs", "julkaisu"], None)

    # Pelkkä prioriteetin muutos ei koske muihin kenttiin.
    aja(tmp_path, "muokkaa", "1", "-p", "matala")
    t2 = Varasto(tmp_path / TIEDOSTONIMI).hae(1)
    assert (t2.teksti, t2.prioriteetti, t2.tagit) == ("Uusi teksti", "matala", ["docs", "julkaisu"])


@pytest.mark.parametrize(
    "argv, virhe",
    [
        (["muokkaa", "7", "-p", "korkea"], "#7"),
        (["muokkaa", "1"], "vähintään yksi muutos"),
        (["muokkaa", "1", "--mennessa", "huomen"], "Tuntematon päivä"),
        (["muokkaa", "1", "--poista-tagi", "ei-ole"], "ei-ole"),
    ],
)
def test_cli_muokkaa_virheet_eivat_muuta_tiedostoa(tmp_path, capsys, argv, virhe):
    (tmp_path / ".git").mkdir()
    aja(tmp_path, "lisaa", "a", "-t", "docs")
    ennen = (tmp_path / TIEDOSTONIMI).read_bytes()
    capsys.readouterr()
    koodi, _ = aja(tmp_path, *argv)
    assert koodi == 1
    assert virhe in capsys.readouterr().err
    assert (tmp_path / TIEDOSTONIMI).read_bytes() == ennen


def test_cli_muokkaa_ei_salli_molempia_paivavalintoja(tmp_path):
    (tmp_path / ".git").mkdir()
    aja(tmp_path, "lisaa", "a")
    with pytest.raises(SystemExit):
        aja(tmp_path, "muokkaa", "1", "--mennessa", "huomenna", "--ei-maarapaivaa")
