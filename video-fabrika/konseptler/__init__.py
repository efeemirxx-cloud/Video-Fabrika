# -*- coding: utf-8 -*-
"""Konsept kaydı. Yeni konsept: bu klasöre modül ekle (AD + uret(plan, taban, kurgu_klasor) → kurgu sözlüğü),
sonra aşağıdaki KONSEPTLER sözlüğüne kaydet."""
from . import ritim_tanitim, sehir_kanca, vitrin

KONSEPTLER = {
    "ritim": ritim_tanitim,
    "vitrin": vitrin,
    "sehir_kanca": sehir_kanca,
}


def getir(ad):
    if ad not in KONSEPTLER:
        raise ValueError(f"Bilinmeyen konsept: {ad} (var olanlar: {', '.join(KONSEPTLER)})")
    return KONSEPTLER[ad]
