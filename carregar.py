# -*- coding: utf-8 -*-
"""Leitor robusto de curvas: aceita virgula OU ponto-e-virgula, decimal , ou .,
com ou sem cabecalho (o WebPlotDigitizer exporta em formatos diferentes)."""
import numpy as np, re

def ler_curva(path):
    linhas = open(path, encoding="utf-8-sig", errors="ignore").read().splitlines()
    pts = []
    for ln in linhas:
        ln = ln.strip()
        if not ln: continue
        # separador: ; tem prioridade (se houver ; o , e decimal)
        if ";" in ln:
            campos = ln.split(";")
            campos = [c.replace(",", ".") for c in campos]
        else:
            campos = ln.split(",")
        try:
            x, y = float(campos[0]), float(campos[1])
        except (ValueError, IndexError):
            continue          # cabecalho ou linha suja
        pts.append((x, y))
    if len(pts) < 10:
        raise ValueError(f"{path}: menos de 10 pontos validos")
    a = np.array(pts)
    a = a[np.argsort(a[:, 0])]
    x, idx = np.unique(a[:, 0], return_index=True)
    return x, a[idx, 1]
