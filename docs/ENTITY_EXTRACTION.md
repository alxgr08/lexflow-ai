# Extracción de información

LexFlow AI extrae de cada documento procesado los datos que más se consultan en un expediente: personas, organizaciones, fechas, montos, números de expediente, correos y referencias a otros documentos.

## Enfoque híbrido

| Tipo | Técnica | Normalización |
|---|---|---|
| Fechas | Expresión regular (`15 de marzo de 2026`, `15/03/2026`, ISO) con validación de calendario | ISO `2026-03-15` |
| Montos | Expresión regular con moneda antes o después (`S/`, `US$`, `soles`, `dólares`…) | `PEN 1250000.50` (acepta `1,234.56`, `1.234,56` y `1 234`) |
| Expedientes | Expresión regular (`Expediente N.° …`, `Caso Arbitral …`) | número en mayúsculas |
| Correos | Expresión regular | minúsculas |
| Referencias | Expresión regular (`Resolución Gerencial N.° …`, `Oficio N.° …`, `Ley N.° …`) | tipo + número |
| Organizaciones | Regex de razón social (`S.A.C.`, `S.R.L.`…) y de entidades públicas + NER de spaCy filtrado | minúsculas, sin tildes ni puntos |
| Personas | NER de spaCy (`es_core_news_sm`) filtrado por reglas | minúsculas, sin tildes |

**¿Por qué no solo un modelo?** Los formatos fijos, como fechas, montos y expedientes, se resuelven mejor con reglas. Las reglas son exactas y explicables, y se prueban con casos concretos. El NER genérico se reserva para los nombres, que no tienen un formato fijo.

**¿Por qué filtrar el NER?** El modelo general de spaCy confunde las palabras legales en mayúsculas con nombres: "PRIMERA", "Convenio", "Pretensión", "ARRENDADOR". Por eso se descartan los candidatos que contienen palabras de una lista de términos legales o que están escritos todo en mayúsculas, y los nombres de más de 5 o de menos de 2 palabras. Si el nombre empieza con una palabra típica de empresa, como "Inversiones…" o "Constructora…", se clasifica como organización.

## Evaluación (resultado real)

Script: `python -m app.ml.evaluate_entities`. Resultado guardado en `backend/app/ml/artifacts/entity_metrics.json`.

Los nombres del corpus sintético salen de listas conocidas. Por eso la referencia de personas y organizaciones de cada documento se reconstruye de forma exacta. La evaluación usa 400 documentos y cuenta una coincidencia solo cuando el valor normalizado es idéntico.

| Tipo | Método | Precisión | Recall | F1 |
|---|---|---|---|---|
| Personas | spaCy sin filtrar | 49,2 % | 85,2 % | 62,3 % |
| Personas | **Híbrido** | **90,6 %** | 85,2 % | **87,8 %** |
| Organizaciones | spaCy sin filtrar | 4,7 % | 13,3 % | 6,9 % |
| Organizaciones | **Híbrido** | **87,5 %** | **98,7 %** | **92,7 %** |

Las reglas apenas cambian el recall de personas, pero eliminan el 90 % de los falsos positivos.

Los tipos basados en expresiones regulares (fechas, montos, expedientes, correos y referencias) no se evalúan contra este corpus. Se cubren con pruebas unitarias en `backend/tests/test_entities.py`, entre ellas separadores europeos y fechas imposibles como el 31/02.

**Limitaciones:** el corpus es sintético y tiene formatos regulares, así que en documentos reales las cifras serían menores. El ruido OCR simulado del dataset produce nombres deformados ("Migue Paredes") que cuentan como error.

## Revisión humana

- Cada dato guarda su página de aparición (la primera), su número de apariciones, su origen (`auto` o `user`) y si está verificado.
- El usuario puede **verificar**, **corregir**, **descartar** o **añadir** datos. Cada acción queda en la auditoría (`entity.review`).
- **Al reprocesar se respetan las decisiones humanas.** Los datos verificados, corregidos o añadidos se conservan, y los descartados no vuelven a aparecer. Al corregir un dato automático, la detección original se guarda como descartada.
- La búsqueda de documentos también encuentra coincidencias en los datos extraídos, por ejemplo `PEN 1250000` o un número de expediente.

## Integración

Es el tercer paso del pipeline (`extracción de texto → clasificación → entidades`). El modelo de spaCy se carga una sola vez al arrancar. Si no está instalado, la extracción de personas y organizaciones se desactiva con un aviso en el log, y las expresiones regulares siguen funcionando.
