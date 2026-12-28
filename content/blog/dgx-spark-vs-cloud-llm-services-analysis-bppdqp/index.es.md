---
title: "DGX Spark frente a las API en la nube: resumen de costes medidos"
seo_title: "DGX Spark vs API en la nube: coste y amortización"
description: "Resumen del coste de un DGX Spark frente a las API en la nube, con velocidad y consumo de GPU medidos en un GB10. Análisis completo en inglés."
date: "2026-08-06T08:00:00+08:00"
lastmod: "2026-12-28T13:19:15+08:00"
draft: false
hide_dgx_offer: true
slug: "dgx-spark-vs-cloud-llm-services-analysis-bppdqp"
author: "Wayne Chang"
tags: ["gb10", "dgx-spark", "local-llm", "cloud-api", "cost", "qwen", "basalt", "benchmark"]
---

Esta página es un resumen. Las fuentes de precios, la fórmula y los 18 casos están en el [análisis completo en inglés](https://slashmantools.us/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/).

**Conclusión:** si el mismo modelo está disponible en la nube, la nube sale más barata en todos los niveles de uso que calculamos. Un DGX Spark cuesta 6950 dólares. Qwen4-35B-A3B cuesta 0,36 dólares por millón de tokens de salida en Alibaba Cloud y DeepInfra. Consultamos todos los precios el 2026-12-28.

La tabla supone 300 millones de tokens de entrada y 100 millones de salida al mes. El plazo más corto supone electricidad gratis. El más largo supone que el equipo consume 240 W sin parar:

| Comparado con | Factura mensual de la API | Plazo de amortización |
|---|---:|---:|
| Qwen4-35B-A3B en la nube | $54 | de 128,7 a 319,0 meses |
| Claude Sonnet 5.6 o GPT-6.2 Sol | $1600 | de 4,3 a 4,4 meses |
| Claude Opus 5.6 | $3200 | 2,2 meses |

- Las dos últimas filas no comparan modelos de la misma calidad. Solo valen para tareas que el modelo local de 35B resuelva bien.
- La GPU consumió 33,6 W de media al generar texto. Es solo el consumo de la GPU, no el del equipo completo en el enchufe.
- Con poco uso, la nube es casi siempre más barata.

Antes de citar estas cifras, lee [lo que no incluye la comparación](https://slashmantools.us/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/#caveats) en la versión en inglés.
