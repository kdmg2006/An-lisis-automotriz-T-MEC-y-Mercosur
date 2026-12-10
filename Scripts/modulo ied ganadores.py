import os
import csv
import traceback
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

try:
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
except NameError:
    pass

try:
    archivo_wdi = 'wdi_ied_pib.csv'
    archivo_excel = 'Resultados_TMEC_vs_Mercosur.xlsx'

    # 1. LECTOR ROBUSTO PARA WDI
    filas_limpias = []
    with open(archivo_wdi, mode='r', encoding='utf-8-sig') as f:
        for linea in f:
            linea = linea.strip()
            if not linea:
                continue
            if linea.startswith('"') and linea.endswith('"') and linea.count('""') > 0:
                linea = linea[1:-1].replace('""', '"')
            lector = csv.reader([linea], delimiter=',')
            partes = next(lector)
            if len(partes) > 4:
                filas_limpias.append([p.strip() for p in partes])

    encabezados = filas_limpias[0]
    df_wdi_raw = pd.DataFrame(filas_limpias[1:], columns=encabezados)

    cols_anio = [c for c in df_wdi_raw.columns if any(str(y) in str(c) for y in range(2015, 2026))]
    col_pais = [c for c in df_wdi_raw.columns if 'Country Code' in c][0]
    col_serie = [c for c in df_wdi_raw.columns if 'Series Code' in c][0]

    df_wdi_raw = df_wdi_raw[df_wdi_raw[col_serie].isin(['BX.KLT.DINV.CD.WD', 'NY.GDP.MKTP.CD'])].copy()

    df_wdi_largo = df_wdi_raw.melt(
        id_vars=[col_pais, col_serie],
        value_vars=cols_anio,
        var_name='Anio_Raw',
        value_name='Valor'
    )

    df_wdi_largo['refYear'] = df_wdi_largo['Anio_Raw'].astype(str).str.extract(r'(\d{4})').astype(int)
    df_wdi_largo['Valor'] = pd.to_numeric(
        df_wdi_largo['Valor'].astype(str).str.strip().replace({'..': '', 'nan': '', 'None': ''}),
        errors='coerce'
    )
    df_wdi_largo.rename(columns={col_pais: 'reporterISO'}, inplace=True)

    piv_wdi = df_wdi_largo.pivot_table(
        index=['reporterISO', 'refYear'],
        columns=col_serie,
        values='Valor',
        aggfunc='first'
    ).reset_index()

    piv_wdi.rename(columns={
        'BX.KLT.DINV.CD.WD': 'IED_Neta_USD',
        'NY.GDP.MKTP.CD': 'PIB_USD'
    }, inplace=True)

    clasificacion = {
        'USA': ('T-MEC', 'Centro'),
        'CAN': ('T-MEC', 'Centro'),
        'MEX': ('T-MEC', 'Periferia Integrada'),
        'BRA': ('Mercosur', 'Centro'),
        'ARG': ('Mercosur', 'Centro Secundario'),
        'PRY': ('Mercosur', 'Periferia'),
        'URY': ('Mercosur', 'Periferia'),
        'BOL': ('Mercosur', 'Periferia')
    }

    piv_wdi = piv_wdi[piv_wdi['reporterISO'].isin(clasificacion.keys())].copy()
    piv_wdi['Bloque'] = piv_wdi['reporterISO'].map(lambda x: clasificacion[x][0])
    piv_wdi['Rol_Krugman'] = piv_wdi['reporterISO'].map(lambda x: clasificacion[x][1])

    # 2. CRUZAR CON EXPORTACIONES AUTOMOTRICES (CAP. 87)
    df_hhi = pd.read_excel(archivo_excel, sheet_name='1_HHI_y_MargenExtensivo')
    es_exp = df_hhi['flowDesc'].astype(str).str.contains('Export', case=False, na=False)
    base_exp = df_hhi[(df_hhi['partnerISO'] == 'W00') & es_exp] if 'W00' in df_hhi['partnerISO'].values else df_hhi[es_exp]
    
    exp_auto_anual = base_exp.groupby(['reporterISO', 'refYear'], as_index=False)['Valor_Automotriz_USD'].sum()

    df_macro = piv_wdi.merge(exp_auto_anual, on=['reporterISO', 'refYear'], how='left')

    bloque_tot = df_macro.groupby(['Bloque', 'refYear'], as_index=False).agg(
        IED_Bloque_USD=('IED_Neta_USD', 'sum'),
        PIB_Bloque_USD=('PIB_USD', 'sum')
    )
    df_macro = df_macro.merge(bloque_tot, on=['Bloque', 'refYear'])

    df_macro['IED_sobre_PIB_Pct'] = ((df_macro['IED_Neta_USD'] / df_macro['PIB_USD']) * 100).round(2)
    df_macro['IDI_Atraccion_IED'] = (
        (df_macro['IED_Neta_USD'] / df_macro['IED_Bloque_USD']) /
        (df_macro['PIB_USD'] / df_macro['PIB_Bloque_USD'])
    ).round(4)
    df_macro['Densidad_Cluster_Auto_PIB_Pct'] = (
        (df_macro['Valor_Automotriz_USD'] / df_macro['PIB_USD']) * 100
    ).round(2)

    # 3. EXTRAER GANADORES Y PERDEDORES (SCR AUTOMOTRIZ)
    df_gl = pd.read_excel(archivo_excel, sheet_name='2_GrubelLloyd_y_SCR')
    tabla_ganadores = df_gl.groupby(['Bloque', 'Rol_Krugman', 'reporterISO'], as_index=False).agg(
        Export_Intra_Prom_USD=('Exportaciones_USD', 'mean'),
        Import_Intra_Prom_USD=('Importaciones_USD', 'mean'),
        SCR_Promedio=('Saldo_Comercial_Relativo', 'mean'),
        GL_Promedio=('Indice_Grubel_Lloyd', 'mean')
    )
    tabla_ganadores['SCR_Promedio'] = tabla_ganadores['SCR_Promedio'].round(4)
    tabla_ganadores['GL_Promedio'] = tabla_ganadores['GL_Promedio'].round(4)
    tabla_ganadores['Posicion_Distributiva'] = tabla_ganadores['SCR_Promedio'].apply(
        lambda x: 'Ganador Neto (Superávit Industrial)' if x > 0 else 'Perdedor / Receptor Neto (Déficit)'
    )

    # 4. EXPORTAR EXCEL CON RESULTADOS
    with pd.ExcelWriter('Resultados_Inversion_Localizacion_y_Ganadores.xlsx') as writer:
        df_macro.to_excel(writer, sheet_name='1_IED_y_Densidad_Cluster', index=False)
        tabla_ganadores.to_excel(writer, sheet_name='2_Ganadores_Perdedores_SCR', index=False)

    # 5. GRÁFICA 8: PROMEDIOS ATRACCIÓN DE IED Y DENSIDAD CLÚSTER
    res_macro = df_macro.groupby(['Bloque', 'reporterISO'], as_index=False).agg(
        IDI_Prom=('IDI_Atraccion_IED', 'mean'),
        Cluster_PIB_Prom=('Densidad_Cluster_Auto_PIB_Pct', 'mean')
    ).sort_values(by=['Bloque', 'Cluster_PIB_Prom'], ascending=[False, False])

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    colores_bloque = ['#1f77b4' if b == 'T-MEC' else '#ff7f0e' for b in res_macro['Bloque']]

    bars_a = axes[0].bar(res_macro['reporterISO'], res_macro['IDI_Prom'], color=colores_bloque, width=0.58)
    axes[0].axhline(1.0, color='red', linestyle='--', linewidth=1.2)
    axes[0].set_title('A. Índice de Atracción de IED respecto al PIB (IDI)', fontsize=11, fontweight='bold', color='#1B365D')
    axes[0].set_ylabel('Índice IDI (>1 = Atrae más IED que su peso en PIB)')
    axes[0].set_ylim(0, res_macro['IDI_Prom'].max() * 1.22)
    axes[0].grid(axis='y', linestyle=':', alpha=0.6)
    axes[0].legend(handles=[
        Patch(facecolor='#1f77b4', label='T-MEC'),
        Patch(facecolor='#ff7f0e', label='Mercosur'),
        plt.Line2D([0], [0], color='red', linestyle='--', label='Umbral Paridad (1.0)')
    ], frameon=True, fontsize=8.5)
    for bar in bars_a:
        yval = bar.get_height()
        if pd.notnull(yval):
            axes[0].text(bar.get_x() + bar.get_width()/2, yval + 0.04, f'{yval:.2f}', ha='center', va='bottom', fontsize=8.5)

    bars_b = axes[1].bar(res_macro['reporterISO'], res_macro['Cluster_PIB_Prom'], color=colores_bloque, width=0.58)
    axes[1].set_title('B. Peso del Clúster Exportador Automotriz (% del PIB)', fontsize=11, fontweight='bold', color='#1B365D')
    axes[1].set_ylabel('Exportaciones Cap. 87 / PIB (%)')
    axes[1].set_ylim(0, res_macro['Cluster_PIB_Prom'].max() * 1.22)
    axes[1].grid(axis='y', linestyle=':', alpha=0.6)
    for bar in bars_b:
        yval = bar.get_height()
        if pd.notnull(yval):
            axes[1].text(bar.get_x() + bar.get_width()/2, yval + 0.25, f'{yval:.1f}%', ha='center', va='bottom', fontsize=8.5)

    fig.suptitle('Capacidad de Atracción de Inversión (IED) y Escala del Clúster Automotriz (Promedio 2015–2025)', fontsize=12.5, fontweight='bold', y=1.02, color='#1B365D')
    plt.tight_layout()
    plt.savefig('8_Grafico_Atraccion_IED_y_Cluster.png', dpi=300, bbox_inches='tight')
    plt.close()

    # 6. GRÁFICA 9: PROMEDIO GANADORES Y PERDEDORES (SCR)
    tg = tabla_ganadores.sort_values(by='SCR_Promedio', ascending=True)
    fig, ax = plt.subplots(figsize=(9, 4.6))
    colores_scr = ['#2E7D32' if x >= 0 else '#C62828' for x in tg['SCR_Promedio']]
    etiquetas_y = [f"{r['reporterISO']} ({r['Bloque']})" for _, r in tg.iterrows()]
    
    bars_scr = ax.barh(etiquetas_y, tg['SCR_Promedio'], color=colores_scr, height=0.58)
    ax.axvline(0, color='black', linewidth=1.1)
    ax.set_xlim(-1.18, 1.18)
    ax.set_xlabel('Saldo Comercial Relativo Automotriz (SCR: -1 = Importador Neto | +1 = Exportador Neto)')
    ax.set_title('Ganadores y Perdedores de la Integración Automotriz: Saldo Comercial Relativo (Cap. 87)', fontsize=11.5, fontweight='bold', color='#1B365D')
    ax.grid(axis='x', linestyle=':', alpha=0.6)
    ax.legend(handles=[
        Patch(facecolor='#2E7D32', label='Ganador Neto (Superávit Comercial Automotriz)'),
        Patch(facecolor='#C62828', label='Perdedor / Receptor Neto (Déficit Comercial Automotriz)')
    ], loc='lower right', frameon=True, fontsize=8.5)

    for bar in bars_scr:
        xval = bar.get_width()
        offset = 0.03 if xval >= 0 else -0.03
        ha = 'left' if xval >= 0 else 'right'
        ax.text(xval + offset, bar.get_y() + bar.get_height()/2, f'{xval:+.2f}', va='center', ha=ha, fontsize=9, fontweight='bold')

    plt.tight_layout()
    plt.savefig('9_Grafico_Ganadores_Perdedores_SCR.png', dpi=300, bbox_inches='tight')
    plt.close()

    # 7. GRÁFICAS DE EVOLUCIÓN ANUAL 
    colores_pais = {
        'USA': '#1B365D', 'CAN': '#008080', 'MEX': '#2E86C1',
        'BRA': '#D35400', 'ARG': '#F39C12', 'URY': '#C0392B', 'PRY': '#8E44AD', 'BOL': '#7F8C8D'
    }
    marcadores_pais = {
        'USA': 'o', 'CAN': 's', 'MEX': '^',
        'BRA': 'o', 'ARG': 's', 'URY': '^', 'PRY': 'D', 'BOL': 'v'
    }

    def graficar_evolucion_panel(df_in, col_val, titulo, ylabel, umbral, lbl_umbral, salida):
        d = df_in.dropna(subset=[col_val, 'refYear']).copy()
        d['refYear'] = d['refYear'].astype(int)
        serie = d.groupby(['Bloque', 'reporterISO', 'refYear'], as_index=False)[col_val].mean()
        serie = serie.sort_values(['reporterISO', 'refYear'])

        fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), sharey=True)
        for idx, bloque in enumerate(['T-MEC', 'Mercosur']):
            ax = axes[idx]
            sub = serie[serie['Bloque'] == bloque]
            for pais in sorted(sub['reporterISO'].unique()):
                dp = sub[sub['reporterISO'] == pais]
                ax.plot(
                    dp['refYear'], dp[col_val],
                    label=pais,
                    color=colores_pais.get(pais, '#333333'),
                    marker=marcadores_pais.get(pais, 'o'),
                    linewidth=2.1, markersize=5.5
                )
            if umbral is not None:
                ax.axhline(umbral, color='red', linestyle='--', linewidth=1.2, label=lbl_umbral)
            ax.set_title(f'Bloque {bloque}', fontsize=11.5, fontweight='bold', color='#1B365D')
            ax.set_xlabel('Año', fontsize=10)
            if idx == 0:
                ax.set_ylabel(ylabel, fontsize=10)
            ax.grid(True, linestyle=':', alpha=0.6)
            ax.set_xticks(sorted(serie['refYear'].unique()))
            ax.tick_params(axis='x', rotation=45)
            ax.legend(frameon=True, fontsize=8.5, loc='best')

        fig.suptitle(titulo, fontsize=12.5, fontweight='bold', y=1.02, color='#1B365D')
        plt.tight_layout()
        plt.savefig(salida, dpi=300, bbox_inches='tight')
        plt.close()

    # Gráfica 10: Evolución Anual IDI (Atracción IED)
    graficar_evolucion_panel(
        df_macro, 'IDI_Atraccion_IED',
        'Evolución Anual de la Atracción de IED respecto al PIB (Índice IDI, 2015–2025)',
        'Índice IDI (>1 = Atracción Relativa Alta)', 1.0, 'Paridad (1.0)',
        '10_Evolucion_Anual_Atraccion_IED.png'
    )

    # Gráfica 11: Evolución Anual Densidad del Clúster Automotriz (% PIB)
    graficar_evolucion_panel(
        df_macro, 'Densidad_Cluster_Auto_PIB_Pct',
        'Evolución Anual del Peso del Clúster Exportador Automotriz (% del PIB, 2015–2025)',
        'Exportaciones Cap. 87 / PIB (%)', None, '',
        '11_Evolucion_Anual_Densidad_Cluster.png'
    )

    # Gráfica 12: Evolución Anual Ganadores/Perdedores (SCR Automotriz)
    graficar_evolucion_panel(
        df_gl, 'Saldo_Comercial_Relativo',
        'Evolución Anual de Ganadores y Perdedores: Saldo Comercial Relativo Automotriz (Cap. 87)',
        'SCR (-1 = Importador Neto | +1 = Exportador Neto)', 0.0, 'Equilibrio Comercial (0.0)',
        '12_Evolucion_Anual_Ganadores_SCR.png'
    )

    print("\n¡LISTO! Se generaron el Excel y todas las gráficas (8, 9, 10, 11 y 12) con éxito.")

except Exception:
    print("\n--- ERROR DETECTADO ---")
    traceback.print_exc()

input("\nPresiona Enter para cerrar...")