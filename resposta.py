# -*- coding: utf-8 -*-
"""resposta.py — carrega QE do CCD e filtros, e calcula os eletrons por banda."""
import os, glob
import numpy as np
from carregar import ler_curva
from leds import GRADE

def _reamostra(path):
    x, y = ler_curva(path)
    return np.clip(np.interp(GRADE, x, y, left=0.0, right=0.0), 0, None)

class Resposta:
    """QE do CCD + curvas de transmissao dos filtros, na grade comum."""
    def __init__(self, pasta="resposta/"):
        self.pasta = pasta
        self.qe = None
        self.filtros = {}
        p = os.path.join(pasta, "ccd_qe.csv")
        if os.path.exists(p):
            self.qe = _reamostra(p)
        for f in sorted(glob.glob(os.path.join(pasta, "filtro_*.csv"))):
            nome = os.path.basename(f)[7:-4]
            self.filtros[nome] = _reamostra(f)

    @property
    def ok(self):
        return self.qe is not None and len(self.filtros) > 0

    def eletrons(self, Sn):
        """Sn = fotons/s/nm. Retorna dict {banda: eletrons/s} = integral(Sn * T * QE)."""
        if not self.ok:
            return {}
        return {b: float(np.trapezoid(Sn * T * self.qe, GRADE))
                for b, T in self.filtros.items()}

    def detectado(self, Sn, banda=None):
        """Espectro que efetivamente chega ao detector (e-/s/nm)."""
        if not self.ok:
            return np.zeros_like(GRADE)
        T = self.filtros[banda] if banda else 1.0
        return Sn * self.qe * T
