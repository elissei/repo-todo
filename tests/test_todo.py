import io
import json
import shutil
import subprocess
from datetime import date

import pytest

from repo_todo.cli import main
from repo_todo.scan import etsi_rivilta, skannaa
from repo_todo.store import TIEDOSTONIMI, TodoVirhe, Varasto, etsi_juuri

# Merkit kootaan paloista, jotta `todo skannaa` ei löydä tämän tiedoston testidataa.
TODO = "TO" + "DO"
FIXME = "FIX" + "ME"


def aja(kansio, *argv):
    out = io.StringIO()
    koodi = main(["-C", str(kansio), *argv], out=out)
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
