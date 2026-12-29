"""
Fase 3: detección de presupuestos atípicos con Isolation Forest.

Marca los proyectos cuya combinación de montos, apalancamiento y duración se
aleja del patrón general o del de su concurso, y explica qué variable pesa más
en cada caso.
"""

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from sklearn.ensemble import IsolationForest

from src.configuracion import (
    CONTAMINACION_ANOMALIAS,
    MIN_PROYECTOS_CONCURSO,
    SEMILLA,
)
from src.graficos import (
    COLOR_FONDO,
    COLOR_SERIE_1,
    COLOR_SERIE_2,
    COLOR_TEXTO_SUAVE,
    crear_figura,
    titular,
)
from src.validacion import validar_columnas

COLUMNAS_ENTRADA = [
    "Concurso", "Monto_Estado", "Aporte_Privado_Total", "Monto_Total_Proyecto",
    "Porcentaje_Aporte_Estado", "Duracion_Meses",
]

# Variables del modelo y la explicación que se muestra cuando una de ellas es
# la que más se aleja de lo normal en un proyecto atípico. Los textos coinciden
# con los que el dashboard traduce en Proyectos[Motivo_Nombre].
VARIABLES_ANOMALIA = {
    "Log_Monto_Estado"               : "MONTO DEL ESTADO ATIPICO",
    "Desviacion_Aporte_Concurso"     : "APORTE PRIVADO ATIPICO",
    "Desviacion_Proporcion_Concurso" : "PROPORCION ESTADO/PRIVADO ATIPICA",
    "Duracion_Meses"                 : "DURACION ATIPICA",
    "Desviacion_Monto_Concurso"      : "MONTO ATIPICO PARA SU CONCURSO",
}

# Variables que se comparan con todos los proyectos. Las demás se miden como
# desviación respecto de su concurso.
VARIABLES_GLOBALES = ["Log_Monto_Estado", "Duracion_Meses"]

# Tope de los z-scores robustos
LIMITE_ZSCORE = 10.0

# Dispersión mínima dentro de un concurso para considerarla real. En escala
# logarítmica, 0.05 equivale a una variación de 5% en el monto; en la
# proporción que cubre el Estado, 0.01 es un punto porcentual.
ESCALA_MINIMA_LOG        = 0.05
ESCALA_MINIMA_PROPORCION = 0.01


def calcular_zscore_robusto(serie: pd.Series, escala_minima: float = 1e-6) -> pd.Series:
    """
    Calcula cuántas desviaciones se aleja cada valor de la mediana.

    Usa la mediana y la desviación absoluta mediana (MAD) en lugar de la media
    y la desviación estándar, porque estas últimas se inflan justo con los
    valores extremos que se quieren detectar.

    Args:
        serie: Valores numéricos.
        escala_minima: Dispersión por debajo de la cual la MAD no se usa.

    Returns:
        El z-score robusto de cada valor, acotado a ±LIMITE_ZSCORE. Si la
        serie no tiene dispersión, devuelve ceros.
    """
    mediana = serie.median()
    desviaciones = (serie - mediana).abs()

    # 1.4826 hace que la MAD sea comparable a la desviación estándar en datos normales
    escala = 1.4826 * desviaciones.median()

    if not escala > escala_minima:
        # Si más de la mitad de valores son iguales (concursos con subsidio fijo)
        # la MAD vale casi cero y cualquier diferencia daría z-scores enormes.
        # Se usa la desviación absoluta media, escalada para ser comparable.
        escala = 1.2533 * desviaciones.mean()

    if not escala > escala_minima:
        return pd.Series(0.0, index=serie.index)

    # El tope evita que un solo valor extremo domine la variable en el modelo
    return ((serie - mediana) / escala).clip(-LIMITE_ZSCORE, LIMITE_ZSCORE)


def calcular_desviacion_por_concurso(
    valores: pd.Series,
    concurso: pd.Series,
    escala_minima: float,
) -> pd.Series:
    """
    Mide cuánto se aleja cada proyecto del valor típico de su concurso.

    Cada concurso fija sus propios montos y su regla de contrapartida. Un
    proyecto de S/ 2 millones es normal en un concurso de innovación
    empresarial y atípico en uno de becas, y un aporte privado de cero es lo
    esperado en una beca, pero no en un concurso que exige contrapartida.
    Comparar contra el propio concurso detecta esos casos sin marcar como
    atípico a todo un concurso que sigue otra regla.

    Args:
        valores: Variable de cada proyecto que se compara.
        concurso: Concurso de cada proyecto.
        escala_minima: Dispersión por debajo de la cual las diferencias
            dentro de un concurso no se consideran reales.

    Returns:
        El z-score robusto de cada valor dentro de su concurso. Los concursos
        con menos de MIN_PROYECTOS_CONCURSO proyectos quedan en 0 porque no
        tienen una referencia confiable.
    """
    concurso = concurso.fillna("SIN CONCURSO")

    # Los proyectos sin el dato (sin ningún monto, por ejemplo) se dejan fuera
    # del cálculo y quedan en 0: un concurso donde a nadie se le puede calcular
    # la variable no tiene mediana de referencia
    con_dato = valores.notna()
    desviacion = (
        valores[con_dato]
        .groupby(concurso[con_dato])
        .transform(lambda grupo: calcular_zscore_robusto(grupo, escala_minima=escala_minima))
        .reindex(valores.index)
    )
    tamanio_concurso = concurso.map(concurso.value_counts())
    desviacion[tamanio_concurso < MIN_PROYECTOS_CONCURSO] = 0.0

    return desviacion.fillna(0.0)


def preparar_variables(df: pd.DataFrame) -> pd.DataFrame:
    """
    Construye la matriz de variables del Isolation Forest.

    Los montos se pasan a logaritmo porque van de miles a millones de soles:
    en escala lineal, los proyectos grandes serían "atípicos" solo por su
    tamaño. El monto del Estado y la duración se comparan con todos los
    proyectos; el monto total, el aporte privado y la proporción que cubre el
    Estado se comparan con los de su concurso, porque dependen de sus reglas.
    No se estandariza porque los árboles del Isolation Forest eligen cortes
    entre el mínimo y el máximo de cada variable, y un cambio de escala lineal
    no altera esos cortes.

    Args:
        df: Dataset con las métricas financieras.

    Returns:
        Una columna por variable de VARIABLES_ANOMALIA, sin valores faltantes.
    """
    concurso = df["Concurso"]

    variables = pd.DataFrame(index=df.index)
    variables["Log_Monto_Estado"] = np.log1p(df["Monto_Estado"])
    variables["Duracion_Meses"]   = df["Duracion_Meses"]
    variables["Desviacion_Monto_Concurso"] = calcular_desviacion_por_concurso(
        np.log1p(df["Monto_Total_Proyecto"]), concurso, ESCALA_MINIMA_LOG
    )
    variables["Desviacion_Aporte_Concurso"] = calcular_desviacion_por_concurso(
        np.log1p(df["Aporte_Privado_Total"]), concurso, ESCALA_MINIMA_LOG
    )
    variables["Desviacion_Proporcion_Concurso"] = calcular_desviacion_por_concurso(
        df["Porcentaje_Aporte_Estado"], concurso, ESCALA_MINIMA_PROPORCION
    )

    # Los faltantes (proyectos sin fechas) toman la mediana para que no se
    # marquen como atípicos solo por no tener el dato
    return variables.fillna(variables.median())


def explicar_anomalias(variables: pd.DataFrame, es_anomalia: pd.Series) -> pd.Series:
    """
    Indica, para cada proyecto atípico, la variable que más se aleja de lo
    normal.

    Las desviaciones por concurso ya son z-scores robustos, así que solo se
    estandarizan las variables globales y todas quedan en la misma escala.
    Volver a estandarizar las desviaciones las inflaría: casi todos los
    proyectos están cerca de la mediana de su concurso, la MAD de la
    desviación es pequeña y todos los atípicos llegarían al tope, con lo que
    el motivo dependería del orden de las columnas.

    Args:
        variables: Matriz de variables del modelo.
        es_anomalia: Máscara de los proyectos marcados como atípicos.

    Returns:
        El motivo de cada proyecto atípico; vacío en los proyectos normales.
    """
    zscores = variables.copy()
    for col in VARIABLES_GLOBALES:
        zscores[col] = calcular_zscore_robusto(variables[col])
    variable_dominante = zscores.abs().idxmax(axis=1)

    motivo = variable_dominante.map(VARIABLES_ANOMALIA)
    return motivo.where(es_anomalia, "")


def graficar_anomalias(df: pd.DataFrame) -> Figure:
    """
    Dibuja la dispersión entre el monto del Estado y el aporte privado, con
    los proyectos atípicos resaltados.

    Args:
        df: Dataset con la columna Es_Anomalia.

    Returns:
        La figura lista para guardar.
    """
    figura, ejes = crear_figura()
    normales = df[df["Es_Anomalia"] == 0]
    atipicos = df[df["Es_Anomalia"] == 1]

    ejes.scatter(
        normales["Monto_Estado"], normales["Aporte_Privado_Total"],
        s=10, alpha=0.35, color=COLOR_SERIE_1, linewidths=0,
        label=f"Normal ({len(normales):,})",
    )
    ejes.scatter(
        atipicos["Monto_Estado"], atipicos["Aporte_Privado_Total"],
        s=22, alpha=0.9, color=COLOR_SERIE_2, edgecolors=COLOR_FONDO, linewidths=0.6,
        label=f"Atípico ({len(atipicos):,})",
    )

    # symlog muestra los aportes en cero (escala lineal cerca del origen) y los
    # montos grandes en escala logarítmica
    ejes.set_xscale("symlog", linthresh=1e4)
    ejes.set_yscale("symlog", linthresh=1e4)
    ejes.set_xlabel("Monto del Estado (S/, escala logarítmica)", color=COLOR_TEXTO_SUAVE)
    ejes.set_ylabel("Aporte privado total (S/, escala logarítmica)", color=COLOR_TEXTO_SUAVE)
    ejes.legend(frameon=False, loc="upper left", labelcolor=COLOR_TEXTO_SUAVE)

    titular(
        ejes,
        "Presupuestos atípicos detectados con Isolation Forest",
        "Cada punto es un proyecto. Los atípicos combinan montos, apalancamiento o duración poco habituales.",
    )
    return figura


def ejecutar_deteccion_anomalias(df: pd.DataFrame) -> tuple[pd.DataFrame, Figure]:
    """
    Ejecuta la Fase 3 y marca los presupuestos atípicos.

    Args:
        df: Dataset con las métricas financieras.

    Returns:
        El dataset con Es_Anomalia (1 = atípico), Puntaje_Anomalia (mayor =
        más atípico), Desviacion_Monto_Concurso y Motivo_Anomalia, y la
        figura de dispersión.

    Raises:
        ErrorValidacionDatos: Si el dataset no trae las métricas financieras.
    """
    print("\nFASE 3: detección de presupuestos atípicos (Isolation Forest)")
    validar_columnas(df, COLUMNAS_ENTRADA, "Anomalías")

    variables = preparar_variables(df)

    modelo = IsolationForest(
        n_estimators=300,
        contamination=CONTAMINACION_ANOMALIAS,
        random_state=SEMILLA,
        n_jobs=-1,
    )
    prediccion = modelo.fit_predict(variables)   # -1 = atípico, 1 = normal

    df["Es_Anomalia"] = (prediccion == -1).astype(int)
    # decision_function es negativo en los atípicos; se invierte el signo para
    # que en el dashboard un puntaje mayor signifique "más atípico"
    df["Puntaje_Anomalia"] = (-modelo.decision_function(variables)).round(4)
    df["Desviacion_Monto_Concurso"] = variables["Desviacion_Monto_Concurso"].round(3)
    df["Motivo_Anomalia"] = explicar_anomalias(variables, df["Es_Anomalia"] == 1)

    n_anomalias = df["Es_Anomalia"].sum()
    print(f"   Proyectos atípicos: {n_anomalias:,} ({n_anomalias / len(df):.1%})")
    print("   Motivos principales:")
    for motivo, cantidad in df.loc[df["Es_Anomalia"] == 1, "Motivo_Anomalia"].value_counts().items():
        print(f"      {motivo:<36} {cantidad:>4}")

    return df, graficar_anomalias(df)
