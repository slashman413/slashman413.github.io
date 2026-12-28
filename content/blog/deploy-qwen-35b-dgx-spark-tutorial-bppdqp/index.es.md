---
title: "Qwen4-35B-A3B en un DGX Spark (GB10): resumen de SGLang frente a Basalt"
seo_title: "Qwen4-35B-A3B en DGX Spark: SGLang vs Basalt, medido"
description: "Resumen de mediciones de Qwen4-35B-A3B en un DGX Spark (GB10): velocidad y tiempo hasta el primer token con SGLang y Basalt. Guía completa en inglés."
date: "2026-08-05T08:00:00+08:00"
lastmod: "2026-12-28T12:49:00+08:00"
draft: false
slug: "deploy-qwen-35b-dgx-spark-tutorial-bppdqp"
author: "Wayne Chang"
tags: ["gb10", "dgx-spark", "local-llm", "qwen", "basalt", "sglang", "benchmark"]
---

Esta página es un resumen. La instalación, la configuración, la unidad de systemd y los 18 casos están en la [guía completa en inglés](https://slashmantools.us/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/).

El 2026-12-25 medimos Qwen4-35B-A3B con SGLang y con Basalt en un solo DGX Spark (GB10, 128 GB de memoria unificada), con el mismo script. Ambos motores usaban un contexto de 262.144 tokens y un máximo de 5 solicitudes simultáneas.

Estos son algunos de los casos sin razonamiento (thinking) en los que SGLang no tenía otro tráfico. Cada valor es la mediana de 3 repeticiones:

| Prueba | SGLang | Basalt |
|---|---:|---:|
| Chino tradicional, 1 solicitud, velocidad por solicitud (tok/s) | 32.5 | 65.3 |
| Chino tradicional, 5 simultáneas, rendimiento total (tok/s) | 100.6 | 177.6 |
| Prosa en inglés, 5 simultáneas, rendimiento total (tok/s) | 117.1 | 202.5 |
| Prosa en inglés, 4 simultáneas, tiempo hasta el primer token (s) | 0.21 | 0.55 |

- Basalt generó texto más rápido en los 18 casos. SGLang tardó menos en devolver el primer token en 14 de ellos.
- Los dos motores no se probaron con la misma carga, y usaban archivos de modelo y formatos de caché KV distintos. Antes de citar una proporción, lee las [limitaciones en la guía en inglés](https://slashmantools.us/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/#caveats).

Los datos originales y el script están en la [receta en GitHub (commit 777cc47)](https://github.com/slashman413/dgx-spark-field-notes/tree/777cc474d9b014c3b9384743a46ac28f34324392/qwen4-35b-a3b).
