# Reconstrucción de OCUPINF para 2024 y 2025: hallazgos de la documentación

Fuentes revisadas: `docs/data_dictionary` (5 diccionarios) y `docs/methodology` (16 PDF), convertidos a texto.

## 1. Qué dice la documentación

- `OCUPINF` ("Situación de informalidad, ocupación principal": 1 = Empleo informal, 2 = Empleo formal) y `EMPLPSEC` ("Empleo informal dentro y fuera del sector informal") aparecen en el diccionario de 2021, 2022 y 2023, al final del módulo 500.
- **No aparecen** en los diccionarios de 2024 ni de 2025. No hay una variable con otro nombre que las reemplace.
- Ni los diccionarios ni las fichas técnicas del repo explican **cómo se calcula** `OCUPINF`. Solo la listan. La regla exacta hay que sacarla de una publicación del INEI sobre empleo informal, que no está en el repo.

## 2. Variables candidatas (existen en 2021–2025)

Módulo 500 (`Enaho01a-AAAA-500`, el que ya usan):

| Variable | Contenido |
|---|---|
| P507 | Categoría ocupacional: 1 Empleador, 2 Independiente, 3 Empleado, 4 Obrero, 5 Trabajador familiar no remunerado, 6 Trabajador del hogar, 7 Otro |
| P510 | Para quién trabajó (FF.AA., administración pública, empresa pública, service, empresa privada, otra) |
| P510A1 | ¿El negocio está registrado en la SUNAT? 1 Persona jurídica, 2 Persona natural (RUC, RUS, RER), 3 No registrado |
| P510B | ¿Lleva libros de cuentas o sistema de contabilidad? 1 Sí, 2 No |
| P511A | Tipo de contrato (1 indefinido … 7 sin contrato) |
| P512A, P512B | Tamaño de la empresa (hasta 20 personas … más de 500) |

Módulo 400 (`Enaho01a-AAAA-400`, **no está en el repo ni en el CSV unificado**):

| Variable | Contenido |
|---|---|
| P4191 a P4198 | Sistema de seguro de salud al que está afiliado (EsSalud, privado, EPS, FF.AA., SIS, otros) |
| P419A1 a P419A8 | Quién aporta las cuotas: 1 su centro de trabajo, 2 uno mismo, 3 jubilado, 4 un familiar |

## 3. Corrección a lo que sugerí antes

Había listado `P558A1`–`P558A5` como candidatas. Según el diccionario, son preguntas de **ingresos extraordinarios y afiliación a un sistema de pensiones**, no de seguro de salud. No sirven para esta regla. El seguro de salud que aporta el empleador está en el módulo 400.

## 4. Consecuencia

Para reconstruir `OCUPINF` hace falta descargar, además del módulo 500, el **módulo 400 (Salud)** de los cinco años. El CSV unificado del repo no alcanza.

## 5. Plan de validación

1. Descargar módulos 500 y 400 de 2021 a 2025 (`proyectos.inei.gob.pe/microdatos`).
2. Unir ambos módulos por AÑO + CONGLOME + VIVIENDA + HOGAR + CODPERSO.
3. Probar varias reglas candidatas de informalidad (basadas en P507, P510A1, P510B y en si el empleador aporta el seguro de salud).
4. Compararlas con el `OCUPINF` oficial de 2021, 2022 y 2023.
5. Si una regla coincide casi del todo (por ejemplo, 99 % o más de los registros), aplicarla a 2024 y 2025 y declararlo en el informe como estimación propia. Si ninguna coincide, limitar la informalidad a 2021–2023.

## 6. Resultado de la reconstrucción (ejecutada el 17/12/2026)

Script: `reconstruir_ocupinf.py`. Resultados: `ocupinf_validacion.csv` y `ocupinf_reconstruido.csv` (una fila por persona ocupada).

Regla (1 = informal, 2 = formal), solo para ocupados (OCU500 = 1):
1. Trabajador familiar no remunerado u "otro" (P507 = 5 o 7): informal.
2. Negocio sin RUC (P510A1 = 3), cualquier categoría: informal.
3. Asalariado, obrero o trabajador del hogar (P507 = 3, 4, 6) sin seguro de salud pagado por su centro de trabajo (módulo 400, P419Ak = 1 en alguno de los 8 sistemas): informal.
4. Todo lo demás: formal.

| Año | Ocupados (muestra) | Tasa oficial (OCUPINF) | Tasa reconstruida | Coincidencia registro a registro |
|---|---|---|---|---|
| 2021 | 59 935 | 76,83 % | 76,70 % | 99,68 % |
| 2022 | 61 181 | 75,72 % | 75,66 % | 99,76 % |
| 2023 | 59 447 | 73,94 % | 73,83 % | 99,71 % |
| 2024 | 58 579 | no existe | 74,10 % | no se puede validar |
| 2025 | 57 716 | no existe | 73,44 % | no se puede validar |

Limitaciones que hay que declarar en el informe:
- La regla se ajustó con datos de 2021–2023. Para 2024 y 2025 se asume que el cuestionario y la metodología del INEI no cambiaron en las variables usadas (P507, P510A1, P419Ak), y que no hay forma de comprobarlo contra el dato oficial.
- Es una estimación propia. El INEI no publica la fórmula en los documentos del repo. Se desvía del dato oficial en unos 0,3 % de los registros.
- Se ensayaron otras variantes (libros contables, tipo de contrato, solo EsSalud) y fueron peores.
