# -*- coding: utf-8 -*-
"""
leds.py — Fase 3: transforma FORMA (curva normalizada) + TAMANHO (Phi do datasheet)
em ESPECTRO ABSOLUTO, e combina os LEDs.

Uso tipico:
    from leds import Banco
    b = Banco("leds.csv", "curvas/")
    b.relatorio()                          # checagem de sanidade
    lam, S = b.combinar({"LED01": 0.5, "LED04": 1.0})   # duty cycles 0..1
"""
import csv
import os
import numpy as np
from scipy.interpolate import PchipInterpolator

import vlambda
from carregar import ler_curva

H_PLANCK = 6.62607015e-34      # J.s
C_LUZ    = 2.99792458e8        # m/s
K_LUMEN  = 683.0               # lm/W no pico fotopico

GRADE = np.arange(200.0, 1201.0, 1.0)   # grade comum: 200-1200 nm, passo 1 nm


class LED:
    def __init__(self, meta, lam, s):
        self.meta = meta
        self.id = meta["id"]
        self.part = meta["part_number"]

        # --- FORMA: reamostra na grade comum, normaliza no pico ---
        f = PchipInterpolator(lam, s, extrapolate=False)
        shape = f(GRADE)
        shape[~np.isfinite(shape)] = 0.0
        shape = np.clip(shape, 0, None)
        if shape.max() <= 0:
            raise ValueError(f"{self.id}: curva nula")
        self.shape = shape / shape.max()

        # --- TAMANHO: descobre o fator k [W/nm] ---
        fe = _num(meta.get("phi_e_mW"))     # mW
        fv = _num(meta.get("phi_v_lm"))     # lm
        if fe is not None:
            self.k = (fe * 1e-3) / np.trapezoid(self.shape, GRADE)
            self.rota = "Phi_e"
        elif fv is not None:
            denom = K_LUMEN * np.trapezoid(self.shape * vlambda.V(GRADE), GRADE)
            if denom <= 0:
                raise ValueError(f"{self.id}: tem lumens mas nao emite no visivel. "
                                 "Datasheet inconsistente ou curva errada.")
            self.k = fv / denom
            self.rota = "Phi_v"
        else:
            raise ValueError(f"{self.id}: sem phi_e_mW nem phi_v_lm no leds.csv")

        # --- ESPECTRO ABSOLUTO ---
        self.Se = self.k * self.shape                       # W/nm
        self.Sn = self.Se * (GRADE * 1e-9) / (H_PLANCK * C_LUZ)   # fotons/s/nm

    # --- grandezas derivadas, para checagem de sanidade ---
    @property
    def phi_e_W(self):   return float(np.trapezoid(self.Se, GRADE))
    @property
    def phi_v_lm(self):  return float(K_LUMEN * np.trapezoid(self.Se * vlambda.V(GRADE), GRADE))
    @property
    def eficacia(self):  return self.phi_v_lm / self.phi_e_W if self.phi_e_W else np.nan
    @property
    def fotons_s(self):  return float(np.trapezoid(self.Sn, GRADE))
    @property
    def lam_pico(self):  return float(GRADE[int(self.shape.argmax())])
    @property
    def fwhm(self):
        a = GRADE[self.shape >= 0.5]
        return float(a[-1] - a[0]) if len(a) > 1 else np.nan


def _num(x):
    try:
        x = str(x).strip().replace(",", ".")
        return float(x) if x not in ("", "-", "nan", "None") else None
    except Exception:
        return None


class Banco:
    def __init__(self, csv_path, dir_curvas):
        self.leds = {}
        self.erros = []
        with open(csv_path, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                if not row.get("id"): continue
                p = os.path.join(dir_curvas, row["arquivo_curva"])
                try:
                    x, y = ler_curva(p)
                    led = LED(row, x, y)
                    self.leds[led.id] = led
                except Exception as e:
                    self.erros.append((row["id"], str(e)))

    def combinar(self, duty):
        """duty: dict {id: 0..1}. Retorna (lambda, W/nm, fotons/s/nm)."""
        Se = np.zeros_like(GRADE)
        Sn = np.zeros_like(GRADE)
        for i, D in duty.items():
            if i not in self.leds: continue
            D = float(np.clip(D, 0, 1))
            Se += D * self.leds[i].Se
            Sn += D * self.leds[i].Sn
        return GRADE, Se, Sn

    # ---------- CHECAGEM 1: a FORMA ----------
    def check_forma(self, L):
        """Compara pico e FWHM da curva extraida com os valores TABELADOS
        no datasheet (colunas lambda_pico_nm / fwhm_nm do leds.csv).
        E o unico teste honesto da forma."""
        if L.eficacia > K_LUMEN * 1.001:
            return "IMPOSSIVEL: LER > 683 lm/W"
        ref_p = _num(L.meta.get("lambda_pico_nm"))
        ref_w = _num(L.meta.get("fwhm_nm"))
        msg = []
        if ref_p is not None:
            d = abs(L.lam_pico - ref_p)
            msg.append(f"pico {L.lam_pico:.0f}/{ref_p:.0f}" + ("" if d <= 8 else " ERRO"))
        if ref_w is not None:
            d = abs(L.fwhm - ref_w)
            msg.append(f"FWHM {L.fwhm:.0f}/{ref_w:.0f}" + ("" if d <= max(6, .25*ref_w) else " ERRO"))
        if not msg:
            return "sem ref no csv -> validar por cromaticidade"
        return " ".join(msg)

    # ---------- CHECAGEM 2: o TAMANHO (eficiencia de parede) ----------
    def check_tamanho(self, L):
        """Phi_e nao pode passar da potencia ELETRICA de entrada. Unico teste
        real do Phi -- e por isso o leds.csv precisa de V_F_ref_V e I_F_ref_mA."""
        vf = _num(L.meta.get("V_F_ref_V"))
        i_f = _num(L.meta.get("I_F_ref_mA"))
        if vf is None or i_f is None:
            return "sem V_F/I_F -> Phi NAO conferido"
        pel = vf * i_f * 1e-3
        eta = L.phi_e_W / pel
        if eta > 0.85:
            return f"IMPOSSIVEL: eta={eta*100:.0f}% (>{85}%). Phi ou unidade errada!"
        if eta < 0.05:
            return f"SUSPEITO: eta={eta*100:.1f}%. Phi baixo demais?"
        return f"eta={eta*100:.0f}% ok"

    def relatorio(self):
        print(f"{'id':7s} {'part':20s} {'rota':6s} {'pico':>5s} {'FWHM':>5s} "
              f"{'Phi_e':>9s} {'fotons/s':>10s} | {'FORMA':28s} | TAMANHO")
        print("-" * 118)
        for L in self.leds.values():
            print(f"{L.id:7s} {L.part[:20]:20s} {L.rota:6s} {L.lam_pico:5.0f} {L.fwhm:5.0f} "
                  f"{L.phi_e_W*1e3:8.1f}m {L.fotons_s:10.2e} | {self.check_forma(L):28s} | "
                  f"{self.check_tamanho(L)}")
        for i, e in self.erros:
            print(f"{i:7s} ERRO: {e}")
