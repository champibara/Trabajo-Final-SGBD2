# Empleo informal en el Perú (ENAHO 2021-2025)

Trabajo final de Base de Datos II. Tablero de inteligencia de negocios en Power BI para priorizar acciones de formalización laboral, con los microdatos de la Encuesta Nacional de Hogares (ENAHO) del INEI.

## Contenido

| Carpeta | Qué hay |
|---|---|
| `informe/` | Informe final (PDF y Word) y sus figuras |
| `docs/` | Bitácora de ETL y modelo, diccionario de datos (Excel) y hallazgos de la reconstrucción de la informalidad |
| `codigo/` | Script de reconstrucción de la informalidad 2024-2025 y su validación contra la variable oficial |
| `power_bi/` | Proyecto de Power BI en formato `.pbip` (modelo en TMDL e informe en PBIR): 7 dimensiones, 1 tabla de hechos, 32 medidas DAX, 2 roles de seguridad y 3 páginas |

## Cómo abrir el tablero

1. Abrir `power_bi/pbi_empleo_informal_bd2.pbip` con Power BI Desktop.
2. Ajustar los parámetros de Power Query `pRootPath`, `pRutaOcupinf` y `pRutaDatosINEI` a las carpetas locales.
3. Actualizar los datos.

## Datos

Los microdatos **no se incluyen**: son confidenciales para el equipo y pesan más de 1 GB. Se descargan del INEI (https://proyectos.inei.gob.pe/microdatos/): ENAHO, módulos 400 y 500, 2021-2025. Las proyecciones de población son del INEI (2018-2026 por distrito y 1995-2030 por departamento).

## Aviso

La informalidad de 2024 y 2025 es una **estimación propia** del equipo: el INEI no publica la variable oficial (`OCUPINF`) en esos años. Las metas de los KPI son supuestos del equipo, no metas oficiales.
