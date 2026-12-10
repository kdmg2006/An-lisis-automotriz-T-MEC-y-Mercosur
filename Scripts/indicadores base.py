import subprocess
import sys

for paquete in ['pandas', 'openpyxl', 'matplotlib']:
    try:
        __import__(paquete)
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", paquete])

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

def limpiar_numero(val):
    s = str(val).strip().strip('"').strip()
    if not s or s.lower() == 'nan':
        return float('nan')
    if ',' in s and '.' in s:
        if s.rfind(',') > s.rfind('.'):
            s = s.replace('.', '').replace(',', '.')
        else:
            s = s.replace(',', '')
    elif ',' in s:
        s = s.replace(',', '.')
    try:
        return float(s)
    except ValueError:
        return float('nan')

def leer_comtrade_real(nombre_archivo):
    if not os.path.exists(nombre_archivo):
        print(f"Aviso: No se encontró '{nombre_archivo}'")
        return pd.DataFrame()
    
    with open(nombre_archivo, 'r', encoding='utf-8-sig', errors='replace') as f:
        lineas = f.readlines()
    
    if len(lineas) < 2:
        return pd.DataFrame()

    lineas_limpias = []
    for i, linea in enumerate(lineas):
        l = linea.strip()
        if l.endswith(';'):
            l = l[:-1]
        if i > 0 and l.startswith('"') and l.endswith('"'):
            l = l[1:-1]
            l = l.replace('""";', ';').replace('""', '"')
        lineas_limpias.append(l)

    lector = list(csv.reader(lineas_limpias))
    datos = lector[1:]
    df = pd.DataFrame(datos)

    col_map = {}
    paises_desc = {'World', 'Canada', 'Mexico', 'USA', 'Brazil', 'Argentina', 'Albania', 'Paraguay', 'Uruguay', 'Germany', 'China', 'Afghanistan'}
    paises_iso = {'W00', 'CAN', 'MEX', 'USA', 'BRA', 'ARG', 'ALB', 'PRY', 'URY', 'DEU', 'CHN', 'AFG'}
    anios_set = {str(y) for y in range(2015, 2026)}

    for idx in df.columns:
        vals_unicos = set(df[idx].dropna().astype(str).str.strip().str.strip('"').unique())
        if vals_unicos & {'Export', 'Import'}:
            col_map['flowDesc'] = idx
        elif vals_unicos & anios_set:
            if 'refYear' not in col_map:
                col_map['refYear'] = idx
        elif any(x == '87' or x == 'TOTAL' or (x.startswith('87') and x.isdigit()) for x in vals_unicos):
            col_map['cmdCode'] = idx

    for idx in reversed(df.columns):
        vals = df[idx].apply(limpiar_numero)
        if vals.notna().sum() > len(df) * 0.3 and vals.max() > 1000:
            col_map['primaryValue'] = idx
            break

    nombre_a_iso = {
        'USA': 'USA', 'United States': 'USA',
        'Canada': 'CAN', 'CAN': 'CAN',
        'Mexico': 'MEX', 'MEX': 'MEX',
        'Brazil': 'BRA', 'BRA': 'BRA',
        'Argentina': 'ARG', 'ARG': 'ARG',
        'Paraguay': 'PRY', 'PRY': 'PRY',
        'Uruguay': 'URY', 'URY': 'URY',
        'Bolivia (Plurinational State of)': 'BOL', 'Bolivia': 'BOL', 'BOL': 'BOL',
        'World': 'W00', 'W00': 'W00'
    }

    candidatas_pais = []
    for idx in df.columns:
        vals_unicos = set(df[idx].dropna().astype(str).str.strip().str.strip('"').unique())
        if (vals_unicos & paises_desc) or (vals_unicos & paises_iso):
            serie_iso = df[idx].astype(str).str.strip().str.strip('"').map(lambda x: nombre_a_iso.get(x, x))
            candidatas_pais.append((idx, serie_iso, set(serie_iso.unique())))

    con_paises_reales = [c for c in candidatas_pais if c[2] - {'W00'}]
    if len(con_paises_reales) >= 2:
        rep_serie = con_paises_reales[0][1]
        par_serie = con_paises_reales[1][1]
    elif len(con_paises_reales) == 1:
        rep_serie = con_paises_reales[0][1]
        par_serie = pd.Series(['W00'] * len(df))
    else:
        rep_serie = pd.Series([''] * len(df))
        par_serie = pd.Series(['W00'] * len(df))

    df_limpio = pd.DataFrame()
    for nombre_col, idx in col_map.items():
        df_limpio[nombre_col] = df[idx].astype(str).str.strip().str.strip('"')

    df_limpio['reporterISO'] = rep_serie
    df_limpio['partnerISO'] = par_serie

    if 'primaryValue' in df_limpio.columns:
        df_limpio['primaryValue'] = df_limpio['primaryValue'].apply(limpiar_numero).fillna(0)
    else:
        df_limpio['primaryValue'] = 0.0
    
    return df_limpio

try:
    print("Iniciando procesamiento completo en:", os.getcwd())
    df_tmec = leer_comtrade_real('comtrade_tmec.csv')
    df_mercosur = leer_comtrade_real('comtrade_mercosur.csv')
    
    for d in [df_tmec, df_mercosur]:
        if len(d) > 0 and 'cmdCode' in d.columns:
            d.drop(d[~d['cmdCode'].str.startswith('87')].index, inplace=True)
            if len(d) > 0:
                max_d = d['cmdCode'].str.len().max()
                d.drop(d[d['cmdCode'].str.len() != max_d].index, inplace=True)

    df_87_mundo = leer_comtrade_real('comtrade_87_mundo.csv')
    df_global_tot = leer_comtrade_real('comtrade_global_total.csv')
    if len(df_global_tot) == 0:
        df_global_tot = leer_comtrade_real('comtrade_totales_mundo.csv')

    df_auto = pd.concat([df_tmec, df_mercosur], ignore_index=True)
    df_auto = df_auto[df_auto['primaryValue'] > 0].copy()
    df_auto = df_auto.drop_duplicates(subset=['reporterISO', 'partnerISO', 'flowDesc', 'refYear', 'cmdCode', 'primaryValue'])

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

    df_auto = df_auto[df_auto['reporterISO'].isin(clasificacion.keys())].copy()
    df_auto['Bloque'] = df_auto['reporterISO'].map(lambda x: clasificacion[x][0])
    df_auto['Rol_Krugman'] = df_auto['reporterISO'].map(lambda x: clasificacion[x][1])

    print("Países en df_auto:", sorted(df_auto['reporterISO'].unique()))
    print("Socios bilaterales T-MEC:", sorted(df_auto[df_auto['Bloque']=='T-MEC']['partnerISO'].unique()))

    # 1. DIVERSIFICACIÓN: HHI, HHI NORMALIZADO Y MARGEN EXTENSIVO
    grupo_cols = ['Bloque', 'Rol_Krugman', 'reporterISO', 'partnerISO', 'flowDesc', 'refYear']
    df_auto['Total_Grupo'] = df_auto.groupby(grupo_cols)['primaryValue'].transform('sum')
    df_auto['s2'] = (df_auto['primaryValue'] / df_auto['Total_Grupo']) ** 2

    tabla_diversificacion = df_auto.groupby(grupo_cols, as_index=False).agg(
        Margen_Extensivo_Productos=('cmdCode', 'count'),
        Valor_Automotriz_USD=('primaryValue', 'sum'),
        HHI=('s2', 'sum')
    )

    N = tabla_diversificacion['Margen_Extensivo_Productos']
    tabla_diversificacion['HHI_Normalizado'] = (
        (tabla_diversificacion['HHI'] - (1 / N)) / (1 - (1 / N))
    ).where(N > 1, 1.0).round(4)
    tabla_diversificacion['HHI'] = tabla_diversificacion['HHI'].round(4)

    # 2. KRUGMAN: ÍNDICE DE GRUBEL-LLOYD Y SALDO COMERCIAL RELATIVO
    bilateral = df_auto[df_auto['partnerISO'] != 'W00'].copy()
    bilateral['Flujo_Std'] = bilateral['flowDesc'].astype(str).apply(
        lambda x: 'Export' if 'export' in x.lower() else ('Import' if 'import' in x.lower() else x)
    )

    piv_gl = bilateral.pivot_table(
        index=['Bloque', 'Rol_Krugman', 'reporterISO', 'partnerISO', 'refYear', 'cmdCode'],
        columns='Flujo_Std',
        values='primaryValue',
        aggfunc='sum',
        fill_value=0
    ).reset_index()

    for col in ['Export', 'Import']:
        if col not in piv_gl.columns:
            piv_gl[col] = 0

    piv_gl['abs_diff'] = (piv_gl['Export'] - piv_gl['Import']).abs()
    piv_gl['suma_flujos'] = piv_gl['Export'] + piv_gl['Import']

    tabla_krugman = piv_gl.groupby(['Bloque', 'Rol_Krugman', 'reporterISO', 'partnerISO', 'refYear'], as_index=False).agg(
        Exportaciones_USD=('Export', 'sum'),
        Importaciones_USD=('Import', 'sum'),
        abs_diff_sum=('abs_diff', 'sum'),
        suma_flujos_sum=('suma_flujos', 'sum')
    )

    tabla_krugman['Indice_Grubel_Lloyd'] = (
        1 - (tabla_krugman['abs_diff_sum'] / tabla_krugman['suma_flujos_sum'])
    ).where(tabla_krugman['suma_flujos_sum'] > 0, 0).round(4)

    tabla_krugman['Saldo_Comercial_Relativo'] = (
        (tabla_krugman['Exportaciones_USD'] - tabla_krugman['Importaciones_USD']) / tabla_krugman['suma_flujos_sum']
    ).where(tabla_krugman['suma_flujos_sum'] > 0, 0).round(4)

    tabla_krugman.drop(columns=['abs_diff_sum', 'suma_flujos_sum'], inplace=True)

    # 3. ESPECIALIZACIÓN: VENTAJA COMPARATIVA REVELADA DE BALASSA
    tabla_balassa = pd.DataFrame(columns=['Bloque', 'Rol_Krugman', 'reporterISO', 'refYear', 'X_Auto_USD', 'X_Total_USD', 'VCR_Balassa'])
    tiene_vcr = False

    if len(df_global_tot) > 0 and 'cmdCode' in df_global_tot.columns and 'TOTAL' in df_global_tot['cmdCode'].values:
        es_exp_tot = df_global_tot['flowDesc'].astype(str).str.contains('Export', case=False, na=False)
        df_tot_clean = df_global_tot[es_exp_tot & (df_global_tot['cmdCode'] == 'TOTAL')].drop_duplicates(
            subset=['reporterISO', 'refYear', 'primaryValue']
        )
        df_x_total = df_tot_clean.groupby(['reporterISO', 'refYear'], as_index=False)['primaryValue'].sum()
        df_x_total.rename(columns={'primaryValue': 'X_Total_USD'}, inplace=True)

        if len(df_87_mundo) > 0 and 'cmdCode' in df_87_mundo.columns:
            es_exp_87 = df_87_mundo['flowDesc'].astype(str).str.contains('Export', case=False, na=False)
            df_87_clean = df_87_mundo[es_exp_87 & (df_87_mundo['cmdCode'] == '87')].drop_duplicates(
                subset=['reporterISO', 'refYear', 'primaryValue']
            )
            df_x_auto = df_87_clean.groupby(['reporterISO', 'refYear'], as_index=False)['primaryValue'].sum()
        else:
            es_exp_auto = df_auto['flowDesc'].astype(str).str.contains('Export', case=False, na=False)
            df_x_auto = df_auto[(df_auto['partnerISO'] == 'W00') & es_exp_auto].groupby(['reporterISO', 'refYear'], as_index=False)['primaryValue'].sum()

        df_x_auto.rename(columns={'primaryValue': 'X_Auto_USD'}, inplace=True)
        piv_vcr = df_x_total.merge(df_x_auto, on=['reporterISO', 'refYear'])

        if len(piv_vcr) > 0:
            mundo_ref = piv_vcr.groupby('refYear', as_index=False)[['X_Auto_USD', 'X_Total_USD']].sum()
            mundo_ref['Share_Auto_Mundo'] = mundo_ref['X_Auto_USD'] / mundo_ref['X_Total_USD']

            paises_vcr = piv_vcr[piv_vcr['reporterISO'].isin(clasificacion.keys())].copy()
            paises_vcr['Share_Auto_Pais'] = paises_vcr['X_Auto_USD'] / paises_vcr['X_Total_USD']

            tabla_balassa = paises_vcr.merge(mundo_ref[['refYear', 'Share_Auto_Mundo']], on='refYear')
            tabla_balassa['VCR_Balassa'] = (tabla_balassa['Share_Auto_Pais'] / tabla_balassa['Share_Auto_Mundo']).round(4)
            tabla_balassa['Bloque'] = tabla_balassa['reporterISO'].map(lambda x: clasificacion[x][0])
            tabla_balassa['Rol_Krugman'] = tabla_balassa['reporterISO'].map(lambda x: clasificacion[x][1])
            tabla_balassa = tabla_balassa[['Bloque', 'Rol_Krugman', 'reporterISO', 'refYear', 'X_Auto_USD', 'X_Total_USD', 'VCR_Balassa']]
            tiene_vcr = len(tabla_balassa) > 0
            print(f"Registros de Balassa VCR calculados: {len(tabla_balassa)}")

    # 4. EXPORTAR EXCEL
    with pd.ExcelWriter('Resultados_TMEC_vs_Mercosur.xlsx') as writer:
        tabla_diversificacion.to_excel(writer, sheet_name='1_HHI_y_MargenExtensivo', index=False)
        tabla_krugman.to_excel(writer, sheet_name='2_GrubelLloyd_y_SCR', index=False)
        tabla_balassa.to_excel(writer, sheet_name='3_Ventaja_Comparativa_VCR', index=False)

    # 5. EXPORTAR IMÁGENES PNG 
    es_export = tabla_diversificacion['flowDesc'].astype(str).str.contains('Export', case=False, na=False)
    base_hhi = tabla_diversificacion[(tabla_diversificacion['partnerISO'] == 'W00') & es_export] if 'W00' in tabla_diversificacion['partnerISO'].values else tabla_diversificacion[es_export]

    res_hhi = base_hhi.groupby(['Bloque', 'Rol_Krugman', 'reporterISO'], as_index=False).agg({
        'Valor_Automotriz_USD': 'mean',
        'HHI_Normalizado': 'mean'
    })
    res_gl = tabla_krugman.groupby('reporterISO', as_index=False)['Indice_Grubel_Lloyd'].mean()
    tabla_final = res_hhi.merge(res_gl, on='reporterISO', how='outer')

    if tiene_vcr:
        res_vcr = tabla_balassa.groupby('reporterISO', as_index=False)['VCR_Balassa'].mean()
        tabla_final = tabla_final.merge(res_vcr, on='reporterISO', how='outer')
    else:
        tabla_final['VCR_Balassa'] = float('nan')

    if len(tabla_final) > 0:
        tabla_final['Bloque'] = tabla_final['reporterISO'].map(lambda x: clasificacion[x][0])
        tabla_final['Rol_Krugman'] = tabla_final['reporterISO'].map(lambda x: clasificacion[x][1])
        tabla_final = tabla_final.sort_values(by=['Bloque', 'VCR_Balassa'], ascending=[False, False])

        # IMAGEN 1
        tv = tabla_final.copy()
        tv['Valor_Automotriz_USD'] = tv['Valor_Automotriz_USD'].map(lambda x: f'${x/1e9:,.2f}B' if pd.notnull(x) else 'N/D')
        tv['HHI_Normalizado'] = tv['HHI_Normalizado'].map(lambda x: f'{x:.3f}' if pd.notnull(x) else 'N/D')
        tv['Indice_Grubel_Lloyd'] = tv['Indice_Grubel_Lloyd'].map(lambda x: f'{x:.3f}' if pd.notnull(x) else 'N/D')
        tv['VCR_Balassa'] = tv['VCR_Balassa'].map(lambda x: f'{x:.2f}' if pd.notnull(x) else 'Pendiente')
        tv.columns = ['Bloque', 'Rol (Krugman)', 'País', 'Export. Prom.', 'HHI Norm.', 'Grubel-Lloyd', 'VCR (Balassa)']

        fig, ax = plt.subplots(figsize=(10.5, 4.0))
        ax.axis('tight')
        ax.axis('off')
        t_plot = ax.table(cellText=tv.values, colLabels=tv.columns, cellLoc='center', loc='center')
        t_plot.auto_set_font_size(False)
        t_plot.set_fontsize(9.5)
        t_plot.scale(1.1, 1.65)

        for (row, col), cell in t_plot.get_celld().items():
            if row == 0:
                cell.set_facecolor('#1B365D')
                cell.set_text_props(color='white', weight='bold')
            elif row % 2 == 0:
                cell.set_facecolor('#F2F4F8')
            cell.set_edgecolor('#D0D7DE')

        plt.title('Resumen Comparativo Sector Automotriz (Cap. 87): T-MEC vs. Mercosur (Promedio del Periodo)', fontsize=11, weight='bold', pad=12, color='#1B365D')
        plt.savefig('1_Tabla_Resumen_Comparativa.png', dpi=300, bbox_inches='tight')
        plt.close()

        # IMAGEN 2
        tg_gl = tabla_final.dropna(subset=['Indice_Grubel_Lloyd']).copy()
        if len(tg_gl) > 0:
            fig, ax = plt.subplots(figsize=(8.5, 4.5))
            colores = ['#1f77b4' if b == 'T-MEC' else '#ff7f0e' for b in tg_gl['Bloque']]
            bars = ax.bar(tg_gl['reporterISO'], tg_gl['Indice_Grubel_Lloyd'], color=colores, width=0.6)
            ax.axhline(0.5, color='red', linestyle='--', linewidth=1.2)
            ax.set_ylim(0, 1.08)
            ax.set_title('Comercio Intraindustrial Automotriz (Índice de Grubel-Lloyd Promedio)', fontsize=12, weight='bold')
            ax.set_ylabel('Índice de Grubel-Lloyd (0 a 1)')
            ax.grid(axis='y', linestyle=':', alpha=0.6)
            ax.legend(handles=[
                Patch(facecolor='#1f77b4', label='T-MEC'),
                Patch(facecolor='#ff7f0e', label='Mercosur'),
                plt.Line2D([0], [0], color='red', linestyle='--', label='Umbral Intraindustrial Alto (0.50)')
            ], frameon=True)
            for bar in bars:
                yval = bar.get_height()
                ax.text(bar.get_x() + bar.get_width()/2, yval + 0.02, f'{yval:.2f}', ha='center', va='bottom', fontsize=9)
            plt.savefig('2_Grafico_Grubel_Lloyd.png', dpi=300, bbox_inches='tight')
            plt.close()

        # IMAGEN 3
        tg_vcr = tabla_final.dropna(subset=['VCR_Balassa']).copy()
        if len(tg_vcr) > 0:
            fig, ax = plt.subplots(figsize=(8.5, 4.5))
            colores = ['#1f77b4' if b == 'T-MEC' else '#ff7f0e' for b in tg_vcr['Bloque']]
            bars = ax.bar(tg_vcr['reporterISO'], tg_vcr['VCR_Balassa'], color=colores, width=0.6)
            ax.axhline(1.0, color='red', linestyle='--', linewidth=1.2)
            ax.set_title('Especialización Automotriz (Ventaja Comparativa Revelada - Balassa)', fontsize=12, weight='bold')
            ax.set_ylabel('Índice VCR (Balassa)')
            ax.grid(axis='y', linestyle=':', alpha=0.6)
            ax.legend(handles=[
                Patch(facecolor='#1f77b4', label='T-MEC'),
                Patch(facecolor='#ff7f0e', label='Mercosur'),
                plt.Line2D([0], [0], color='red', linestyle='--', label='Umbral Ventaja Comparativa (1.0)')
            ], frameon=True)
            for bar in bars:
                yval = bar.get_height()
                ax.text(bar.get_x() + bar.get_width()/2, yval + 0.04, f'{yval:.2f}', ha='center', va='bottom', fontsize=9)
            plt.savefig('3_Grafico_Especializacion_VCR.png', dpi=300, bbox_inches='tight')
            plt.close()

    print("\n¡PROCESO COMPLETO FINALIZADO CON ÉXITO!")

except Exception:
    print("\n--- ERROR DETECTADO ---")
    traceback.print_exc()

input("\nPresiona Enter para cerrar...")