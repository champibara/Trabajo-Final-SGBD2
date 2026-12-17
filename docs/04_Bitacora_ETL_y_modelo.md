# Bitácora de ETL y modelo: informalidad laboral ENAHO 2021-2025

Registro paso a paso de los cambios hechos al modelo `pbi_empleo_informal_bd2`. Sirve de base para las secciones «Fuentes y ETL», «Modelo dimensional» y «KPI y medidas DAX» del informe. Fecha de trabajo: 17/12/2026.

## 1. Fuentes y ETL

### 1.1 Ruta de los datos en Power Query

Los CSV del módulo 500 estaban referenciados con una ruta del equipo de un integrante. Para que cualquier integrante pueda actualizar el modelo:

- Se ajustó el parámetro `pRootPath` a la carpeta del repositorio `ETL_bd2` de este equipo. La función `fn_Read_ENAHO` construye desde ahí `Data\raw\inei_enaho\Enaho01a-AAAA-500.csv`.
- Se creó el parámetro `pRutaOcupinf` (grupo `00_Parameters`) con la ruta del CSV de informalidad reconstruida. Así ninguna ruta queda escrita dentro de las consultas.

Al abrir el modelo en otro equipo, solo se cambian estos dos parámetros.

### 1.2 Incorporación de la informalidad reconstruida

**Por qué.** El INEI incluye `OCUPINF` en el módulo 500 de 2021, 2022 y 2023, pero no en 2024 ni 2025. Sin esa variable, las banderas `FLAG_INFORMAL` y `FLAG_FORMAL` salían en blanco en los dos últimos años y las tasas no se podían calcular.

**Qué se hizo.** Se reconstruyó la variable con el script `reconstruir_ocupinf.py`. La regla (1 = informal, 2 = formal) es:

1. Trabajador familiar no remunerado u «otro» (`P507` = 5 o 7): informal.
2. Negocio sin RUC (`P510A1` = 3), en cualquier categoría: informal.
3. Asalariado, obrero o trabajador del hogar (`P507` = 3, 4 o 6) sin seguro de salud pagado por su centro de trabajo (módulo 400, `P419Ak` = 1): informal.
4. Todo lo demás: formal.

**Validación.** Contra el `OCUPINF` oficial de 2021-2023 coincide en 99,68 %, 99,76 % y 99,71 % de los registros. Para 2024 y 2025 no existe dato oficial con el que comparar.

| Año | Ocupados (muestra) | Tasa oficial | Tasa reconstruida |
|---|---|---|---|
| 2021 | 59 935 | 76,83 % | 76,70 % |
| 2022 | 61 181 | 75,72 % | 75,66 % |
| 2023 | 59 447 | 73,94 % | 73,83 % |
| 2024 | 58 579 | no existe | 74,10 % |
| 2025 | 57 716 | no existe | 73,44 % |

**Limitación declarada.** Es una estimación propia del equipo. Se asume que el cuestionario no cambió en las variables usadas (`P507`, `P510A1`, `P419Ak`) entre 2023 y 2025, y esto no se puede comprobar.

### 1.3 Pasos aplicados en Power Query

| # | Consulta | Paso | Detalle |
|---|---|---|---|
| 1 | `Raw_OCUPINF_Reconstruido` (nueva, grupo `01_Raw`) | Leer el CSV | UTF-8, separador coma, ruta del parámetro `pRutaOcupinf` |
| 2 | ídem | Claves como texto | `ANIO`, `CONGLOME`, `VIVIENDA`, `HOGAR`, `CODPERSO` se leen como texto para conservar los ceros iniciales (por ejemplo `005007`) |
| 3 | ídem | Construir `ID_REGISTRO` | Concatenación `ANIO + CONGLOME + VIVIENDA + HOGAR + CODPERSO`, igual que en `Stg_ENAHO_Clean` (17 caracteres) |
| 4 | ídem | Conservar columnas | Solo `ID_REGISTRO` y `OCUPINF_RECONSTRUIDO` (tipo entero) |
| 5 | `Fact_Empleo` | Unir (izquierda) | Por `ID_REGISTRO` contra `Raw_OCUPINF_Reconstruido` |
| 6 | `Fact_Empleo` | `OCUPINF_FINAL` | Oficial (`OCUPINF`) si el año es ≤ 2023; reconstruida si es 2024 o 2025 |
| 7 | `Fact_Empleo` | `FUENTE_INFORMALIDAD` | «Oficial» (2021-2023) o «Reconstruido» (2024-2025) |
| 8 | `Fact_Empleo` | `FLAG_INFORMAL` y `FLAG_FORMAL` | Ahora se calculan desde `OCUPINF_FINAL`, no desde `OCUPINF` |

**Decisión de diseño.** `ID_REGISTRO` ya contiene los cinco campos de la clave de persona. Por eso la unión se hace por esa sola columna de texto y no hace falta traer `CONGLOME`, `VIVIENDA`, `HOGAR` ni `CODPERSO` a la tabla de hechos. Esto también ayuda a la seguridad: esas claves no quedan expuestas como campos separados.

### 1.4 Fuente de población (denominador de las tasas por habitante)

**Fuente elegida.** INEI, *Perú: población total proyectada al 30 de junio de cada año, según departamento, provincia y distrito, 2018-2026* (Cuadro N.° 01, información de carácter referencial). Archivo XLSX descargado de gob.pe el 17/12/2026.

**Revisión del archivo.**

| Comprobación | Resultado |
|---|---|
| Niveles | 25 departamentos, 196 provincias y 1 892 distritos |
| Ubigeo | Los 1 892 ubigeos coinciden al 100 % con `Dim_Geografia` y con el archivo de referencia del repositorio |
| Cuadre de totales | La suma de distritos y la de departamentos igualan el total nacional en 2021, 2022, 2023, 2024 y 2025 (diferencia 0) |
| Total nacional proyectado | 33 035 304 (2021), 33 396 698 (2022), 33 725 844 (2023), 34 038 457 (2024), 34 350 244 (2025) |
| Variables | Solo población total. No trae población de 14 años o más |

**Problemas a tratar en Power Query.**

1. Los nombres traen marcas de nota al pie (por ejemplo «AHUAYRO 15/»). No se usan: el nombre se toma de `Dim_Geografia` y la unión se hace por ubigeo.
2. Hay celdas de texto («Distrito creado en 2021») en distritos creados después de 2018. Se convierten a vacío. En 2021-2025 solo afectan a dos distritos: Alto Trujillo (130112, sin dato en 2021 y 2022) y Santa Rosa de Loreto (160405, solo desde 2025).
3. Las filas de departamento y provincia se descartan para no duplicar población.
4. La tabla se pasa a formato largo: ubigeo, año y población.

**Archivo anterior del repositorio.** El archivo `Dim_Geografia_Poblacion.csv` del repositorio no indica fuente ni año. Su total (35 843 232) es entre 1,22 y 1,25 veces la proyección oficial, y no coincide con el total nacional de ningún año. Por eso no se usa como denominador.

**Limitación.** La proyección es referencial y se calcula al 30 de junio, mientras que la ENAHO se levanta durante todo el año. Al no existir población de 14 años o más por distrito en esta fuente, la medida «informales por 1 000 habitantes» se define sobre población total.

### 1.5 Fuente de población por edad (denominador de 14 años o más)

**Fuente.** INEI, *Estimaciones y proyecciones de población por departamento, 1995-2030* (libro Lib1722, capítulo 2, archivo `cap0201.xlsx`). Hoja «POB. TOTAL 1995-2030»: población al 30 de junio por grupo quinquenal de edad y departamento, un bloque por año.

**Revisión del archivo.**

| Comprobación | Resultado |
|---|---|
| Cobertura | 25 departamentos y el total nacional, años 1995 a 2030 |
| Grupos de edad | 0-4, 5-9, 10-14, 15-19, …, 75-79 y 80 o más |
| Suma de grupos | Igual al total de cada departamento en 2021-2025 |
| Suma de departamentos | Igual al total nacional en 2021-2025 |
| Coincidencia con el archivo distrital (1.4) | Los totales por departamento son idénticos en 2021 y 2025. Ambos archivos pertenecen a la misma proyección |

**Límite de la fuente.** Los grupos son quinquenales y el corte de la ENAHO es de 14 años o más, pero la fuente separa 10-14 y 15-19. Hay dos formas de definir el denominador:

- **15 años o más:** exacto con los grupos de la fuente.
- **14 años o más (estimada):** 15 años o más más una quinta parte del grupo 10-14, bajo el supuesto de que la población se reparte por igual entre las cinco edades del grupo. Es un supuesto del equipo y se declara como tal.

| Año | Población total | 15 años o más | 14 años o más (estimada) |
|---|---|---|---|
| 2021 | 33 035 304 | 24 928 336 | 25 470 834 |
| 2022 | 33 396 698 | 25 287 969 | 25 822 407 |
| 2023 | 33 725 844 | 25 604 161 | 26 130 227 |
| 2024 | 34 038 457 | 25 900 360 | 26 419 971 |
| 2025 | 34 350 244 | 26 200 012 | 26 717 319 |

La columna de 14 años o más es la suma de los 25 departamentos, cada uno redondeado al entero. Por eso difiere en 1 del cálculo con decimales.

**Uso en el modelo.** Esta población solo existe por departamento. La medida de informales por 1 000 habitantes de 14 años o más se calcula a nivel departamento; a nivel provincia y distrito se usa la población total del archivo 1.4.

## 2. Modelo dimensional

Columnas nuevas en `Fact_Empleo`:

| Columna | Tipo | Visible | Descripción |
|---|---|---|---|
| `OCUPINF_RECONSTRUIDO` | entero | No | Clasificación reconstruida (1 informal, 2 formal), 2021-2025 |
| `OCUPINF_FINAL` | entero | No | Oficial 2021-2023, reconstruida 2024-2025 |
| `FUENTE_INFORMALIDAD` | texto | Sí | «Oficial» o «Reconstruido». Se usa en etiquetas y tooltips |

Granularidad sin cambios: una fila por persona ocupada y año, con clave `ID_REGISTRO`.

### 2.1 Tablas de población

Se agregaron dos tablas de referencia, cargadas con Power Query desde los XLSX originales del INEI. Ambas dependen del parámetro `pRutaDatosINEI` (carpeta `Datos_INEI`).

| Tabla | Granularidad | Columnas | Origen |
|---|---|---|---|
| `Poblacion_Distrital` | Un distrito por año (2021-2025) | `UBIGEO`, `ANIO`, `POBLACION_TOTAL` | Proyección distrital 2018-2026 (1.4) |
| `Poblacion_Departamento` | Un departamento por año (2021-2025) | `COD_DEPARTAMENTO`, `DEPARTAMENTO_INEI`, `ANIO`, `POB_TOTAL`, `POB_15_MAS`, `POB_14_MAS_EST` | Lib1722, capítulo 2 (1.5) |

**Pasos de Power Query de `Poblacion_Distrital`:** leer la hoja del XLSX; quitar las 6 filas de título; conservar solo distritos (ubigeo de 6 dígitos que no termina en 00); seleccionar 2021-2025; ubigeo como texto con ceros; reemplazar «Distrito creado en…» por vacío; pasar a formato largo; quitar los años sin dato; tipar.

**Pasos de Power Query de `Poblacion_Departamento`:** leer la hoja; marcar el año de cada bloque desde su título y rellenar hacia abajo; conservar las filas de departamento de 2021-2025 (sin el total nacional); asignar el código de departamento por posición en el orden del INEI (01 Amazonas … 25 Ucayali); sumar los grupos de 15 años o más; estimar 14 años o más (15+ más una quinta parte del grupo 10-14); tipar.

**Relaciones.**

- `Poblacion_Distrital[UBIGEO]` → `Dim_Geografia[UBIGEO]`: muchos a uno, un solo sentido, activa. Así la población responde a los mismos filtros de territorio que la tabla de hechos.
- `Poblacion_Departamento` no tiene relación física. Un departamento tiene muchos distritos en `Dim_Geografia`, y una relación por `COD_DEPARTAMENTO` sería de muchos a muchos. En su lugar, la medida de 14+ vincula ambas tablas con `TREATAS`.
- Ninguna de las dos se relaciona con `Dim_Tiempo`, porque esa dimensión es mensual y el año no es único. El año se filtra dentro de las medidas.

**Comprobaciones al cargar.**

- Distritos con dato: 1 890 (2021 y 2022), 1 891 (2023 y 2024) y 1 892 (2025). La diferencia son Alto Trujillo y Santa Rosa de Loreto, creados después.
- Total por año igual al total nacional del INEI en los cinco años.
- Suma de distritos igual al total del departamento en los 25 departamentos de 2025 (diferencia máxima 0).
- Los 25 códigos de departamento asignados por posición coinciden con los nombres de `Dim_Geografia`.
- Los 1 892 ubigeos de la población coinciden con los de `Dim_Geografia`, sin faltantes en ningún sentido.

## 3. Medidas DAX

### 3.1 Medida corregida

`Poblacion Clasificada` contaba solo los registros con `OCUPINF` igual a 1 o 2, y por eso quedaba en blanco en 2024 y 2025. Ahora usa la clasificación final del modelo:

```dax
Poblacion Clasificada =
CALCULATE(
    [Poblacion Ocupada],
    Fact_Empleo[OCUPINF_FINAL] IN {1, 2}
)
```

Las demás medidas básicas (`Empleo Informal`, `Empleo Formal`, `Tasa de Informalidad`, `Tasa de Formalidad`, `Cobertura de Clasificacion`) no se modificaron, porque ya dependen de `FLAG_INFORMAL`, `FLAG_FORMAL` y `Poblacion Clasificada`.

### 3.2 Medidas de población (carpeta «Poblacion»)

Las cuatro medidas devuelven vacío si no hay un solo año en el contexto, para no mezclar poblaciones de años distintos.

```dax
Poblacion Total Proyectada =
VAR _anio = SELECTEDVALUE(Dim_Tiempo[Año])
RETURN
    IF(
        NOT ISBLANK(_anio),
        CALCULATE(
            SUM(Poblacion_Distrital[POBLACION_TOTAL]),
            Poblacion_Distrital[ANIO] = _anio
        )
    )
```

```dax
Poblacion 14 Mas Estimada =
VAR _anio = SELECTEDVALUE(Dim_Tiempo[Año])
RETURN
    IF(
        NOT ISBLANK(_anio)
            && NOT ISFILTERED(Dim_Geografia[PROVINCIA])
            && NOT ISFILTERED(Dim_Geografia[DISTRITO]),
        CALCULATE(
            SUM(Poblacion_Departamento[POB_14_MAS_EST]),
            Poblacion_Departamento[ANIO] = _anio,
            TREATAS(
                VALUES(Dim_Geografia[COD_DEPARTAMENTO]),
                Poblacion_Departamento[COD_DEPARTAMENTO]
            )
        )
    )
```

```dax
Informales por 1000 Hab =
DIVIDE([Empleo Informal], [Poblacion Total Proyectada]) * 1000

Informales por 1000 Hab 14 Mas =
DIVIDE([Empleo Informal], [Poblacion 14 Mas Estimada]) * 1000
```

**Alcance de cada medida.**

| Medida | Nacional | Departamento | Provincia y distrito |
|---|---|---|---|
| `Poblacion Total Proyectada` | Sí | Sí | Sí |
| `Poblacion 14 Mas Estimada` | Sí | Sí | En blanco (la fuente no la tiene) |
| `Informales por 1000 Hab` | Sí | Sí | Sí, con la advertencia de muestra |
| `Informales por 1000 Hab 14 Mas` | Sí | Sí | En blanco |

**Advertencia para el informe.** A nivel distrito el numerador sale de la ENAHO, que no es representativa en ese nivel, y el denominador es una proyección referencial. La medida distrital debe mostrarse junto al tamaño de muestra (`Ocupados Muestrales`).

### 3.3 Inteligencia de tiempo (carpeta «Tiempo»)

La dimensión `Dim_Tiempo` es mensual, así que el año anterior se calcula con una condición explícita sobre el año y no con funciones de fecha. Se conservan los filtros de territorio, sexo, edad y educación.

```dax
Tasa Informalidad Anio Anterior =
VAR _anio = SELECTEDVALUE(Dim_Tiempo[Año])
RETURN
    IF(
        NOT ISBLANK(_anio),
        CALCULATE(
            [Tasa de Informalidad],
            REMOVEFILTERS(Dim_Tiempo),
            Dim_Tiempo[Año] = _anio - 1
        )
    )

Variacion Tasa Informalidad pp =
VAR _actual = [Tasa de Informalidad]
VAR _previa = [Tasa Informalidad Anio Anterior]
RETURN
    IF(NOT ISBLANK(_actual) && NOT ISBLANK(_previa), (_actual - _previa) * 100)

Muestra Acumulada =
VAR _anio = SELECTEDVALUE(Dim_Tiempo[Año])
RETURN
    IF(
        NOT ISBLANK(_anio),
        CALCULATE([Ocupados Muestrales], REMOVEFILTERS(Dim_Tiempo), Dim_Tiempo[Año] <= _anio)
    )
```

### 3.4 Fuente, aviso de comparabilidad y semáforo

| Medida | Qué devuelve |
|---|---|
| `Fuente Informalidad` | «Oficial (INEI)», «Reconstruido (estimación propia del equipo)» o «Mixta…» si el contexto abarca ambos periodos. Para títulos y tooltips |
| `Aviso Comparabilidad` | Texto de advertencia cuando el año y el anterior usan distinta fuente (hoy, 2024 frente a 2023). Vacío en los demás casos |
| `Semaforo Informalidad` | «Verde» si la tasa baja respecto al año anterior, «Rojo» si sube, «Sin cambio» si no varía. Vacío en 2021 |
| `Color Semaforo` | Código de color (verde `#2E7D32`, rojo `#C62828`, gris `#757575`) para formato condicional |

**Supuesto del equipo.** El criterio del semáforo (baja = verde, sube = rojo) lo definió el equipo. No es una meta oficial. Los colores son valores por defecto, ajustables al tema UNALM.

**Cuidado al interpretarlo.** La variación 2024 frente a 2023 es de +0,1 pp y compara una cifra oficial con una reconstruida. El semáforo la marca en rojo, pero una diferencia tan pequeña no es concluyente. En el informe se explica con el aviso de comparabilidad.

### 3.5 Ingresos (carpeta «Ingresos»)

**Variables.** Según el diccionario del INEI (2023):

- `I524A1`: ingreso total en la ocupación principal. Existe solo para dependientes (`P507` = 3, 4 o 6).
- `I530A`: ganancia neta del mes anterior en la ocupación principal. Existe solo para empleadores e independientes (`P507` = 1 o 2).
- Ambas son «imputado, deflactado, anualizado». Los familiares no remunerados y «otros» (`P507` = 5 o 7) no tienen ingreso en ninguna.
- `I513T`, que habíamos considerado, **no es ingreso**: son las horas trabajadas la semana pasada. No se usa.

Como ninguna persona tiene las dos variables a la vez, se combinan con `COALESCE` sin doble conteo.

```dax
Ingreso Promedio =
VAR _num =
    SUMX(
        Fact_Empleo,
        IF(
            Fact_Empleo[FLAG_RESIDENTE_HABITUAL] = 1
                && (NOT ISBLANK(Fact_Empleo[I524A1]) || NOT ISBLANK(Fact_Empleo[I530A])),
            Fact_Empleo[FAC500A] * COALESCE(Fact_Empleo[I524A1], Fact_Empleo[I530A])
        )
    )
VAR _den =
    SUMX(
        Fact_Empleo,
        IF(
            Fact_Empleo[FLAG_RESIDENTE_HABITUAL] = 1
                && (NOT ISBLANK(Fact_Empleo[I524A1]) || NOT ISBLANK(Fact_Empleo[I530A])),
            Fact_Empleo[FAC500A]
        )
    )
RETURN
    DIVIDE(_num, _den)
```

`Ingreso Promedio Informal` y `Ingreso Promedio Formal` aplican `FLAG_INFORMAL = 1` y `FLAG_FORMAL = 1` sobre esa medida. `Brecha Ingreso Formal Menos Informal` es la diferencia, e `Ingreso Informal como Porcentaje del Formal` es el cociente, que no depende de la unidad monetaria.

**Limitaciones que hay que declarar en el informe.**

1. `I524A1` es ingreso total y `I530A` es ganancia neta: no miden exactamente lo mismo.
2. Los familiares no remunerados son informales y no tienen ingreso, así que quedan fuera del promedio informal. Esto lo sube respecto a un cálculo que los contara como cero.
3. La unidad es la del INEI («anualizado»). Antes de publicar cifras en soles hay que confirmar en la metodología la base de precios de la deflactación.

### 3.6 Resultados de prueba

| Año | Tasa | Año anterior | Variación | Semáforo | Muestra acumulada | Fuente |
|---|---|---|---|---|---|---|
| 2021 | 76,85 % | — | — | — | 59 324 | Oficial |
| 2022 | 75,70 % | 76,85 % | −1,15 pp | Verde | 119 764 | Oficial |
| 2023 | 73,88 % | 75,70 % | −1,81 pp | Verde | 178 417 | Oficial |
| 2024 | 73,99 % | 73,88 % | +0,11 pp | Rojo (con aviso de cambio de fuente) | 236 101 | Reconstruido |
| 2025 | 73,38 % | 73,99 % | −0,61 pp | Verde | 293 015 | Reconstruido |

| Año | Ingreso promedio | Informal | Formal | Brecha (formal − informal) | Informal como % del formal |
|---|---|---|---|---|---|
| 2021 | 13 439 | 9 287 | 25 153 | 15 865 | 36,9 % |
| 2022 | 14 950 | 10 556 | 26 851 | 16 295 | 39,3 % |
| 2023 | 15 912 | 11 109 | 27 891 | 16 781 | 39,8 % |
| 2024 | 16 650 | 11 723 | 29 225 | 17 502 | 40,1 % |
| 2025 | 17 504 | 12 525 | 29 724 | 17 198 | 42,1 % |

Las medidas devuelven vacío cuando no hay un año único en el contexto, y no fallan en 2024 ni en 2025.

## 4. Verificación

### 4.1 Población ocupada ponderada de residentes habituales

Se comparó la medida `Poblacion Ocupada` con los reportes de calidad de datos:

| Año | Modelo | Reporte de calidad | Coincide |
|---|---|---|---|
| 2021 | 17 120 141 | 17 120 141 | Sí |
| 2022 | 17 756 366 | 17 756 366 | Sí |
| 2023 | 17 753 908 | 17 753 908 | Sí |
| 2024 | 17 928 562 | 17 928 562 | Sí |
| 2025 | 18 153 270 | 18 153 270 | Sí |

### 4.2 Unión de la informalidad reconstruida

- Filas de `Fact_Empleo` por año: 59 935, 61 181, 59 447, 58 579 y 57 716. Coinciden con las del CSV reconstruido.
- Filas sin clasificación de informalidad: 0 en los cinco años (`OCUPINF_FINAL` sin vacíos).
- `ID_REGISTRO`: 17 caracteres en todas las filas, sin duplicados.
- `FUENTE_INFORMALIDAD`: «Oficial» en 2021-2023 y «Reconstruido» en 2024-2025.

### 4.3 Tasa de informalidad del modelo (residentes habituales, ponderada)

| Año | Tasa de informalidad | Tasa de formalidad | Cobertura de clasificación | Muestra (n) | Fuente |
|---|---|---|---|---|---|
| 2021 | 76,85 % | 23,15 % | 100 % | 59 324 | Oficial |
| 2022 | 75,70 % | 24,30 % | 100 % | 60 440 | Oficial |
| 2023 | 73,88 % | 26,12 % | 100 % | 58 653 | Oficial |
| 2024 | 73,99 % | 26,01 % | 100 % | 57 684 | Reconstruido |
| 2025 | 73,38 % | 26,62 % | 100 % | 56 914 | Reconstruido |

### 4.4 Informales por 1 000 habitantes (nacional)

| Año | Población total proyectada | Población 14+ estimada | Informales por 1 000 hab. (total) | Informales por 1 000 hab. (14+) |
|---|---|---|---|---|
| 2021 | 33 035 304 | 25 470 834 | 398,2 | 516,5 |
| 2022 | 33 396 698 | 25 822 407 | 402,5 | 520,5 |
| 2023 | 33 725 844 | 26 130 227 | 388,9 | 502,0 |
| 2024 | 34 038 457 | 26 419 971 | 389,7 | 502,1 |
| 2025 | 34 350 244 | 26 717 319 | 387,8 | 498,6 |

Prueba por departamento (2025): la suma de los 25 departamentos reproduce el total nacional en ambas poblaciones (34 350 244 y 26 717 319). A nivel distrito, la población total se calcula y la de 14+ queda en blanco, como se diseñó.

**Nota para el informe.** Estas tasas se calculan solo con residentes habituales, igual que la población ocupada. Por eso difieren unas décimas de las del apartado 1.2, que consideran a todos los ocupados de la muestra (76,70 %, 75,66 %, 73,83 %, 74,10 % y 73,44 %). En el informe hay que usar un solo criterio y decir cuál es.

## 5. Seguridad: roles de acceso por fila (RLS)

### 5.1 Roles creados

| Rol | Permiso | Filtro | Quién lo usa |
|---|---|---|---|
| `Directivo_Nacional` | Lectura | Ninguno | Dirección nacional. Ve el país completo |
| `Analista_Regional` | Lectura | `Dim_Geografia[COD_DEPARTAMENTO] = "08"` y `Poblacion_Departamento[COD_DEPARTAMENTO] = "08"` | Analista de una dirección regional. En la demostración, Cusco |

**Cómo funciona el filtro.** `Dim_Geografia` filtra a `Fact_Empleo` y a `Poblacion_Distrital` por sus relaciones. `Poblacion_Departamento` no tiene relación con ella, así que lleva su propio filtro. Con eso, todas las medidas del modelo, incluidas las de población y las tasas por 1 000 habitantes, quedan limitadas al departamento del analista.

**Decisión de diseño.** El rol `Analista_Regional` queda fijo en Cusco (código 08) para la demostración. En producción habría que asignar el departamento a cada analista, por ejemplo con un rol por región o con una tabla de usuarios y departamentos. Esta tabla no se creó porque requiere los correos reales de los usuarios.

### 5.2 Prueba de los roles

La misma consulta se ejecutó con cada rol (equivalente a «Ver como» en Power BI Desktop):

| Indicador (2025) | `Directivo_Nacional` | `Analista_Regional` |
|---|---|---|
| Departamentos visibles | 25 | 1 (Cusco) |
| Filas de `Poblacion_Departamento` (2021-2025) | 125 | 5 |
| Ocupados de la muestra | 56 914 | 2 168 |
| Población ocupada ponderada | 18 153 270 | 789 654 |
| Tasa de informalidad | 73,38 % | 82,23 % |
| Población total proyectada | 34 350 244 | 1 406 165 |
| Población 14+ estimada | 26 717 319 | 1 061 643 |
| Informales por 1 000 hab. (14+) | 498,6 | 611,7 |

Los valores del `Analista_Regional` coinciden con los del filtro de Cusco aplicado sin rol (muestra 2 168, tasa 82,23 %, población 14+ 1 061 643). El `Directivo_Nacional` reproduce los totales nacionales verificados en la sección 4.

Capturas pendientes: «Ver como» con cada rol en Power BI Desktop, para el informe y para la demostración en vivo.

### 5.3 Límites que hay que declarar

1. Las pruebas de este apartado se hicieron en el modelo abierto. Los roles solo se aplican a usuarios reales cuando el modelo se publica en Power BI Service y se asignan miembros a cada rol. Quien tenga permiso de edición sobre el conjunto de datos no queda sujeto al filtro.
2. El filtro limita las cifras, pero las dimensiones sin filtro (sexo, edad, educación, sector, ocupación) siguen mostrando todas sus categorías. Solo cambian los valores.
3. La clasificación de datos, la anonimización de claves y la matriz de riesgos con la Ley 29733 están en las secciones 5.4 a 5.6.

### 5.4 Clasificación de los datos

Se usan tres niveles: **público** (indicadores agregados y clasificadores oficiales), **interno** (modelo, medidas y tablero del equipo) y **confidencial** (microdatos con claves de persona).

| Elemento | Nivel | Justificación |
|---|---|---|
| `Dim_Tiempo`, `Dim_Geografia`, `Dim_Sexo`, `Dim_Educacion`, `Dim_Grupo_Etario`, `Dim_Sector_CIIU`, `Dim_Ocupacion_CNO` | Público | Clasificadores oficiales del INEI, sin datos de personas |
| `Poblacion_Distrital`, `Poblacion_Departamento` | Público | Proyecciones oficiales del INEI, de carácter referencial |
| Medidas agregadas de 2021-2023 (tasas, población ocupada, ingresos promedio) | Público | Resultados agregados a partir de datos oficiales. Equivalentes a los que publica el INEI |
| Medidas de 2024-2025 y toda medida de informalidad reconstruida | Interno | Estimación propia del equipo. No es cifra oficial y no debe circular como tal |
| `Fact_Empleo[FUENTE_INFORMALIDAD]` | Interno | Etiqueta de trazabilidad del equipo |
| `Fact_Empleo[ID_REGISTRO]` | Confidencial | Contiene año, conglomerado, vivienda, hogar y código de persona de la ENAHO: identifica a una persona de la muestra |
| `Fact_Empleo[EDAD]`, `[I524A1]`, `[I530A]`, `[I513T]`, `[FAC500A]` | Confidencial | Valores individuales de cada persona encuestada |
| `Fact_Empleo[UBIGEO]`, `[DOMINIO]`, `[ESTRATO]` y las variables de ocupación `P507`…`P558D2_2` | Confidencial | Combinadas con edad e ingreso pueden permitir reidentificar a una persona en distritos pequeños |
| `Fact_Empleo`, tabla completa | Confidencial | Una fila por persona |
| `ocupinf_reconstruido.csv` | Confidencial | Contiene las claves de persona (conglomerado, vivienda, hogar, código de persona) |
| CSV crudos ENAHO (módulos 400 y 500) y `ENAHO_Empleo_2021_2025_Unificado.csv` | Confidencial | Microdatos con claves de persona. El INEI los publica de forma anónima, pero el equipo los trata como confidenciales por precaución |
| Parámetros y rutas (`pRootPath`, `pRutaOcupinf`, `pRutaDatosINEI`) | Interno | Pueden revelar nombres de usuario y estructura de carpetas |

### 5.5 Anonimización

**Qué se hizo.** Antes de este paso ninguna columna de `Fact_Empleo` estaba oculta, incluida `ID_REGISTRO`. Se ocultaron 41 de las 42 columnas de la tabla de hechos. La única visible es `FUENTE_INFORMALIDAD`. Todo análisis pasa por medidas agregadas y por las dimensiones, y las medidas siguen devolviendo los mismos valores (se repitió la prueba de población, tasa e ingreso).

**Qué se comprobó.** Se revisaron las 95 columnas del modelo (incluidas las tablas de fecha automáticas). Ninguna contiene nombres de personas, documentos de identidad, teléfonos, correos ni direcciones. Las únicas columnas con nombres son territoriales (departamento, provincia y distrito) y de clasificadores.

**Qué no resuelve.** Ocultar una columna la quita de la lista de campos, pero no impide leerla:

- Quien tenga permiso de compilación sobre el conjunto de datos publicado puede consultar columnas ocultas con DAX o con «Analizar en Excel».
- El archivo `.pbix` que se entrega contiene los microdatos. Quien lo abre en Power BI Desktop ve las columnas ocultas.

**Medidas adicionales recomendadas.**

1. Publicar el informe a lectores sin permiso de compilación ni de edición del conjunto de datos.
2. Evaluar quitar `ID_REGISTRO` del modelo publicado. Hoy se usa en la consulta de validación `Val_Fact_Empleo` (conteo de claves únicas), así que quitarla exige ajustar esa consulta. Se deja como decisión del equipo.
3. En el informe y la exposición mostrar solo agregados, nunca filas individuales.

### 5.6 Matriz de riesgos

| N.° | Amenaza | Impacto | Control |
|---|---|---|---|
| 1 | Reidentificación de una persona de la muestra al combinar ubigeo, edad e ingreso, sobre todo en distritos con pocas observaciones | Alto | Columnas individuales ocultas. Solo medidas agregadas. Mostrar el tamaño de muestra y marcar los distritos con muestra insuficiente. No publicar tablas a nivel de persona |
| 2 | Un analista regional ve datos de otros departamentos | Alto | Rol `Analista_Regional` con filtro en `Dim_Geografia` y `Poblacion_Departamento`, probado contra el rol nacional. Asignar miembros por departamento al publicar. Revisar los miembros cada vez que cambie el personal |
| 3 | Exposición de las claves de persona (`ID_REGISTRO`) mediante «Analizar en Excel» o una consulta DAX | Alto | Columna oculta. Permisos de compilación restringidos. Evaluar quitar la columna del modelo publicado |
| 4 | Pérdida o difusión del `.pbix`, de los CSV de microdatos o del ZIP de entrega (correo, memoria USB, nube pública) | Alto | Guardar los archivos en ubicaciones de acceso restringido. Entregar el ZIP solo por el canal indicado por el docente. No compartir los microdatos fuera del equipo |
| 5 | Los microdatos CSV (unos 1,3 GB) están versionados en el repositorio de GitHub del equipo | Alto | Verificar si el repositorio es público y si los archivos están en el remoto. Si es así, hacerlo privado y retirar los CSV del historial. Antes de cualquier subida, mantener los datos fuera del repositorio, como ya se hizo con `Datos_INEI` |
| 6 | Se presenta la informalidad de 2024-2025 como cifra oficial | Medio | Etiqueta `Fuente Informalidad` en títulos y tooltips. Medida `Aviso Comparabilidad` en 2024. Declararlo como estimación propia en el informe y en la exposición |
| 7 | Se interpreta una cifra distrital como representativa, cuando la ENAHO no lo es a ese nivel | Medio | Mostrar siempre `Ocupados Muestrales` junto a la tasa distrital. Advertencia visible en la página del mapa |
| 8 | Rutas locales con nombres de usuario en los parámetros del modelo, que se difunden con el archivo | Bajo | Parámetros de ruta documentados. Revisar y limpiar antes de la entrega |
| 9 | Una actualización con archivos de otra versión produce cifras inconsistentes | Medio | Consultas de validación `Val_*`. Verificar la población ocupada de residentes de los cinco años tras cada actualización (sección 4.1) |

### 5.7 Marco legal: Ley 29733

La Ley N.° 29733, Ley de Protección de Datos Personales, regula el tratamiento de datos que identifican o hacen identificable a una persona. Su reglamento vigente es el Decreto Supremo N.° 016-2024-JUS, publicado el 30 de noviembre de 2024, que derogó el reglamento de 2013 y, según las fuentes consultadas, rige desde fines de marzo de 2025. La fecha exacta de entrada en vigencia debe confirmarse en el texto oficial.

**Cómo se aplica al proyecto.**

- El INEI declara que publica sus bases de microdatos de forma anónima para resguardar el secreto estadístico y la confidencialidad, y que están disponibles para cualquier usuario. Los datos de este trabajo no contienen nombres ni documentos.
- Aun así, `ID_REGISTRO` y los demás campos individuales se tratan como confidenciales (sección 5.4), porque identifican a una persona dentro de la muestra y, combinados, podrían facilitar su reidentificación.
- El tablero publicado solo debe mostrar resultados agregados, y las cifras por distrito deben ir con su tamaño de muestra.
- Si el modelo llegara a usarse con datos propios del MTPE o de una DRTPE, el tratamiento de datos personales debe revisarse con el área legal de la institución. Esta bitácora no es una opinión legal.

**Referencias (APA).**

- Congreso de la República del Perú. (2011). *Ley N.° 29733, Ley de Protección de Datos Personales*.
- Ministerio de Justicia y Derechos Humanos. (2024). *Decreto Supremo N.° 016-2024-JUS que aprueba el Reglamento de la Ley N.° 29733, Ley de Protección de Datos Personales*. Autoridad Nacional de Protección de Datos Personales. https://www.gob.pe/institucion/anpd/normas-legales/6554453-16-2024-jus
- Instituto Nacional de Estadística e Informática. (2020). *Nota de prensa N.° 153-2020*. https://www.inei.gob.pe/media/MenuRecursivo/noticias/nota-de-prensa-no-153-2020-inei-002.pdf

Fecha de consulta de las fuentes web: 17/12/2026. La Ley 29733 se cita sin enlace ni fecha de publicación; hay que agregarlos desde el texto oficial antes de entregar el informe.

## 6. Diccionario de datos

Se generó el diccionario de datos propio del modelo en `05_Diccionario_de_datos.xlsx` (17/12/2026), a partir del modelo abierto y de los diccionarios de la ENAHO del INEI (2023).

**Contenido.**

| Hoja | Contenido |
|---|---|
| Léeme | Alcance, fuentes principales, niveles de clasificación y siete notas de limitaciones |
| Tablas | 11 tablas: tipo, granularidad, filas, origen, descripción y clasificación |
| Columnas | 80 columnas: tipo de dato, visibilidad, clave, descripción, valores, origen y clasificación |
| Medidas | 32 medidas: carpeta, formato, expresión DAX, descripción y dependencias |
| KPI | Los 5 KPI con medida, fórmula, meta o umbral, estado de la meta, fuente y pregunta de negocio |
| Relaciones | 8 relaciones de diseño, la relación automática de fechas y el vínculo lógico con `TREATAS` |
| Seguridad | Los dos roles y sus filtros |
| ETL | Parámetros, funciones y consultas de Power Query, por grupo |
| Valores | Códigos de las variables categóricas y de las dimensiones |

**Comprobaciones.** Los nombres de las 42 columnas de `Fact_Empleo` y de las medidas coinciden con el modelo, sin faltantes ni sobrantes. Ningún campo de descripción, origen o valores queda vacío. Las etiquetas de las variables ENAHO se tomaron del diccionario oficial del INEI (módulo 500, 2023).

**Hallazgos a considerar para el informe.**

1. **Factor de expansión.** Según el diccionario 2023, `FAC500A` se basa en las proyecciones del Censo de 2007. Las poblaciones de las tablas `Poblacion_*` son proyecciones 2018-2026, posteriores al Censo 2017. Las tasas por 1 000 habitantes combinan ambas bases y son referenciales.
2. **Número de filas.** `Fact_Empleo` tiene 296 858 filas. El plan de trabajo menciona 431 966 filas para la carga en Excel (paso 6.1); esa cifra no corresponde a este modelo y hay que corregirla.
3. **Archivo de referencia.** `Dim_Geografia` toma de `Dim_Geografia_Poblacion.csv` solo el ubigeo y los nombres. Las columnas de población de ese archivo no declaran fuente ni año y no se usan en el modelo.
4. **Conteo de medidas.** El modelo tiene 32 medidas: 8 básicas, 4 de población, 12 de tiempo, fuente, KPI e ingresos, 2 de pensiones (sección 7) y 6 de alerta de los KPI 3 a 5 (sección 9). En mensajes de trabajo anteriores aparece un conteo de 23 por error.

## 7. KPI y proyecto .pbip

### 7.1 Archivo de trabajo

Se guardó el modelo y el informe como proyecto de Power BI (`.pbip`) en `Entregables_pbip`, con una carpeta `.SemanticModel` (modelo en texto) y otra `.Report` (páginas y visuales). Se comprobó que contiene todos los cambios de este trabajo: las medidas, los dos roles, los tres parámetros de ruta, la relación de población y las 41 columnas ocultas de `Fact_Empleo`. El informe tiene una página con 9 visuales y el tema UNALM.

La carpeta incluye una caché de datos (`.SemanticModel\.pbi\cache.abf`) con los microdatos. No debe subirse a un repositorio ni incluirse en el ZIP de entrega sin decidirlo antes (sección 5.4, clasificación).

### 7.2 Medidas nuevas de pensiones

Las dos medidas se escribieron directamente en `Medidas.tmdl` del `.pbip`, con Power BI Desktop cerrado. **Quedan pendientes de probar al abrir el proyecto en Desktop.**

```dax
Informales sin Pension =
CALCULATE(
    [Empleo Informal],
    Fact_Empleo[P558A5] = "5"
)

Porcentaje Informales sin Pension =
DIVIDE(
    [Informales sin Pension],
    [Empleo Informal]
)
```

**Verificación previa con los datos crudos.** Antes de escribir la medida se calculó el indicador desde los CSV del módulo 500, con las mismas reglas del modelo (ocupados, residentes habituales, informalidad oficial 2021-2023 y reconstruida 2024-2025, ponderado por `FAC500A`):

- Todos los residentes ocupados responden a la pregunta de pensiones: en cada persona una de `P558A1` a `P558A5` tiene valor (100 % en los cinco años). `P558A5 = 5` marca a quien no está afiliado a ningún sistema.
- Entre los informales, el porcentaje sin afiliación fue 80,46 % (2021), 81,06 % (2022), 81,08 % (2023), 80,14 % (2024) y 82,22 % (2025).
- Entre los formales fue mucho menor: 13,98 %, 14,73 %, 13,13 %, 13,23 % y 13,74 %.

Estas cifras salen de los CSV, no del modelo. Hay que comprobar que la medida las reproduzca al abrir el proyecto.

### 7.3 Tabla de KPI

Las metas y umbrales son **supuestos del equipo**. No son metas oficiales del INEI ni del MTPE. El equipo definió los cinco umbrales para este trabajo y deben revisarse con el MTPE antes de usarlos en una decisión real. En el prototipo, los cinco KPI tienen color de alerta automático (sección 9).

| N.° | KPI | Medida | Fórmula | Meta o umbral | Estado de la meta | Fuente |
|---|---|---|---|---|---|---|
| 1 | Tasa de informalidad | `Tasa de Informalidad` | Empleo informal ÷ población ocupada clasificada | Verde si baja respecto al año anterior, rojo si sube | Definido por el equipo (supuesto) | ENAHO módulo 500. Oficial 2021-2023, reconstruida 2024-2025 |
| 2 | Variación anual de la tasa (pp) | `Variacion Tasa Informalidad pp` | (Tasa del año − tasa del año anterior) × 100 | 0 pp. Negativa = mejora | Definido por el equipo (supuesto) | ENAHO módulo 500 |
| 3 | Informales por 1 000 habitantes de 14 años o más | `Informales por 1000 Hab 14 Mas` | Empleo informal ÷ población de 14+ estimada × 1 000 | Alerta si el territorio supera el valor nacional del año | Definido por el equipo (supuesto) | ENAHO módulo 500 y proyecciones de población del INEI |
| 4 | Ingreso informal como % del formal | `Ingreso Informal como Porcentaje del Formal` | Ingreso promedio informal ÷ ingreso promedio formal | Alerta si baja respecto al año anterior | Definido por el equipo (supuesto) | ENAHO módulo 500, `I524A1` e `I530A` |
| 5 | % de informales sin afiliación a pensiones | `Porcentaje Informales sin Pension` | Informales con `P558A5 = 5` ÷ empleo informal | Alerta si sube respecto al año anterior | Definido por el equipo (supuesto) | ENAHO módulo 500, `P558A1` a `P558A5` |

**Límite del KPI 3.** La población de 14 años o más solo existe por departamento. En provincia y distrito se usa la medida con población total (`Informales por 1000 Hab`).

## 8. Páginas del tablero

Se agregaron dos páginas al informe del `.pbip`, con el mismo estilo que la página 1 (cabecera verde UNALM, fondo claro). Se escribieron como archivos del informe con Desktop cerrado, así que **hay que abrirlas en Desktop y revisar su aspecto**. No se creó ninguna medida nueva: solo se usan las 26 existentes.

**Página 2, Análisis territorial.**
- Segmentadores de año y sexo, sincronizados entre páginas.
- Matriz con profundización departamento → provincia → distrito, con tasa de informalidad, ocupados muestrales e informales por 1 000 hab.
- Barras de la tasa por departamento.
- Nota que avisa que la ENAHO no es representativa a nivel provincial ni distrital.

**Página 3, Detalle y alertas.**
- Segmentadores de año, sexo y departamento.
- Cuatro tarjetas: ingreso informal como % del formal, brecha de ingreso, % de informales sin pensión e informales por 1 000 hab. de 14 años o más.
- Tasa por grupo de edad, nivel educativo y sexo.
- Tabla de sectores con más empleo informal.
- Tabla de territorios en alerta: la variación en puntos porcentuales se pinta con el color del semáforo (rojo si la tasa sube).

**Pendiente.**
- El mapa del plan no se incluyó: necesita un visual de mapa configurado en Desktop. Por ahora la matriz con profundización cubre el análisis territorial.
- Los umbrales de alerta de los KPI 2 a 5 siguen siendo supuestos por confirmar. En esta versión solo la variación de la tasa tiene color de alerta.

### 8.1 Corrección de las páginas tras la primera revisión en Desktop

Al abrir el proyecto, las gráficas de tasa salieron vacías y dos tarjetas mostraron «--». La causa fue de diseño, no de datos: la medida `Poblacion Ocupada` solo devuelve valor con **un único año** seleccionado y 12 meses, y los segmentadores de las páginas nuevas estaban en «Todas». Las tarjetas de ingreso no dependen de esa condición y sí se veían.

Correcciones: el segmentador de año queda fijo en 2025 con selección única y sincronizado entre páginas; las gráficas de tendencia por año ignoran ese segmentador; se agregó formato de porcentaje, etiquetas de datos y un solo tono verde para las magnitudes, con rojo, verde y gris reservados para el semáforo. Se rehízo también la página 1 como resumen ejecutivo: seis tarjetas (tasa, variación, semáforo, empleo informal, población ocupada e informales sin pensión), dos tendencias, tasa por departamento, fuente de la clasificación y aviso de comparabilidad. Los archivos se validaron contra los esquemas oficiales de Microsoft; **falta revisarlos a ojo en Desktop**.

### 8.2 Rediseño de las tres páginas

Se rediseñaron las páginas con una estructura de panel de control moderno, tomando como referencia un diseño de ejemplo: panel blanco redondeado sobre fondo gris verdoso, barra lateral izquierda y tarjetas redondeadas. La barra lateral tiene el título, el menú de navegación entre las tres páginas (botones con enlace a página) y los tres filtros (año, sexo, departamento), sincronizados entre páginas. La primera tarjeta de cada página es verde sólido; la tarjeta de fuente de la clasificación va en verde oscuro. La página 1 incorpora un medidor con la tasa de informalidad. Los archivos pasan la validación contra los esquemas de Microsoft; **falta revisarlos en Desktop**.

### 8.3 Mapa del análisis territorial (cambio en el modelo)

Para ubicar los departamentos en el mapa se hizo un cambio mínimo en `Dim_Geografia`, aprobado por el equipo antes de aplicarlo: se agregó la columna calculada `Pais` con el valor «Perú» (categoría País) y se marcó `Departamento` como categoría Estado o provincia. Sin el país, el servicio de mapas puede confundir nombres como Loreto, Junín o Lima con lugares de otros países. No cambia ninguna medida ni cifra. Para revertirlo basta borrar la columna `Pais` y la categoría de `Departamento`. La página 2 pasó a tener la matriz con profundización y un mapa de áreas del Perú, pintado según la tasa de informalidad de cada departamento. **Falta comprobar en Desktop que el mapa ubique los 25 departamentos.**

## 9. Alertas automáticas de los KPI 3 a 5

Se agregaron seis medidas a la carpeta «KPI» de `Medidas`: una alerta y un color por cada KPI. Cada alerta devuelve «Alerta» o «Normal», y el color es rojo (`#C62828`) o verde (`#2E7D32`). Los umbrales son los definidos por el equipo (supuestos, no oficiales).

| KPI | Medida de alerta | Regla | Color |
|---|---|---|---|
| 3. Informales por 1 000 hab. (14+) | `Alerta Informales por 1000` | «Alerta» si el valor del territorio supera el valor nacional del mismo año | `Color Alerta Informales por 1000` |
| 4. Ingreso informal como % del formal | `Alerta Ingreso Relativo` | «Alerta» si baja respecto al año anterior | `Color Alerta Ingreso Relativo` |
| 5. Informales sin pensión | `Alerta Sin Pension` | «Alerta» si sube respecto al año anterior | `Color Alerta Sin Pension` |

```dax
Alerta Informales por 1000 =
VAR _t = [Informales por 1000 Hab 14 Mas]
VAR _nac = CALCULATE([Informales por 1000 Hab 14 Mas], REMOVEFILTERS(Dim_Geografia))
RETURN
    IF(ISBLANK(_t) || ISBLANK(_nac), BLANK(), IF(_t > _nac, "Alerta", "Normal"))
```

Las alertas de los KPI 4 y 5 comparan con el año anterior con la misma técnica de `Tasa Informalidad Anio Anterior` (`REMOVEFILTERS` sobre `Dim_Tiempo` y año igual a año menos uno). El color de la cifra de las tarjetas correspondientes (páginas 1 y 3) usa estas medidas.

**Limitación.** Con el rol `Analista_Regional`, el valor nacional de la alerta del KPI 3 queda limitado al departamento del rol, porque la seguridad por fila no se puede quitar con `REMOVEFILTERS`. En ese rol la alerta no es informativa. **Las seis medidas se escribieron en el archivo del modelo con Desktop cerrado y quedan pendientes de probar al abrir el proyecto.**
