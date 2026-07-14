# SkyLED — sintetizador de espectro do flat-field

## Instalar (uma vez)

```bash
pip install numpy scipy pandas streamlit plotly
```

## Rodar

Dentro desta pasta:

```bash
streamlit run app.py
```

## ⚠️ A pasta `.streamlit/` é OCULTA

Ela começa com ponto. Se ao descompactar você não vê a pasta `.streamlit/`,
ative "mostrar arquivos ocultos" no seu gerenciador de arquivos.
**Sem ela o tema off-white não funciona** — o app roda, mas com o tema padrão.

Confira no terminal:

```bash
ls -a          # Linux/macOS
dir /a         # Windows
```

Deve aparecer `.streamlit`.

## Estrutura

```
software/
├── .streamlit/
│   └── config.toml     <- TEMA (off-white, texto preto). OCULTO!
├── app.py              <- a interface (é o que você roda)
├── leds.py             <- motor: forma x tamanho -> espectro absoluto
├── resposta.py         <- CCD + filtros -> eletrons por banda
├── carregar.py         <- leitor de CSV tolerante (aceita ; e virgula decimal)
├── vlambda.py          <- tabela CIE V(lambda), converte lumens -> watts
├── gerar_resposta.py   <- gerou as curvas aproximadas de filtro/QE (referencia)
├── leds.csv            <- catalogo dos LEDs
├── curvas/             <- 30 curvas espectrais
└── resposta/           <- QE do CCD + filtros u,g,r,i,z
```

## O que tem na tela

**Barra lateral**
- Atalhos: **Tudo 0%**, **Tudo 100%** e **PWM mestre** (digite a % e clique Aplicar —
  aplica o mesmo duty cycle a todos os LEDs de uma vez).
- Seletor **"Cor das curvas"**: *Cores distintas* (30 cores fortes, separação
  perceptual maximizada em CIELAB) ou *Por comprimento de onda* (cor sai de um mapa
  espectral posicionado pelo λ do LED — UV roxo, verde verde, IR vermelho-escuro).
- Um slider por LED, **ordenados por comprimento de onda**.

**Aba "Espectro emitido"**
- Cada LED em sua cor, a **SOMA em preto grosso**.
- Chave de unidade: fótons/s/nm ou mW/nm. **Use fótons** — é o que o CCD conta.

**Aba "No detector (CCD + filtros)"**
- QE do CCD e transmissão dos filtros u, g, r, i, z.
- Espectro **emitido** vs. o que efetivamente **chega ao detector**.
- Elétrons/s por banda, em número e em %.

**Otimizador** (no rodapé)
- Acha os duty cycles que melhor reproduzem um alvo (mínimos quadrados, 0 ≤ D ≤ 1).
- Pode otimizar o espectro *emitido* ou o espectro *no detector* — a segunda é a
  que realmente importa.

## Tema

Tudo em `.streamlit/config.toml`. Quer outro tom de off-white? Muda o
`backgroundColor`. As cores dos gráficos estão no bloco `PALETA` no topo do `app.py`.

## ⚠️ As curvas de filtro e QE NÃO são reais

Os arquivos em `resposta/` são **aproximações**: super-gaussianas ajustadas aos
λ_central e FWHM publicados do sistema SDSS, e uma QE típica de CCD de silício
back-illuminated.

**Substitua pelas curvas reais do seu instrumento no LNA.** É só sobrescrever os CSVs
(formato `wavelength_nm,throughput`). O software carrega qualquer `filtro_*.csv` que
encontrar — se o telescópio usa Johnson-Cousins, nomeie `filtro_B.csv`, `filtro_V.csv`, etc.

Até lá, os números da aba do detector são **ilustrativos**.

## Estado dos dados

- **28 LEDs ativos.** Ignorados a pedido: LED22 (só tem PPF), LED26 (só tem mW/sr),
  LED29 (sem curva no PDF).
- **PENDENTE — LED18**: eficiência de 93%, fisicamente impossível. Confira em qual
  corrente o datasheet da Cree especifica os 670 mW (provavelmente não é 350 mA).
