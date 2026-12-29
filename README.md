# NLP y clustering de proyectos de innovación en el Perú

Analizo los proyectos de innovación que financió ProInnóvate (Perú). Construí un pipeline que une los cortes históricos publicados en la Plataforma Nacional de Datos Abiertos, mide cuánto capital privado atrae cada sol del Estado, agrupa los proyectos por sector tecnológico según sus títulos, detecta presupuestos atípicos y estima cuánto se espera que aporte cada empresa según el perfil de su proyecto. Los resultados se exploran en un dashboard de Power BI.

## Resultados

Cortes de `Data/` al 7 de julio de 2026.

| Indicador | Valor |
| :--- | ---: |
| Proyectos únicos | 9 235 |
| Inversión del Estado | S/ 1 346 millones |
| Aporte privado (monetario y no monetario) | S/ 630 millones |
| Ratio de apalancamiento privado | 0.47 |
| Ratio de apalancamiento solo en efectivo | 0.18 |
| Fondos fuera de Lima Metropolitana y Callao | 38.1% |
| Índice de concentración regional (HHI) | 0.379 |
| Proyectos marcados como atípicos (el modelo marca el 5%) | 462 |

Por cada sol que pone el Estado, las empresas aportan 47 céntimos, de los cuales 18 son dinero en efectivo y el resto aportes valorizados (horas, equipos, infraestructura). El departamento de Lima concentra el 60.6% de los fondos; la macrorregión sur (12.7%) y la norte (11.3%) le siguen.

| Sector tecnológico | Proyectos | Monto Estado (S/ millones) | Ratio de apalancamiento |
| :--- | ---: | ---: | ---: |
| Multisectorial | 2 826 | 529.0 | 0.45 |
| Certificación y calidad | 1 993 | 90.2 | 0.54 |
| Manufactura y procesos | 1 736 | 406.9 | 0.47 |
| Transformación digital | 1 416 | 139.4 | 0.42 |
| Marketing y gestión comercial | 585 | 44.8 | 0.47 |
| Prototipado y validación | 331 | 106.3 | 0.56 |
| Transferencia y formación | 272 | 24.7 | 0.54 |
| Sin clasificar | 76 | 5.2 | 0.45 |

## Estructura del repositorio

```text
Proyecto ML Proinnovate/
├── Data/                          Cortes históricos en CSV (también admite .xlsx)
├── Outputs/                       Salidas que genera el pipeline
│   └── powerbi/                   Tablas del modelo estrella para el dashboard
├── dashboard/                     Proyecto de Power BI (PBIP)
│   ├── Dashboard_ProInnovate.pbip
│   ├── Dashboard_ProInnovate.SemanticModel/   Modelo en TMDL: tablas, relaciones y medidas DAX
│   └── Dashboard_ProInnovate.Report/          Reporte en PBIR: páginas, visuales y tema
├── docs/
│   ├── dashboard_powerbi.md       Modelo de datos, medidas DAX y páginas del dashboard
│   └── capturas/                  Capturas de las páginas del dashboard
├── src/
│   ├── configuracion.py           Rutas, mapeos y parámetros de todas las fases
│   ├── extraccion.py              Fase 1a: lectura de CSV y Excel, homologación y registro de lectura
│   ├── transformacion.py          Fase 1b: fechas, montos en soles, textos y deduplicación por contrato
│   ├── limpieza.py                Funciones de limpieza de textos, montos y fechas
│   ├── validacion.py              Validaciones de esquema, llaves e integridad referencial
│   ├── metricas.py                Apalancamiento privado y descentralización
│   ├── nlp_clustering.py          Fase 2: TF-IDF, SVD y K-Means sobre los títulos
│   ├── anomalias.py               Fase 3: Isolation Forest
│   ├── modelo_inversion.py        Fase 4: XGBoost
│   ├── powerbi.py                 Fase 5: tablas del modelo estrella
│   ├── graficos.py                Estilo común de los gráficos
│   └── almacenamiento.py          Escritura de tablas y figuras
├── PROINNOVATE_ML_Pipeline.py     Orquesta las fases y guarda sus salidas
└── requirements.txt
```

Separé el código en módulos que siguen el orden del pipeline. Cada fase recibe un DataFrame, revisa que tenga las columnas que necesita y devuelve sus resultados sin escribir en disco. Solo el orquestador guarda archivos, así puedo probar cada fase por separado y todas las salidas quedan con la misma codificación.

## Ejecución

Requiere Python 3.10 o superior.

```bash
pip install -r requirements.txt
python PROINNOVATE_ML_Pipeline.py
```

Las rutas se resuelven desde la raíz del repositorio, así que el script funciona desde cualquier carpeta. La primera ejecución descarga las stopwords de NLTK; sin conexión, el clustering usa solo la lista propia de `configuracion.py`. Todos los modelos usan la semilla fija `SEMILLA = 42`, por lo que dos ejecuciones sobre los mismos datos dan salidas idénticas. La ejecución completa toma entre 10 y 20 segundos.

Si un archivo no se puede leer, el pipeline anota el error en `registro_lectura.csv` y sigue con los demás cortes. Si falta una columna obligatoria o hay una llave repetida, se detiene con un mensaje que indica la etapa afectada.

| Salida | Contenido |
| :--- | :--- |
| `registro_lectura.csv` | Estado de cada archivo: filas leídas y esperadas, columnas sin mapeo y errores |
| `dataset_consolidado_limpio.csv` | Resultado del ETL: un registro por contrato |
| `dataset_final_enriquecido.csv` | Dataset con métricas, clústeres, anomalías y estimaciones |
| `resumen_regional.csv` | Proyectos, montos y apalancamiento por región |
| `evaluacion_clusters.csv` | Silhouette e inercia para cada k evaluado |
| `resumen_clusters.csv` | Términos, sector y montos de cada clúster |
| `anomalias_scatter.png` | Dispersión de montos con los proyectos atípicos resaltados |
| `metricas_modelo_inversion.csv` | Error del modelo XGBoost y de la línea base |
| `importancia_variables_xgboost.png` | Variables que más explican el aporte privado |
| `powerbi/` | `Proyectos.csv`, `Dim_Region.csv` y `Dim_Sector.csv` |

## Fases del pipeline

### Fase 1: ETL multi-archivo

`Data/` contiene siete archivos: el consolidado `Dataset 06` (corte del 5 de enero de 2026) y seis cortes de proyectos en ejecución entre julio de 2023 y julio de 2026. Juntos suman 16 501 filas, que se reducen a 9 235 contratos únicos después de resolver estos problemas:

| Problema | Cómo lo resolví |
| :--- | :--- |
| Títulos con comillas escapadas (`\"`) que el lector descartaba sin aviso (5 contratos de 2008 a 2010) | Los leo con el motor C de pandas y `escapechar`. Un conteo independiente de registros avisa si se pierde alguna fila |
| 1 509 filas de FINCYT y BID 4 registradas en dólares | Las convertí a soles con el tipo de cambio bancario venta promedio del año del concurso (BCRP, serie PM05242PA). Es un promedio anual, no el tipo de cambio de cada desembolso, y los concursos de 2026 usan el de 2025, el último publicado. La moneda original y el tipo de cambio quedan en el dataset |
| Un mismo contrato aparece en hasta seis cortes | Conservo la fila completa del corte más reciente con `drop_duplicates` |
| Una empresa puede tener varios contratos (1 109 empresas tienen más de uno) y 37 contratos cambian el nombre de la empresa entre cortes por abreviaturas, orden de nombres o cambio de razón social | Uso el contrato como llave de deduplicación, porque deduplicar por empresa borraría proyectos distintos |
| `FONDO` se interpretaba como sector económico | La renombré a `Fondo` (el programa que financia: FINCYT, FIDECOM, BID 4...). El sector tecnológico sale de la Fase 2 |
| Región vacía o marcada como `N/D` en 743 filas | Las agrupé en `NO DETERMINADO` para que el dashboard las muestre juntas |
| Fechas numéricas en formatos `YYYYMMDD` y `DDMMYYYY`, y montos con separadores de miles o coma decimal | `convertir_fecha` lleva las fechas a `datetime`, con las que calculo la duración en meses, y `limpiar_monto` interpreta `1,234.56`, `1.234,56` y `1.234.567` |

### Métricas financieras y territoriales

- Ratio de apalancamiento privado: aporte privado total (monetario más no monetario) entre el monto del Estado. Un ratio de 0.5 indica que la empresa pone S/ 0.50 por cada S/ 1.00 del subsidio. Calculo los ratios de cada región, sector o del total como un cociente de sumas, para que un proyecto pequeño no pese lo mismo que uno grande.
- Ratio de apalancamiento monetario: el mismo cociente, solo con el aporte en efectivo, porque el no monetario lo valoriza la propia empresa.
- Ámbito: la provincia de Lima y el Callao forman Lima Metropolitana; el resto del país, incluidas las demás provincias del departamento de Lima, cuenta como regiones.
- Macrorregión: Lima y Callao, norte, centro, sur y oriente.

### Fase 2: NLP y clustering

Normalizo los títulos, filtro stopwords (las de NLTK sin tildes más términos genéricos como "proyecto" o "fortalecimiento") y los vectorizo con TF-IDF de unigramas y bigramas. TruncatedSVD reduce la matriz a 100 componentes y K-Means agrupa los vectores normalizados, lo que equivale a usar similitud coseno.

Evalué k = 6, 8, 10, 12 y 14, con el silhouette calculado sobre una muestra de 5 000 de los 9 159 títulos porque su costo crece con el cuadrado del número de títulos. Los títulos son textos cortos y el silhouette es bajo en todos los casos (0.07 a 0.14). Elegí k = 10 porque es un máximo local (0.109, frente a 0.090 con k = 8 y 0.102 con k = 12) y separa temas que con k = 8 quedaban mezclados, como la certificación HACCP, el marketing digital y la validación de prototipos. Descarté k = 14 aunque su silhouette es mayor (0.136): deja el 40% de los títulos como multisectorial, junta HACCP con manufactura y pierde el grupo de prototipado y validación.

Cada clúster recibe el sector cuyos términos de referencia (`SECTORES_TECNOLOGICOS`) pesan más en su centroide. Lo nombro por su contenido porque K-Means puede cambiar la numeración al agregar cortes. Si ningún sector reúne el 35% del puntaje, el clúster se marca como multisectorial; ese grupo tiene el 31% de los proyectos y reúne títulos genéricos o que solo contienen el nombre de la empresa.

### Fase 3: presupuestos atípicos

Isolation Forest (300 árboles, 5% de contaminación) evalúa cinco variables por proyecto. El monto del Estado (en logaritmo) y la duración los comparo con todos los proyectos; el monto total, el aporte privado y la proporción que cubre el Estado, con la mediana de su concurso. Cada concurso fija sus propios montos y su contrapartida: un proyecto de S/ 2 millones puede ser normal en un concurso y atípico en otro, y en la mayoría de las becas, los bootcamps de código y el Concurso Nacional de Fotografía no hay contrapartida. Al comparar contra todo el dataset, las becas ocupaban 202 de los 462 atípicos; dentro de su concurso quedan 16.

A cada atípico le asigno un motivo: la variable que más se aleja de lo normal, medida como z-score robusto (mediana y MAD).

### Fase 4: capacidad de inversión con XGBoost

El modelo estima el aporte privado de cada proyecto a partir del subsidio, el concurso, el fondo, la región y su macrorregión, la moneda original, el sector tecnológico, el año y la duración. Como objetivo uso el logaritmo del ratio de apalancamiento, con el error absoluto como pérdida. El concurso (171 valores) entra con `TargetEncoder`, que usa validación cruzada interna para no filtrar el objetivo. Dejé fuera el monto total, los ratios y las columnas de anomalías porque se calculan con el aporte privado.

Lo evalué con validación cruzada de 5 pliegues y lo comparé con una línea base que multiplica el subsidio por el ratio mediano de su concurso.

| Modelo | MAE (S/) | Mediana del error (S/) | RMSE (S/) | R² | R² (log) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| XGBoost | 22 036 | 435 | 123 103 | 0.496 | 0.936 |
| Línea base por concurso | 22 483 | 268 | 135 986 | 0.385 | 0.848 |

XGBoost mejora el MAE, el RMSE y ambos R². La línea base tiene menor mediana del error porque muchos concursos fijan un porcentaje de contrapartida y la regla acierta exactamente en esos casos; el modelo gana en los proyectos que se apartan de la regla.

La columna `Brecha_Aporte_Privado` (aporte real menos estimado, fuera de muestra) indica qué empresas invierten más o menos de lo esperado para su perfil. La brecha se lee proyecto por proyecto: el modelo estima la mediana del aporte esperado, así que la suma de estimados queda por debajo de la suma real.

### Fase 5: dashboard de Power BI

El pipeline exporta un modelo estrella a `Outputs/powerbi/`, y el dashboard está en `dashboard/` como proyecto de Power BI (PBIP). Elegí ese formato porque guarda el modelo (TMDL) y el reporte (PBIR) como texto, así Git muestra qué medida o visual cambió en cada commit.

El reporte tiene cinco páginas: financiamiento, descentralización, sectores tecnológicos, presupuestos atípicos y capacidad de inversión. La primera reparte el costo entre el Estado y las empresas y apila el monto de cada año en monedas de S/ 10 millones. La de descentralización tiene un mapa del Perú con los límites departamentales del INEI, coloreado según la parte del monto que recibió cada departamento. En todo el reporte usé el carmín para el dinero del Estado y el añil para el de las empresas.

![Página de financiamiento del dashboard](docs/capturas/financiamiento.png)

![Página de descentralización con el mapa del Perú](docs/capturas/descentralizacion.png)

Para abrirlo se ejecuta primero el pipeline, se abre `dashboard/Dashboard_ProInnovate.pbip` en Power BI Desktop y se pulsa **Actualizar**. Si el proyecto está en otra carpeta, se cambia el parámetro `RutaSalidas` en **Transformar datos > Editar parámetros**. Las páginas, el modelo, las medidas DAX y los valores de control se describen en [docs/dashboard_powerbi.md](docs/dashboard_powerbi.md).

## Criterios técnicos y metodología

### Análisis exploratorio y homologación de esquemas

Los cortes históricos vienen de distintas publicaciones y el nombre de una misma columna puede cambiar de un año a otro (el conocido schema drift). El diccionario `MAPEO_COLUMNAS` lleva cada variante al nombre canónico del pipeline, por ejemplo `NOMBRE_SOLICITANTE`, `RAZON_SOCIAL` o `EMPRESA` a `Empresa`, y `CONTRATO` o `CODIGO` a `Contrato`. Para armarlo evité asumir nombres a ciegas e hice un análisis exploratorio previo: revisé muestras cruzadas con `df.sample()` y los diccionarios oficiales de la Plataforma Nacional de Datos Abiertos, que confirman, por ejemplo, que `MONTO_RNR` (recursos no reembolsables) es el aporte del Estado.

En los siete archivos que hoy tiene `Data/` la cabecera coincide (17 columnas), pero conservé las variantes en el diccionario para integrar sin cambiar el código los cortes publicados con otra nomenclatura. Cada columna que el mapeo no reconoce queda en `registro_lectura.csv`, y `validar_columnas` detiene el proceso si falta una columna obligatoria.

Leo todas las columnas como texto y las convierto después de forma explícita (montos, fechas, año). Así pandas no infiere tipos distintos en cada archivo y el UBIGEO conserva sus ceros a la izquierda.

### Selección de variables y alcance

En los modelos solo uso variables que describen el subsidio: quién recibe los fondos, para qué, dónde, cuánto y cuándo. El ETL descarta las columnas fuera del esquema que tengan más de 90% de nulos o un único valor, porque no ayudan a predecir; en los cortes actuales no hay ninguna. Las columnas del esquema las conservo siempre, porque las usan las fases siguientes. Sumé los tres campos de montos en `Monto_Total_Proyecto` para analizar el costo completo de cada proyecto, y los conservé por separado porque cada uno responde una pregunta distinta (aporte público, aporte en efectivo y aporte valorizado).
