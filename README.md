# An-lisis-automotriz-T-MEC-y-Mercosur (2015–2025)

Repositorio de reproducibilidad, microdatos y anexos visuales del estudio sobre localización industrial, economías de escala, comercio intraindustrial y atracción de inversión extranjera directa (IED).

## Estructura del Repositorio
* **`/Datos`**: Microdatos descargados de **UN Comtrade** (Capítulo 87 del Sistema Armonizado y comercio total agregado) y **World Development Indicators (Banco Mundial)** para los 8 países miembros (`USA`, `CAN`, `MEX`, `BRA`, `ARG`, `URY`, `PRY`, `BOL`).
* **`/Scripts`**: Scripts en Python (`pandas`, `matplotlib`) utilizados para la limpieza de datos, cálculo de indicadores estructurales y generación automatizada de gráficos a 300 DPI.
* **`/Resultados_Excel`**: Libros de trabajo con las series anuales y promedios completos de todos los índices calculados:
  * `Resultados_TMEC_vs_Mercosur.xlsx`: Índice de Herfindahl-Hirschman Normalizado (HHI), Margen Extensivo, Índice de Grubel-Lloyd, Saldo Comercial Relativo (SCR), Ventaja Comparativa Revelada (VCR de Balassa) y Contenido Regional.
  * `Resultados_Inversion_Localizacion_y_Ganadores.xlsx`: Índice de Desempeño de Atracción de IED (IDI), Densidad del Clúster Exportador Automotriz (% del PIB) y clasificación distributiva (ganadores y perdedores netos).
* **`/Gráficas`**: Visualizaciones comparativas y trayectorias anuales (2015–2025) empleadas en el informe ejecutivo y anexos.
