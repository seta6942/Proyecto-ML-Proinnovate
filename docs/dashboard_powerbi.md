# Dashboard de Power BI

El dashboard resume los proyectos que financió ProInnóvate: cuánto puso el Estado y cuánto las empresas, en qué departamentos y sectores se invirtió, qué presupuestos son atípicos y qué empresas aportaron más de lo que estimó el modelo. Usa las tablas que genera `PROINNOVATE_ML_Pipeline.py` en `Outputs/powerbi/`.

## Páginas

Las cinco páginas tienen la misma cabecera: el navegador de páginas, el título con una línea de contexto y cuatro segmentadores (año, fondo, macrorregión y sector). Los segmentadores están sincronizados, así que una selección se mantiene al cambiar de página.

### Financiamiento

La columna de la izquierda reparte el costo total de los proyectos entre lo que puso el Estado (68.1%) y lo que pusieron las empresas (31.9%). Al centro, el monto de cada año se apila en monedas de S/ 10 millones, con el Estado abajo y las empresas arriba. Las barras de abajo muestran el monto del Estado y el aporte privado de cada fondo, de mayor a menor.

![Página de financiamiento](capturas/financiamiento.png)

### Descentralización

El mapa del Perú colorea cada departamento según su parte del monto del Estado. A la derecha están las dos cifras de la página: el 61.9% del dinero se quedó en Lima Metropolitana y Callao, y 19 de los 25 departamentos recibieron menos del 2% cada uno. Debajo, el monto por macrorregión y los diez departamentos con más monto fuera de Lima y Callao.

Las cifras usan dos definiciones de Lima. El 61.9% sale de `Proyectos[Ambito]`, que separa Lima Metropolitana y el Callao del resto del país. La barra "Lima y Callao" suma el departamento de Lima completo, con sus provincias, y el Callao.

![Página de descentralización](capturas/descentralizacion.png)

### Sectores tecnológicos

Compara los ocho sectores que formó K-Means con los títulos de los proyectos: el monto del Estado, el aporte privado por cada sol del Estado (la línea punteada es el promedio del programa), el número de proyectos y una matriz de sector por macrorregión, en millones de soles. Al pasar el cursor por las barras de monto aparecen los términos que definen cada sector.

![Página de sectores tecnológicos](capturas/sectores_tecnologicos.png)

### Presupuestos atípicos

Isolation Forest marcó 462 proyectos: son el 5.0% del total y reciben el 17.3% del monto del Estado. La página muestra esa comparación, el motivo de cada atípico y una tabla ordenada por puntaje, de más a menos atípico. Figurar en la tabla no prueba una irregularidad; indica un presupuesto que conviene revisar.

La captura de esta página no se publica porque la tabla muestra nombres de personas naturales.

### Capacidad de inversión

El 46.9% de los proyectos aportó más de lo que estimó XGBoost para su perfil; la página lo dibuja como cien monedas, una por cada 1% de los proyectos. Las barras comparan cada sector y cada macrorregión con el promedio del programa, en puntos porcentuales, y la última figura es la importancia de variables del modelo.

![Página de capacidad de inversión](capturas/capacidad_inversion.png)

## Cómo abrirlo

El dashboard es un proyecto de Power BI (PBIP). A diferencia de un `.pbix`, que es un archivo binario, el PBIP guarda el modelo y el reporte como archivos de texto, y Git muestra qué medida, relación o visual cambió en cada commit.

| Carpeta o archivo | Contenido |
| :--- | :--- |
| `Dashboard_ProInnovate.pbip` | Archivo que abre el proyecto en Power BI Desktop |
| `Dashboard_ProInnovate.SemanticModel/definition/` | Modelo en TMDL: un archivo por tabla en `tables/`, las relaciones y el parámetro `RutaSalidas` |
| `Dashboard_ProInnovate.Report/definition/` | Reporte en PBIR: un `page.json` por página y un `visual.json` por visual |
| `Dashboard_ProInnovate.Report/StaticResources/` | Tema, fondos de página e imagen de importancia de variables |

La caché con los datos (`.pbi/cache.abf`) y la configuración local (`.pbi/localSettings.json`) no se suben al repositorio. Para abrirlo en otro equipo:

1. Se ejecuta el pipeline para generar `Outputs/powerbi/`.
2. Se abre `dashboard/Dashboard_ProInnovate.pbip` en Power BI Desktop.
3. Si el repositorio está en otra ruta, se cambia `RutaSalidas` en **Transformar datos > Editar parámetros**.
4. Se pulsa **Inicio > Actualizar**.

Para compartir un solo archivo, se usa **Archivo > Guardar como** con el tipo `.pbix`.

## Modelo de datos

El modelo es un esquema estrella: una tabla de hechos con un proyecto por fila y tres dimensiones que la filtran.

| Tabla | Origen | Filas | Llave |
| :--- | :--- | ---: | :--- |
| `Proyectos` | `Outputs/powerbi/Proyectos.csv` | 9 235 | `Contrato` |
| `Dim_Region` | `Outputs/powerbi/Dim_Region.csv` | 26 | `Region` |
| `Dim_Sector` | `Outputs/powerbi/Dim_Sector.csv` | 11 | `Cluster_Innovacion` |
| `Calendario` | Tabla calculada en DAX | variable | `Fecha` |

| Desde (uno) | Hacia (muchos) | Dirección del filtro |
| :--- | :--- | :--- |
| `Dim_Region[Region]` | `Proyectos[Region]` | Única |
| `Dim_Sector[Cluster_Innovacion]` | `Proyectos[Cluster_Innovacion]` | Única |
| `Calendario[Fecha]` | `Proyectos[Fecha_Inicio]` | Única |

Los filtros van de la dimensión a la tabla de hechos. Con filtros bidireccionales, dos dimensiones que filtran la misma tabla generarían rutas ambiguas.

Power Query lee cada CSV en UTF-8 desde la carpeta del parámetro `RutaSalidas` y asigna los tipos con la cultura `"en-US"`, porque los CSV usan punto decimal y fechas `yyyy-mm-dd`; así la carga no depende de la configuración regional del equipo. `Ubigeo` se carga como texto para conservar los ceros a la izquierda. La detección automática de fechas está desactivada porque la tabla `Calendario` cumple esa función.

Los CSV traen los textos en mayúsculas y sin tildes. Para los rótulos, el modelo agrega columnas con el nombre bien escrito (`"SAN MARTIN"` pasa a `"San Martín"`): `Dim_Region[Departamento]`, `Dim_Region[Macrorregion_Nombre]`, `Dim_Sector[Sector_Nombre]` y `Proyectos[Motivo_Nombre]`. Cada una es un `SWITCH` sobre la columna original, así que los CSV no cambian.

```dax
Calendario =
VAR FechaMinima = DATE ( YEAR ( MIN ( Proyectos[Fecha_Inicio] ) ), 1, 1 )
VAR FechaMaxima = DATE ( YEAR ( MAX ( Proyectos[Fecha_Inicio] ) ), 12, 31 )
RETURN
    ADDCOLUMNS (
        SELECTCOLUMNS ( CALENDAR ( FechaMinima, FechaMaxima ), "Fecha", [Date] ),
        "Anio", YEAR ( [Fecha] ),
        "Mes_Num", MONTH ( [Fecha] ),
        "Mes", FORMAT ( [Fecha], "mmm" ),
        "Trimestre", "T" & QUARTER ( [Fecha] ),
        "Anio_Mes", FORMAT ( [Fecha], "yyyy-mm" )
    )
```

Los 42 proyectos sin `Fecha_Inicio` entran en los totales, pero no en los visuales que filtran por año del calendario. Para contar todos los proyectos por año se usa `Proyectos[Anio_Proyecto]`, el año del concurso.

## Medidas DAX

Las medidas están en la tabla `_Medidas`, agrupadas en carpetas por tema: montos, apalancamiento, descentralización, evolución en el tiempo, atípicos, capacidad de inversión, gráficos e imágenes. Estas son las que sostienen las cifras del reporte.

El apalancamiento se calcula como cociente de sumas. Un promedio de los ratios de cada proyecto daría el mismo peso a un proyecto de S/ 15 mil que a uno de S/ 15 millones.

```dax
Monto Estado = SUM ( Proyectos[Monto_Estado] )

Aporte Privado = SUM ( Proyectos[Aporte_Privado_Total] )

Ratio Apalancamiento Privado = DIVIDE ( [Aporte Privado], [Monto Estado] )

Aporte Monetario = SUM ( Proyectos[Aporte_Empresa] )

Ratio Apalancamiento Monetario = DIVIDE ( [Aporte Monetario], [Monto Estado] )
```

El índice de Herfindahl-Hirschman (HHI) es la suma de los cuadrados de la participación de cada región. Vale 1 si todo el dinero va a una sola región y 0.04 si se reparte por igual entre las 25 (24 departamentos y el Callao).

```dax
Monto Estado Regiones = CALCULATE ( [Monto Estado], Proyectos[Ambito] = "REGIONES" )

% Fondos Fuera de Lima =
DIVIDE (
    [Monto Estado Regiones],
    CALCULATE ( [Monto Estado], Proyectos[Ambito] <> "NO DETERMINADO" )
)

Índice Concentración HHI =
SUMX (
    VALUES ( Dim_Region[Region] ),
    VAR Participacion =
        DIVIDE ( [Monto Estado], CALCULATE ( [Monto Estado], ALL ( Dim_Region ) ) )
    RETURN
        Participacion * Participacion
)
```

En capacidad de inversión, `Aporte_Privado_Estimado` es la predicción fuera de muestra de cada proyecto. El modelo estima la mediana, así que la suma de estimados queda por debajo de la suma real; por eso el reporte cuenta proyectos sobre lo esperado en lugar de sumar la brecha. Las barras divergentes restan el valor del programa completo: `ALLSELECTED ()` quita el filtro de la barra y conserva el de los segmentadores.

```dax
Proyectos con Estimación =
CALCULATE ( [Proyectos], NOT ISBLANK ( Proyectos[Aporte_Privado_Estimado] ) )

% Sobre lo Esperado =
DIVIDE (
    CALCULATE ( [Proyectos], Proyectos[Brecha_Aporte_Privado] > 0 ),
    [Proyectos con Estimación]
)

Desvío Sobre lo Esperado =
( [% Sobre lo Esperado] - CALCULATE ( [% Sobre lo Esperado], ALLSELECTED () ) ) * 100
```

Las figuras principales de cada página (la columna, las pilas de monedas, el mapa, las cifras de descentralización, las barras de atípicos y las cien monedas) también son medidas: devuelven una imagen SVG y se muestran en un visual de imagen, así que cambian con los segmentadores como cualquier gráfico. Cada una tiene un texto alternativo con las mismas cifras para los lectores de pantalla.

El mapa usa los límites departamentales del INEI (2007), publicados en GeoJSON en el repositorio [juaneladio/peru-geojson](https://github.com/juaneladio/peru-geojson). El tono sigue la raíz cuadrada del monto de cada departamento: con una escala lineal, Lima (60.6%) dejaría a casi todos los demás en el tono más claro. No depende de Azure Maps ni de una conexión a internet.

## Colores

| Color | Hex | Uso |
| :--- | :--- | :--- |
| Carmín | `#9C1C3A` | Montos del Estado |
| Añil | `#4A5BA8` | Aporte de las empresas y grupos sobre lo esperado |
| Ocre | `#B07A18` | Presupuestos atípicos |
| Gris | `#8C8790` | Grupos de referencia y barras bajo lo esperado |
| Gris oscuro | `#6B6570` | Conteos de proyectos |

Cada color está fijado al grupo en el visual, así que no cambia con los filtros. Carmín, añil y ocre se distinguen entre sí con los tres tipos de daltonismo. El texto usa la familia Sitka, que viene con Windows. El tema `TemaProInnovate.json` guarda la paleta, las fuentes y el estilo de tablas, segmentadores y ejes.

## Valores de control

Sin filtros, las medidas deben dar los mismos valores que el pipeline. Si alguno no coincide, lo más probable es un tipo de dato o una relación mal configurada.

| Medida | Valor esperado |
| :--- | ---: |
| `Proyectos` | 9 235 |
| `Monto Estado` | S/ 1 346 420 345 |
| `Aporte Privado` | S/ 629 729 036 |
| `Ratio Apalancamiento Privado` | 0.47 |
| `Ratio Apalancamiento Monetario` | 0.18 |
| `% Aporte Estado` | 68.1% |
| `% Aporte Privado` | 31.9% |
| `% Fondos Fuera de Lima` | 38.1% |
| `Índice Concentración HHI` | 0.379 |
| `Proyectos Atípicos` | 462 |
| `% Proyectos Atípicos` | 5.0% |
| `% Monto en Atípicos` | 17.3% |
| `% Sobre lo Esperado` | 46.9% |
| `Brecha Mediana` | S/ 0 |

`Brecha Mediana` vale cero porque 4 322 proyectos aportaron más de lo estimado, 4 472 menos y 428 lo mismo: el modelo no sobrestima ni subestima de forma sistemática. Los valores corresponden a los cortes de `Data/` al 7 de julio de 2026.
