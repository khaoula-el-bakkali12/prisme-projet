# -*- coding: utf-8 -*-
"""Registre des chapitres du rapport.

Chaque module de chapitre importe ``chapitre`` et décore ses fonctions :
l'ordre des imports détermine l'ordre du rapport.
"""

SECTIONS = []


def chapitre(fonction):
    """Enregistre une fonction génératrice de contenu comme chapitre."""
    SECTIONS.append(fonction)
    return fonction
