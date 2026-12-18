# Dataset sintético de documentos legales y administrativos

> **Todos los datos de este directorio son SINTÉTICOS.** Los nombres, empresas, montos, DNI, RUC y expedientes son ficticios y se generan al azar. No representan personas, casos ni documentos reales.

- `generate.py` es un generador determinista (semilla fija) que produce `documents.csv`.
- `documents.csv` tiene las columnas `id`, `label`, `template` y `text`.

## Composición

8 categorías × 4 plantillas × 60 documentos = **1 920 documentos**.

| Etiqueta | Plantillas |
|---|---|
| `contrato` | locación de servicios, arrendamiento, compraventa, obra |
| `solicitud_arbitraje` | petición formal, inicio con designación de árbitro, árbitro de emergencia, carta |
| `solicitud_conciliacion` | obligación de dar suma de dinero, desalojo, alimentos, empresa |
| `acta` | instalación del tribunal, conciliación con acuerdo, inasistencia, sesión de directorio |
| `resolucion` | resolución procesal, laudo, resolución administrativa, recusación |
| `informe` | pericial, de gestión, técnico, legal |
| `administrativo` | oficio, memorando, constancia, carta |
| `otros` | currículum, boletín, invitación, manual de usuario |

## Variabilidad introducida a propósito

- **Cláusulas opcionales y truncamiento.** El 25 % de los documentos se corta, para simular que solo se leyeron las primeras páginas.
- **Frases compartidas entre categorías:** fechas, folios, despedidas, domicilios.
- **Confusores reales.** Un contrato puede mencionar el arbitraje, un acta de conciliación repite el lenguaje de la solicitud y un informe legal habla de contratos.
- **Ruido tipo OCR.** En el 15 % de los documentos se eliminan caracteres al azar.

## Limitación

Aun con estas variaciones, los documentos salen de plantillas. Las métricas obtenidas sobre este corpus **sobreestiman** el rendimiento con documentos reales. Por eso la evaluación principal reserva plantillas completas que el modelo nunca vio (ver `docs/ML_MODEL.md`).

Para regenerar el corpus:

```bash
python datasets/synthetic/generate.py
```
