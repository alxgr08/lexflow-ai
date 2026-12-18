# Modelo de clasificación documental

> Prototipo entrenado con **datos sintéticos**. No es un clasificador validado para producción.

## Objetivo

Asignar automáticamente cada PDF a una de 8 categorías: contratos, solicitudes de arbitraje, solicitudes de conciliación, actas, resoluciones, informes, documentos administrativos y otros. Cuando el modelo no está seguro, el documento se deriva a revisión humana.

## Pipeline

```text
texto extraído ─► normalización ─► TF-IDF (1-2 gramas) ─► Logistic Regression ─► probabilidades
                                                                                     │
                     categoría = la más probable; confianza = su probabilidad ◄──────┘
                     confianza < umbral (0.6) ─► "pendiente de revisión"
```

1. **Normalización** (`app/ml/preprocessing.py`): pasa a minúsculas, quita tildes (conserva la ñ), elimina dígitos y puntuación y colapsa espacios. Los números, como montos, DNI o expedientes, no indican el tipo de documento y solo agregan ruido.
2. **TF-IDF.** Cada documento se convierte en un vector. Cada término tiene un peso alto si aparece mucho en ese documento y poco en el resto. Usa unigramas y bigramas (por ejemplo, "audiencia conciliación"), `sublinear_tf` (logaritmo de la frecuencia), stopwords del español, `min_df=2` y `max_df=0.9`.
3. **Logistic Regression multinomial.** Aprende un peso por término y categoría, y aplica *softmax* para convertir los puntajes en probabilidades que suman 1. `class_weight="balanced"`.
4. **Umbral.** Si la probabilidad máxima es menor que `CLASSIFICATION_THRESHOLD` (0.6 por defecto), el documento queda pendiente de revisión.

Se eligió este modelo porque es rápido (milisegundos por documento, sin GPU), funciona bien con poco texto y es **interpretable**: los pesos muestran qué palabras empujan hacia cada categoría. Además entrega probabilidades que se pueden usar como umbral.

## Dataset

`datasets/synthetic/` contiene **1 920 documentos sintéticos**: 8 categorías × 4 plantillas × 60 documentos. Para hacerlo más realista se añadieron:
- cláusulas opcionales;
- truncamiento;
- frases compartidas entre categorías;
- confusores, como un acta de conciliación frente a una solicitud de conciliación;
- ruido tipo OCR.

Ver [datasets/synthetic/README.md](../datasets/synthetic/README.md).

## Protocolo de evaluación

Al generar los datos con plantillas, una división aleatoria pone documentos casi idénticos en entrenamiento y prueba. Por eso se usan dos evaluaciones:

| Evaluación | Qué mide | Resultado |
|---|---|---|
| **Validación cruzada dejando fuera una plantilla por categoría** (4 pliegues). Cada documento se predice con un modelo que nunca vio su plantilla. Alpha se elige *dentro* de cada pliegue (validación anidada). | Generalización a formatos nuevos. **Métrica principal.** | **Exactitud 73,2 %** (±6,9 % entre pliegues: 82,7 / 63,8 / 75,2 / 71,0 %) · F1 macro 71,2 % · log-loss 0,74 |
| División aleatoria estratificada 80/20 | Rendimiento con plantillas conocidas | Exactitud 100 % · log-loss 0,004 |

El 100 % de la división aleatoria **no se presenta como resultado del modelo**. Solo muestra que el dataset es repetitivo dentro de cada plantilla.

### Por categoría (plantillas no vistas)

| Categoría | Precisión | Recall | F1 |
|---|---|---|---|
| Actas | 82,1 % | 78,3 % | 80,2 % |
| Documentos administrativos | 47,2 % | 95,8 % | 63,3 % |
| Contratos | 100 % | 97,5 % | 98,7 % |
| Informes | 84,6 % | 50,4 % | 63,2 % |
| Otros | 60,6 % | 16,7 % | 26,1 % |
| Resoluciones | 85,1 % | 64,2 % | 73,2 % |
| Solicitudes de arbitraje | 72,3 % | 99,2 % | 83,7 % |
| Solicitudes de conciliación | 79,7 % | 83,3 % | 81,5 % |

**Lectura de los errores** (matriz de confusión en la página *Clasificación* de la app):
- **"Otros" se confunde con "administrativo".** Un boletín o una invitación nunca vistos se parecen más a una carta que a cualquier otra cosa. Es la clase más difícil porque, por definición, no tiene un vocabulario propio.
- **Actas de conciliación clasificadas como solicitudes de conciliación** (48 casos). Comparten casi todo el léxico.
- **Informes que se reparten entre varias clases.** Un informe legal habla de contratos y arbitraje.

### Elección del umbral

La regularización se eligió por **log-loss** y no por F1, porque las probabilidades se usan como umbral y tienen que estar bien calibradas. Con plantillas no vistas, la confianza media es de 0,76 en los aciertos y de 0,43 en los errores.

| Umbral | Documentos clasificados automáticamente | Exactitud de esos documentos |
|---|---|---|
| 0,5 | 70 % | 88,8 % |
| **0,6 (por defecto)** | **60 %** | **94,2 %** |
| 0,7 | 50 % | 97,6 % |

Con 0,6, el sistema clasifica solo 6 de cada 10 documentos con un 94 % de acierto, y deriva el resto a una persona. Es un compromiso razonable entre automatizar y equivocarse.

## Integración

- **Clasificación automática.** Se ejecuta como paso del pipeline tras la extracción de texto. Guarda en `classifications` la categoría, la confianza, el top 3, la versión del modelo y la fecha.
- **Documentos no clasificables.** Si tienen menos de `MIN_CLASSIFICATION_CHARS` caracteres útiles (por ejemplo, escaneados sin OCR), no se clasifican y quedan pendientes de revisión.
- **Corrección manual.** `PATCH /api/documents/{id}/classification` registra la decisión humana (`manually_corrected = true`). Las reclasificaciones posteriores quedan en el historial, pero **no sobrescriben** la decisión humana.
- **Versionado y artefactos.** El modelo se carga una sola vez por proceso al iniciar (`app/ml/classifier.py`). Los artefactos están en `backend/app/ml/artifacts/` y la versión tiene el formato `tfidf-logreg-<fecha>-<hash del dataset>`.

## Reentrenar

```bash
python datasets/synthetic/generate.py     # opcional: regenerar el corpus
cd backend
python -m app.ml.train                    # ~1 min; escribe classifier.joblib y metrics.json
```

El artefacto se carga con `joblib` (usa pickle), así que solo deben cargarse modelos generados por este mismo script.

## Limitaciones y mejoras

- Las métricas provienen de documentos sintéticos y **sobreestiman** el rendimiento real. Validarlo requiere un conjunto de documentos reales anonimizados y etiquetados por especialistas.
- Solo usa el texto: no considera la estructura del documento, los sellos ni el diseño de página.
- Mejoras posibles:
  - aprender de las correcciones manuales (reentrenamiento periódico con los documentos revisados);
  - embeddings multilingües (Sentence Transformers) o un modelo de lenguaje para las clases difíciles;
  - un clasificador jerárquico (primero el tipo de documento, luego el subtipo).
