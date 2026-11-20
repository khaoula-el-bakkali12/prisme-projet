# -*- coding: utf-8 -*-
"""Génère ``Rapport-Prisme.pdf`` à partir des chapitres de ``contenu.py``.

    python rapport/generer.py
"""

import os
import sys

from reportlab.platypus import NextPageTemplate, PageBreak, Paragraph
from reportlab.platypus.tableofcontents import TableOfContents

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from outils import STYLES, Rapport  # noqa: E402
import contenu  # noqa: E402


def construire():
    """Assemble la page de garde, le sommaire puis les chapitres."""
    story = [NextPageTemplate("corps"), PageBreak()]

    story.append(Paragraph("Sommaire", STYLES["sommaire_titre"]))
    sommaire = TableOfContents()
    sommaire.levelStyles = [STYLES["toc1"], STYLES["toc2"]]
    sommaire.dotsMinLevel = 0
    story += [sommaire, PageBreak()]

    for section in contenu.SECTIONS:
        section(story)
    return story


def main():
    dossier = os.path.dirname(os.path.abspath(__file__))
    chemin = os.path.join(dossier, "Rapport-Prisme.pdf")

    document = Rapport(chemin)
    document.multiBuild(construire())

    taille = os.path.getsize(chemin) / 1024.0
    print("Rapport écrit : %s" % chemin)
    print("Pages : %d — %d Ko" % (document.page, int(taille)))


if __name__ == "__main__":
    main()
