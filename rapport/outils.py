# -*- coding: utf-8 -*-
"""Mise en page du rapport : polices, styles, page de garde, sommaire.

Tout le contenu rédactionnel est dans ``contenu.py`` ; ce module ne s'occupe
que de l'apparence (marges, filets, numérotation, table des matières).
"""

import os

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Flowable, Frame, PageTemplate,
                                PageBreak, Paragraph, Preformatted, Spacer,
                                Table, TableStyle)

# --------------------------------------------------------------------------
# Métadonnées de la page de garde : seules ces lignes sont à personnaliser.
# --------------------------------------------------------------------------
CONFIG = {
    "etablissement": "Université — Faculté des Sciences et Techniques",
    "departement": "Département Informatique",
    "mention": "Filière Informatique — Module Traitement et Analyse d'Images",
    "titre": "Prisme",
    "sous_titre": "Galerie photographique et recherche d'images par le contenu",
    "sujet": ("Conception et réalisation d'une application web Flask "
              "avec descripteurs de couleur et de texture, et retour de "
              "pertinence par modification du vecteur de requête"),
    "auteur": "………………………………………",
    "encadrant": "………………………………………",
    "filiere": "Informatique",
    "annee": "2025 – 2026",
    "date": "Novembre 2026",
}

ENCRE = colors.HexColor("#23211d")
GRIS = colors.HexColor("#6d6a63")
GRIS_CLAIR = colors.HexColor("#9a958a")
FILET = colors.HexColor("#cfc9bd")
PAPIER = colors.HexColor("#faf8f3")
FOND = colors.HexColor("#f2efe7")
SPECTRE = ["#b1543a", "#c0923c", "#7b8f57", "#47798a", "#6a5487"]

LARGEUR_UTILE = A4[0] - 48 * mm
HAUTEUR_UTILE = A4[1] - 48 * mm


# --------------------------------------------------------------------------
# Polices : Times New Roman et Arial quand elles existent, DejaVu sinon.
# --------------------------------------------------------------------------
def _enregistrer(nom, candidats, secours):
    for chemin in candidats:
        if os.path.isfile(chemin):
            pdfmetrics.registerFont(TTFont(nom, chemin))
            return nom
    return secours


SERIF = _enregistrer("Rapport-Serif", [
    "C:/Windows/Fonts/times.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
], "Times-Roman")
SERIF_B = _enregistrer("Rapport-Serif-Bold", [
    "C:/Windows/Fonts/timesbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
], "Times-Bold")
SERIF_I = _enregistrer("Rapport-Serif-Italic", [
    "C:/Windows/Fonts/timesi.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
], "Times-Italic")
SANS = _enregistrer("Rapport-Sans", [
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
], "Helvetica")
SANS_B = _enregistrer("Rapport-Sans-Bold", [
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
], "Helvetica-Bold")
MONO = _enregistrer("Rapport-Mono", [
    "C:/Windows/Fonts/consola.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
], "Courier")


# --------------------------------------------------------------------------
# Styles de paragraphe
# --------------------------------------------------------------------------
STYLES = {
    "corps": ParagraphStyle(
        "corps", fontName=SERIF, fontSize=10.4, leading=15.4,
        alignment=TA_JUSTIFY, textColor=ENCRE, spaceAfter=5,
    ),
    "chapeau": ParagraphStyle(
        "chapeau", fontName=SERIF_I, fontSize=10.8, leading=16,
        textColor=GRIS, alignment=TA_JUSTIFY, spaceAfter=10,
    ),
    "h1": ParagraphStyle(
        "H1", fontName=SERIF_B, fontSize=19, leading=23, textColor=ENCRE,
        spaceBefore=4, spaceAfter=3, keepWithNext=1,
    ),
    "h1_suite": ParagraphStyle(
        "H1", fontName=SERIF_B, fontSize=19, leading=23, textColor=ENCRE,
        spaceBefore=16, spaceAfter=3, keepWithNext=1,
    ),
    "h2": ParagraphStyle(
        "H2", fontName=SERIF_B, fontSize=12.6, leading=16, textColor=ENCRE,
        spaceBefore=12, spaceAfter=3, keepWithNext=1,
    ),
    "puce": ParagraphStyle(
        "puce", fontName=SERIF, fontSize=10.2, leading=14.6,
        alignment=TA_JUSTIFY, textColor=ENCRE, spaceAfter=3,
        leftIndent=14, bulletIndent=3,
    ),
    "legende": ParagraphStyle(
        "legende", fontName=SANS, fontSize=8.2, leading=11,
        textColor=GRIS_CLAIR, alignment=TA_CENTER, spaceBefore=3, spaceAfter=8,
    ),
    "code": ParagraphStyle(
        "code", fontName=MONO, fontSize=8.1, leading=11.4, textColor=ENCRE,
    ),
    "citation": ParagraphStyle(
        "citation", fontName=SERIF_I, fontSize=10.6, leading=15.4,
        textColor=ENCRE, alignment=TA_CENTER, spaceBefore=3, spaceAfter=3,
    ),
    "tableau": ParagraphStyle(
        "tableau", fontName=SANS, fontSize=8.4, leading=11, textColor=ENCRE,
    ),
    "tableau_entete": ParagraphStyle(
        "tableau_entete", fontName=SANS_B, fontSize=7.8, leading=10,
        textColor=colors.white,
    ),
    "toc1": ParagraphStyle(
        "toc1", fontName=SERIF, fontSize=10.6, leading=18, textColor=ENCRE,
        leftIndent=0, firstLineIndent=0,
    ),
    "toc2": ParagraphStyle(
        "toc2", fontName=SERIF, fontSize=9.6, leading=15, textColor=GRIS,
        leftIndent=16,
    ),
    "sommaire_titre": ParagraphStyle(
        "sommaire_titre", fontName=SERIF_B, fontSize=22, leading=26,
        textColor=ENCRE, spaceAfter=16,
    ),
}

POLICES = {"SERIF": SERIF, "SERIF_B": SERIF_B, "SERIF_I": SERIF_I,
           "SANS": SANS, "SANS_B": SANS_B, "MONO": MONO}


def texte_espace(canv, x, y, texte, police, taille, espace=0.0,
                 centre=False, droite=False):
    """Écrit un texte avec un espacement interlettres manuel.

    Les versions récentes de ReportLab n'exposent plus de réglage global
    d'espacement ; on dessine donc les caractères un à un.
    """
    if not espace:
        if centre:
            canv.drawCentredString(x, y, texte)
        elif droite:
            canv.drawRightString(x, y, texte)
        else:
            canv.drawString(x, y, texte)
        return

    largeur = pdfmetrics.stringWidth(texte, police, taille)
    total = largeur + espace * max(len(texte) - 1, 0)
    if centre:
        x -= total / 2.0
    elif droite:
        x -= total

    canv.setFont(police, taille)
    for caractere in texte:
        canv.drawString(x, y, caractere)
        x += pdfmetrics.stringWidth(caractere, police, taille) + espace


# --------------------------------------------------------------------------
# Blocs de contenu
# --------------------------------------------------------------------------
def h1(numero, titre, nouvelle_page=True):
    """Titre de chapitre : « 1. Introduction », précédé d'un filet."""
    texte = ("%s. %s" % (numero, titre)) if numero else titre
    story = []
    if nouvelle_page:
        story.append(PageBreak())
    story.append(Paragraph(texte, STYLES["h1"]))
    story.append(Filet())
    story.append(Spacer(1, 8))
    return story


def h2(numero, titre):
    return [Paragraph("%s &nbsp;%s" % (numero, titre), STYLES["h2"])]


def para(texte):
    return [Paragraph(texte, STYLES["corps"])]


def chapeau(texte):
    return [Paragraph(texte, STYLES["chapeau"])]


def puces(elements):
    return [Paragraph(e, STYLES["puce"], bulletText="•") for e in elements]


def numeros(elements, depart=1):
    return [Paragraph(e, STYLES["puce"], bulletText="%d." % (i + depart))
            for i, e in enumerate(elements)]


def code(texte):
    """Extrait de code sur fond clair, encadré."""
    bloc = Table([[Preformatted(texte.strip("\n"), STYLES["code"])]],
                 colWidths=[LARGEUR_UTILE])
    bloc.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), FOND),
        ("BOX", (0, 0), (-1, -1), 0.5, FILET),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return [Spacer(1, 4), bloc, Spacer(1, 8)]


def formule(texte, legende=None):
    """Formule mise en avant, centrée, dans un cadre discret."""
    contenu = [[Paragraph(texte, STYLES["citation"])]]
    if legende:
        contenu.append([Paragraph(legende, STYLES["legende"])])
    tableau = Table(contenu, colWidths=[LARGEUR_UTILE - 30 * mm])
    tableau.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PAPIER),
        ("BOX", (0, 0), (-1, -1), 0.5, FILET),
        ("LINEBEFORE", (0, 0), (0, -1), 2, colors.HexColor("#b1543a")),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))
    return [Spacer(1, 5), tableau, Spacer(1, 9)]


def tableau(entetes, lignes, largeurs=None, legende=None):
    """Tableau sobre : entête sombre, filets fins, texte SANS 8,4 pt."""
    donnees = [[Paragraph(e, STYLES["tableau_entete"]) for e in entetes]]
    for ligne in lignes:
        donnees.append([Paragraph(str(c), STYLES["tableau"]) for c in ligne])
    if largeurs is None:
        largeurs = [LARGEUR_UTILE / len(entetes)] * len(entetes)
    grille = Table(donnees, colWidths=largeurs, repeatRows=1)
    grille.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), ENCRE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, FILET),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    sortie = [Spacer(1, 5), grille]
    if legende:
        sortie.append(Paragraph(legende, STYLES["legende"]))
    else:
        sortie.append(Spacer(1, 8))
    return sortie


class Filet(Flowable):
    """Filet horizontal pleine largeur, sous un titre de chapitre."""

    def wrap(self, largeur, hauteur):
        self.largeur = largeur
        return largeur, 3

    def draw(self):
        self.canv.setStrokeColor(ENCRE)
        self.canv.setLineWidth(1.1)
        self.canv.line(0, 2, self.largeur, 2)


# --------------------------------------------------------------------------
# Pages : couverture dessinée au canevas, pages intérieures numérotées
# --------------------------------------------------------------------------
def _prisme(canv, centre_x, centre_y, taille):
    """Petit prisme triangulaire dont la base se décompose en spectre."""
    largeur = taille
    hauteur = taille * 0.88
    x0, y0 = centre_x - largeur / 2, centre_y - hauteur / 2
    sommet = (centre_x, y0 + hauteur)
    gauche = (x0, y0)
    droite = (x0 + largeur, y0)

    chemin = canv.beginPath()
    chemin.moveTo(*sommet)
    chemin.lineTo(*droite)
    chemin.lineTo(*gauche)
    chemin.close()

    canv.saveState()
    canv.clipPath(chemin, stroke=0, fill=0)
    hauteur_bande = hauteur * 0.24
    largeur_bande = (largeur * 0.76) / len(SPECTRE)
    depart = x0 + (largeur - largeur_bande * len(SPECTRE)) / 2.0
    for i, couleur in enumerate(SPECTRE):
        canv.setFillColor(colors.HexColor(couleur))
        canv.rect(depart + i * largeur_bande, y0, largeur_bande + 0.3,
                  hauteur_bande, stroke=0, fill=1)
    canv.restoreState()

    canv.setStrokeColor(ENCRE)
    canv.setLineWidth(1.6)
    canv.setLineJoin(1)
    trace = canv.beginPath()
    trace.moveTo(*sommet)
    trace.lineTo(*droite)
    trace.lineTo(*gauche)
    trace.close()
    canv.drawPath(trace, stroke=1, fill=0)


def dessiner_couverture(canv, doc):
    """Page de garde : bandeau, titre, prisme, bloc d'identification."""
    largeur, hauteur = A4
    marge = 26 * mm

    canv.saveState()

    # bandeau supérieur
    canv.setFillColor(ENCRE)
    canv.rect(0, hauteur - 12 * mm, largeur, 12 * mm, stroke=0, fill=1)
    canv.setFillColor(colors.white)
    canv.setFont(SANS, 9.5)
    texte_espace(canv, marge, hauteur - 8 * mm, "RAPPORT DE MINI-PROJET",
                 SANS, 9.5, 2.4)
    texte_espace(canv, largeur - marge, hauteur - 8 * mm, CONFIG["annee"],
                 SANS, 9.5, 1.2, droite=True)

    # établissement
    canv.setFillColor(GRIS)
    canv.setFont(SERIF, 11)
    canv.drawCentredString(largeur / 2, hauteur - 30 * mm, CONFIG["etablissement"])
    canv.setFont(SANS, 8.6)
    canv.setFillColor(GRIS_CLAIR)
    texte_espace(canv, largeur / 2, hauteur - 37 * mm,
                 CONFIG["departement"].upper(), SANS, 8.6, 1.4, centre=True)

    canv.setStrokeColor(FILET)
    canv.setLineWidth(0.6)
    canv.line(marge, hauteur - 45 * mm, largeur - marge, hauteur - 45 * mm)

    # titre
    canv.setFillColor(ENCRE)
    canv.setFont(SERIF_B, 62)
    canv.drawCentredString(largeur / 2, hauteur - 74 * mm, CONFIG["titre"])

    canv.setFont(SERIF_I, 16.5)
    canv.setFillColor(colors.HexColor("#3d392f"))
    canv.drawCentredString(largeur / 2, hauteur - 86 * mm, CONFIG["sous_titre"])

    canv.setStrokeColor(colors.HexColor("#b1543a"))
    canv.setLineWidth(2)
    canv.line(largeur / 2 - 18 * mm, hauteur - 92 * mm,
              largeur / 2 + 18 * mm, hauteur - 92 * mm)

    _prisme(canv, largeur / 2, hauteur - 111 * mm, 34 * mm)

    # sujet du rapport, replié automatiquement sur la largeur utile
    canv.setFont(SERIF_I, 11.5)
    canv.setFillColor(GRIS)
    mots, ligne, lignes = CONFIG["sujet"].split(), "", []
    for mot in mots:
        essai = (ligne + " " + mot).strip()
        if pdfmetrics.stringWidth(essai, SERIF_I, 11.5) > 118 * mm:
            lignes.append(ligne)
            ligne = mot
        else:
            ligne = essai
    lignes.append(ligne)
    y = hauteur - 133 * mm
    for ligne in lignes:
        canv.drawCentredString(largeur / 2, y, ligne)
        y -= 6.4 * mm

    # bloc d'identification
    bloc_haut = hauteur - 190 * mm
    canv.setStrokeColor(FILET)
    canv.setLineWidth(0.6)
    canv.line(marge, bloc_haut + 30 * mm, largeur - marge, bloc_haut + 30 * mm)

    lignes_id = [
        ("PRÉSENTÉ PAR", CONFIG["auteur"]),
        ("ENCADRÉ PAR", CONFIG["encadrant"]),
        ("FILIÈRE", CONFIG["filiere"]),
        ("ANNÉE UNIVERSITAIRE", CONFIG["annee"]),
    ]
    y = bloc_haut + 21 * mm
    for etiquette, valeur in lignes_id:
        canv.setFillColor(GRIS_CLAIR)
        texte_espace(canv, marge + 12 * mm, y, etiquette, SANS, 8, 1.4)
        canv.setFillColor(ENCRE)
        canv.setFont(SERIF, 12)
        canv.drawString(marge + 62 * mm, y, valeur)
        y -= 11 * mm

    # pied de page
    canv.setStrokeColor(FILET)
    canv.setLineWidth(0.6)
    canv.line(marge, 30 * mm, largeur - marge, 30 * mm)
    canv.setFillColor(GRIS_CLAIR)
    texte_espace(canv, marge, 23 * mm, CONFIG["mention"].upper(), SANS, 8, 1.1)
    canv.setFont(SANS, 8)
    canv.drawRightString(largeur - marge, 23 * mm, CONFIG["date"])

    canv.restoreState()


def dessiner_corps(canv, doc):
    """En-tête et pied de page des pages intérieures."""
    largeur, hauteur = A4
    canv.saveState()

    canv.setStrokeColor(FILET)
    canv.setLineWidth(0.5)
    canv.line(24 * mm, hauteur - 20 * mm, largeur - 24 * mm, hauteur - 20 * mm)

    canv.setFont(SANS, 7.6)
    canv.setFillColor(GRIS_CLAIR)
    texte_espace(canv, 24 * mm, hauteur - 17 * mm, "PRISME", SANS, 7.6, 1.4)
    texte_espace(canv, largeur - 24 * mm, hauteur - 17 * mm,
                 "GALERIE ET RECHERCHE D'IMAGES PAR LE CONTENU", SANS, 7.6, 1.0,
                 droite=True)

    canv.setFont(SERIF, 9)
    canv.setFillColor(GRIS)
    canv.drawCentredString(largeur / 2, 14 * mm, str(doc.page))

    canv.restoreState()


class Rapport(BaseDocTemplate):
    """Document A4 avec page de garde, sommaire et signets PDF."""

    def __init__(self, chemin, **options):
        super().__init__(
            chemin, pagesize=A4,
            leftMargin=24 * mm, rightMargin=24 * mm,
            topMargin=26 * mm, bottomMargin=22 * mm,
            title="%s — %s" % (CONFIG["titre"], CONFIG["sous_titre"]),
            author=CONFIG["auteur"], subject=CONFIG["sujet"],
            creator="Prisme", **options
        )
        cadre = Frame(self.leftMargin, self.bottomMargin, LARGEUR_UTILE,
                      HAUTEUR_UTILE, id="corps")
        vide = Frame(0, 0, A4[0], A4[1], id="couverture")
        self.addPageTemplates([
            PageTemplate(id="couverture", frames=[vide],
                         onPage=dessiner_couverture),
            PageTemplate(id="corps", frames=[cadre], onPage=dessiner_corps),
        ])

    def afterFlowable(self, flot):
        """Alimente le sommaire et les signets du PDF."""
        if not isinstance(flot, Paragraph):
            return
        style = flot.style.name
        if style not in ("H1", "H2"):
            return
        niveau = 0 if style == "H1" else 1
        texte = flot.getPlainText()
        cle = "sec-%d" % id(flot)
        self.canv.bookmarkPage(cle)
        self.canv.addOutlineEntry(texte, cle, level=niveau, closed=False)
        self.notify("TOCEntry", (niveau, texte, self.page, cle))
