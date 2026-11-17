# Dashboard de Power BI

El dashboard resume los proyectos que financió ProInnóvate: cuánto puso el Estado y cuánto las empresas, en qué departamentos y sectores se invirtió, qué presupuestos son atípicos y qué empresas aportaron más de lo que estimó el modelo. Usa las tablas que genera `PROINNOVATE_ML_Pipeline.py` en `Outputs/powerbi/`.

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
