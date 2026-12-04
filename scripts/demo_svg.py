"""Tekee READMEen animoidun terminaalidemon (docs/demo.svg).

Komennot ajetaan oikeasti väliaikaisessa git-repossa keksityllä datalla, joten
animaation tuloste on sama kuin ohjelman todellinen tuloste. Päivämäärä on
kiinnitetty, jotta tiedosto pysyy samana joka ajolla.

    python scripts/demo_svg.py
"""

from __future__ import annotations

import io
import shlex
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

JUURI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(JUURI / "src"))

from repo_todo.cli import main  # noqa: E402

TANAAN = date(2026, 12, 3)
KOMENNOT = [
    'todo lisaa "Korjaa ALV-pyöristys" -p korkea -t laskutus --mennessa huomenna',
    'todo lisaa "Päivitä README:n asennusohje" -t docs --mennessa 2026-12-01',
    'todo lisaa "Kokeile tummaa teemaa" -p matala',
    "todo lista",
    "todo muokkaa 3 -t ui --mennessa +7",
    "todo valmis 2",
    "todo lista --kaikki",
]

FONTTI = 14
RIVI = 20
MERKKI = 8.45  # arvioitu merkkileveys; kirjoitusefektin peite saa olla hieman pielessä
REUNUS = 16
YLAPALKKI = 34
TAUSTA = "#0d1117"

# Ajoitus sekunteina
KIRJOITUS = 0.035  # per merkki
TAUKO_ENNEN = 0.5
TAUKO_JALKEEN = 1.1
LOPPU = 4.0


def aja_komennot() -> list[tuple[str, list[str]]]:
    tulos = []
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["git", "init", "-q", tmp], check=True)
        for komento in KOMENNOT:
            argv = shlex.split(komento)[1:]
            out = io.StringIO()
            koodi = main(["-C", tmp, *argv], out=out, tanaan=TANAAN)
            if koodi != 0:
                raise SystemExit(f"Komento epäonnistui ({koodi}): {komento}")
            tulos.append((komento, out.getvalue().rstrip("\n").splitlines()))
    return tulos


def svg(ajot: list[tuple[str, list[str]]]) -> str:
    # Rivit ja niiden ilmestymisajat
    rivit: list[tuple[str, str, float, float]] = []  # (laji, teksti, alku, kirjoitusaika)
    t = 0.6
    for komento, tuloste in ajot:
        kesto = len(komento) * KIRJOITUS
        rivit.append(("komento", komento, t, kesto))
        t += kesto + TAUKO_ENNEN
        for r in tuloste:
            rivit.append(("tuloste", r, t, 0.0))
        t += TAUKO_JALKEEN
        rivit.append(("tyhja", "", t, 0.0))
    rivit.pop()  # viimeinen tyhjä rivi pois
    kokonais = t + LOPPU

    leveimmat = max(len(r[1]) + (2 if r[0] == "komento" else 0) for r in rivit)
    leveys = int(REUNUS * 2 + leveimmat * MERKKI + 20)
    korkeus = int(YLAPALKKI + REUNUS + len(rivit) * RIVI + REUNUS)

    def pros(sek: float) -> str:
        return f"{sek / kokonais * 100:.3f}%"

    css = [
        f"text{{font-family:ui-monospace,SFMono-Regular,Consolas,'DejaVu Sans Mono',monospace;"
        f"font-size:{FONTTI}px;white-space:pre}}",
        ".k{fill:#e6edf3}.p{fill:#3fb950}.o{fill:#9da7b3}",
        f".r{{opacity:0;animation-duration:{kokonais:.2f}s;animation-iteration-count:infinite;"
        "animation-timing-function:step-end}",
        f".c{{animation-duration:{kokonais:.2f}s;animation-iteration-count:infinite}}",
        "@media (prefers-reduced-motion:reduce){.r{animation:none;opacity:1}.c{animation:none;display:none}}",
    ]
    osat = []
    for i, (laji, teksti, alku, kesto) in enumerate(rivit):
        if laji == "tyhja":
            continue
        y = YLAPALKKI + REUNUS + i * RIVI + FONTTI
        css.append(f"@keyframes a{i}{{0%{{opacity:0}}{pros(alku)}{{opacity:1}}97%{{opacity:1}}"
                   f"100%{{opacity:0}}}}")
        css.append(f".r{i}{{animation-name:a{i}}}")
        if laji == "komento":
            x = REUNUS + 2 * MERKKI
            matka = len(teksti) * MERKKI + 10
            askeleet = len(teksti)
            css.append(f"@keyframes c{i}{{0%,{pros(alku)}{{transform:translateX(0)}}"
                       f"{pros(alku + kesto)},100%{{transform:translateX({matka:.1f}px)}}}}")
            css.append(f".c{i}{{animation-name:c{i};animation-timing-function:steps({askeleet},end)}}")
            osat.append(
                f'<g class="r r{i}">'
                f'<text x="{REUNUS}" y="{y}" class="p">&gt;</text>'
                f'<text x="{x:.1f}" y="{y}" class="k">{escape(teksti)}</text>'
                f'<rect class="c c{i}" x="{x - 1:.1f}" y="{y - FONTTI}" width="{matka + 4:.1f}" '
                f'height="{RIVI}" fill="{TAUSTA}"/></g>'
            )
        else:
            sisalto = escape(teksti).replace("MYÖHÄSSÄ", '<tspan fill="#f85149">MYÖHÄSSÄ</tspan>')
            osat.append(f'<text x="{REUNUS}" y="{y}" class="r r{i} o">{sisalto}</text>')

    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{leveys}" height="{korkeus}" '
        f'viewBox="0 0 {leveys} {korkeus}" role="img" '
        'aria-label="repo-todo: tehtävien lisäys, listaus, muokkaus ja valmiiksi merkintä">',
        f"<style>{''.join(css)}</style>",
        f'<rect width="{leveys}" height="{korkeus}" rx="8" fill="{TAUSTA}"/>',
        f'<rect width="{leveys}" height="{YLAPALKKI - 6}" rx="8" fill="#161b22"/>',
        f'<rect y="{YLAPALKKI - 14}" width="{leveys}" height="8" fill="#161b22"/>',
        '<circle cx="18" cy="14" r="5" fill="#ff5f57"/>'
        '<circle cx="36" cy="14" r="5" fill="#febc2e"/>'
        '<circle cx="54" cy="14" r="5" fill="#28c840"/>',
        *osat,
        "</svg>",
        "",
    ])


def kirjoita() -> Path:
    polku = JUURI / "docs" / "demo.svg"
    polku.parent.mkdir(exist_ok=True)
    polku.write_text(svg(aja_komennot()), encoding="utf-8", newline="\n")
    return polku


if __name__ == "__main__":
    print(f"Kirjoitettu: {kirjoita().relative_to(JUURI)}")
