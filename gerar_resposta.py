# -*- coding: utf-8 -*-
"""
gerar_resposta.py — gera curvas APROXIMADAS de filtros SDSS ugriz e de QE de CCD.

!!! ATENCAO !!!
Estas curvas sao APROXIMACOES PARAMETRICAS, geradas a partir dos lambda_central e
FWHM publicados do sistema SDSS. NAO SAO as curvas medidas do seu instrumento.
Servem para o software funcionar de imediato e para voce ver o conceito.

SUBSTITUA pelos arquivos reais do seu telescopio/CCD no LNA assim que os tiver:
basta jogar CSVs (wavelength_nm,throughput) na pasta resposta/ com os nomes
filtro_u.csv, filtro_g.csv, ... e ccd_qe.csv.
"""
import numpy as np, os

G = np.arange(250.0, 1201.0, 1.0)
os.makedirs("resposta", exist_ok=True)

# SDSS: (lambda_central nm, FWHM nm, transmissao de pico, "achatamento" do topo)
SDSS = {"u": (356.5,  58.0, 0.13, 3),
        "g": (470.0, 126.0, 0.46, 4),
        "r": (617.5, 115.0, 0.55, 5),
        "i": (748.0, 123.0, 0.40, 5),
        "z": (893.0, 100.0, 0.13, 3)}

for b, (lc, fw, tmax, n) in SDSS.items():
    s = fw / (2 * (np.log(2)) ** (1 / (2 * n)))          # super-gaussiana: topo chato
    t = tmax * np.exp(-((G - lc) / s) ** (2 * n))
    t[t < 1e-4] = 0.0
    np.savetxt(f"resposta/filtro_{b}.csv", np.c_[G, t], delimiter=",", fmt="%.1f,%.6f",
               header="wavelength_nm,throughput", comments="")

# QE tipica de CCD de silicio back-illuminated (deep depletion)
NOS = np.array([[250,.15],[300,.25],[350,.55],[400,.80],[450,.90],[500,.94],
                [550,.95],[600,.94],[650,.92],[700,.88],[750,.82],[800,.72],
                [850,.58],[900,.42],[950,.26],[1000,.12],[1050,.04],[1100,.01],[1200,0.]])
qe = np.clip(np.interp(G, NOS[:, 0], NOS[:, 1], left=0, right=0), 0, 1)
np.savetxt("resposta/ccd_qe.csv", np.c_[G, qe], delimiter=",", fmt="%.1f,%.6f",
           header="wavelength_nm,qe", comments="")
print("gerados:", sorted(os.listdir("resposta")))
