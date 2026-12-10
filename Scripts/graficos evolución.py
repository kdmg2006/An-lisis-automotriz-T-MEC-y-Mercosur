import os
import pandas as pd
import matplotlib.pyplot as plt

try:
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
except NameError:
    pass

archivo_excel = 'Resultados_TMEC_vs_Mercosur.xlsx'

if not os.path.exists(archivo_excel):
    print(f"No se encontró '{archivo_excel}'. Asegúrate de ejecutar este script en la misma carpeta.")
else:
    
    df_hhi = pd.read_excel(archivo_excel, sheet_name='1_HHI_y_MargenExtensivo')
    df_gl = pd.read_excel(archivo_excel, sheet_name='2_GrubelLloyd_y_SCR')
    df_vcr = pd.read_excel(archivo_excel, sheet_name='3_Ventaja_Comparativa_VCR')

    
    colores_pais = {
        # T-MEC (tonos azules/verdes/morados)
        'USA': '#1B365D',
        'CAN': '#008080',
        'MEX': '#2E86C1',
        # Mercosur (tonos cálidos/naranjas/rojos)
        'BRA': '#D35400',
        'ARG': '#F39C12',
        'URY': '#C0392B',
        'PRY': '#8E44AD',
        'BOL': '#7F8C8D'
    }

    marcadores_pais = {
        'USA': 'o', 'CAN': 's', 'MEX': '^',
        'BRA': 'o', 'ARG': 's', 'URY': '^', 'PRY': 'D', 'BOL': 'v'
    }

    def graficar_panel_anual(df, col_valor, titulo_general, etiqueta_y, umbral, nombre_umbral, nombre_salida):
        df = df.dropna(subset=[col_valor, 'refYear']).copy()
        df['refYear'] = df['refYear'].astype(int)
        
        # Promedio anual por bloque, país y año
        serie = df.groupby(['Bloque', 'reporterISO', 'refYear'], as_index=False)[col_valor].mean()
        serie = serie.sort_values(['reporterISO', 'refYear'])

        fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
        bloques = ['T-MEC', 'Mercosur']

        for idx, bloque in enumerate(bloques):
            ax = axes[idx]
            sub = serie[serie['Bloque'] == bloque]
            
            for pais in sorted(sub['reporterISO'].unique()):
                datos_p = sub[sub['reporterISO'] == pais]
                ax.plot(
                    datos_p['refYear'],
                    datos_p[col_valor],
                    label=pais,
                    color=colores_pais.get(pais, '#333333'),
                    marker=marcadores_pais.get(pais, 'o'),
                    linewidth=2.2,
                    markersize=6
                )
            
            if umbral is not None:
                ax.axhline(umbral, color='red', linestyle='--', linewidth=1.2, label=nombre_umbral)
            
            ax.set_title(f'Bloque {bloque}', fontsize=11.5, fontweight='bold', color='#1B365D')
            ax.set_xlabel('Año', fontsize=10)
            if idx == 0:
                ax.set_ylabel(etiqueta_y, fontsize=10)
            ax.grid(True, linestyle=':', alpha=0.6)
            ax.set_xticks(sorted(serie['refYear'].unique()))
            ax.tick_params(axis='x', rotation=45)
            ax.legend(frameon=True, fontsize=9, loc='best')

        fig.suptitle(titulo_general, fontsize=13, fontweight='bold', y=1.02, color='#1B365D')
        plt.tight_layout()
        plt.savefig(nombre_salida, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"Gráfica generada: {nombre_salida}")

    # 1. Evolución Grubel-Lloyd
    graficar_panel_anual(
        df_gl,
        col_valor='Indice_Grubel_Lloyd',
        titulo_general='Evolución Anual del Comercio Intraindustrial Automotriz (Índice de Grubel-Lloyd)',
        etiqueta_y='Índice de Grubel-Lloyd (0 a 1)',
        umbral=0.50,
        nombre_umbral='Umbral Alto (0.50)',
        nombre_salida='5_Evolucion_Anual_Grubel_Lloyd.png'
    )

    # 2. Evolución VCR (Balassa)
    graficar_panel_anual(
        df_vcr,
        col_valor='VCR_Balassa',
        titulo_general='Evolución Anual de la Especialización Automotriz (VCR de Balassa)',
        etiqueta_y='Índice VCR (Balassa)',
        umbral=1.0,
        nombre_umbral='Umbral Ventaja (1.0)',
        nombre_salida='6_Evolucion_Anual_VCR_Balassa.png'
    )

    # 3. Evolución HHI Normalizado 
    es_exp = df_hhi['flowDesc'].astype(str).str.contains('Export', case=False, na=False)
    base_hhi = df_hhi[(df_hhi['partnerISO'] == 'W00') & es_exp] if 'W00' in df_hhi['partnerISO'].values else df_hhi[es_exp]
    
    graficar_panel_anual(
        base_hhi,
        col_valor='HHI_Normalizado',
        titulo_general='Evolución Anual de la Concentración Exportadora Automotriz (HHI Normalizado)',
        etiqueta_y='HHI Normalizado (0 a 1)',
        umbral=None,
        nombre_umbral='',
        nombre_salida='7_Evolucion_Anual_HHI_Normalizado.png'
    )

    print("\n¡Las 3 gráficas de evolución anual están listas!")

input("\nPresiona Enter para cerrar...")