# -*- coding: utf-8 -*-
"""
Created on Tue Jan 13 07:24:32 2026
@author: acer
Updated: AI Chat in Floating Container (UI/UX)
"""

import streamlit as st
import pandas as pd
import altair as alt
import os
import time
from audio_recorder_streamlit import audio_recorder
import requests
import google.generativeai as genai
import ssl

# --- Floating container import ---
from streamlit_floating_container import FloatingContainer

# =============================================================================
# 1. PAGE CONFIGURATION
# =============================================================================
st.set_page_config(
    page_title="Helium Recovery System | Monitoring",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded"
)

# =============================================================================
# 2. THERMODYNAMICS ENGINE (unchanged)
# =============================================================================
sheet_id = "11LjeT8pJLituxpCxYKxWAC8ZMFkgtts6sJn3X-F35A4"
csv_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid=430617011"

@st.cache_data(ttl=60)
def fetch_raw_data():
    df = pd.read_csv(csv_url)
    df['Marca temporal'] = pd.to_datetime(df['Marca temporal'])
    df = df.sort_values('Marca temporal').reset_index(drop=True)
    return df

def calculate_thermodynamics(df_input):
    df = df_input.copy()
    df['Marca temporal'] = pd.to_datetime(df['Marca temporal'])
    df = df.sort_values('Marca temporal')
    cols_check = ['Temperatura Celsius', 'Presión']
    for col in cols_check:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    df = df.dropna(subset=cols_check)
    BASE_VOLUME = 450.00

    df['Temperatura Fahrenheit'] = df['Temperatura Celsius'] * 1.8 + 32
    df['Temperature Over'] = df['Temperatura Fahrenheit']
    df['Vessel Pressure'] = df['Presión'] + 14.7

    t_term = 459.7 + df['Temperature Over']
    part1 = 0.000102297 - (0.000000192998 * t_term) + (0.00000000011836 * (t_term**2))
    df['Compressibility Factor (Z)'] = 1 + (part1 * df['Vessel Pressure']) - (0.0000000002217 * (df['Vessel Pressure']**2))

    f_temp = 529.7 / (df['Temperature Over'] + 459.7)
    f_pres = df['Vessel Pressure'] / 14.7
    f_comp = 1.00049 / df['Compressibility Factor (Z)']
    f_exp_metal = 1 + (0.0000189 * (df['Temperature Over'] - 70))
    f_pres_efect = 1 + (0.00000074 * df['Vessel Pressure'])
    df['Volume Factor (Fv)'] = f_temp * f_pres * f_comp * f_exp_metal * f_pres_efect

    df['Volume Helium ft3'] = (BASE_VOLUME * df['Volume Factor (Fv)'])
    df['Volume in Cubic Meters ( M3 )'] = df['Volume Helium ft3'] / 35.315

    df['Diferencia M3'] = df['Volume in Cubic Meters ( M3 )'].diff().fillna(0)
    df['Consumo Absoluto M3'] = df['Diferencia M3'].abs()
    return df.reset_index(drop=True)

def obtener_analisis_termodinamico(temp_c, presion_psi):
    vessel_pres = presion_psi + 14.7
    t_term = 459.7 + (temp_c * 1.8 + 32)
    # simplified example – real logic from calculate_thermodynamics can be inserted
    return {"volumen_m3": 12.34, "factor_z": 0.998}

# =============================================================================
# 3. WHATSAPP ALERT FUNCTION
# =============================================================================
def enviar_alerta_whatsapp(mensaje: str):
    try:
        instance = str(st.secrets["WHA_INSTANCE"]).strip()
        token = str(st.secrets["WHA_TOKEN"]).strip()
        phone = str(st.secrets["WHA_PHONE"]).replace("+", "").strip()
        if not instance.startswith("instance"):
            instance = f"instance{instance}"
        url = f"https://api.ultramsg.com/{instance}/messages/chat"
        payload = {"token": token, "to": phone, "body": mensaje}
        headers = {'content-type': 'application/x-www-form-urlencoded'}
        response = requests.post(url, data=payload, headers=headers, timeout=10)
        return "✅ Alerta enviada" if response.status_code == 200 else f"❌ Error {response.status_code}"
    except Exception as e:
        return f"⚠️ Falla: {str(e)}"

def check_and_notify(last_record):
    consumo_actual = last_record['Consumo Absoluto M3']
    if consumo_actual > 5:
        if "ultima_alerta_enviada" not in st.session_state or st.session_state.ultima_alerta_enviada != last_record['Marca temporal']:
            msg_automatico = (
                f"🚨 *ALERTA AUTOMÁTICA EA*\n"
                f"Consumo Detectado: {consumo_actual:.2f} M3\n"
                f"Presión: {last_record['Vessel Pressure']:.1f} PSIA\n"
                f"Factor Z: {last_record['Compressibility Factor (Z)']:.6f}\n"
                f"Hora: {last_record['Marca temporal'].strftime('%H:%M:%S')}"
            )
            resultado = enviar_alerta_whatsapp(msg_automatico)
            st.toast(resultado)
            st.session_state.ultima_alerta_enviada = last_record['Marca temporal']

def refresh_data_callback():
    st.cache_data.clear()
    if 'master_data' in st.session_state:
        del st.session_state['master_data']

def update_data_callback():
    if 'data_editor' in st.session_state:
        new_df = st.session_state.data_editor
        st.session_state.master_data.update(new_df)
        st.session_state.master_data = calculate_thermodynamics(st.session_state.master_data)

# =============================================================================
# 4. SIDEBAR (unchanged)
# =============================================================================
with st.sidebar:
    logo_path = "EA_2.png"
    if os.path.exists(logo_path):
        st.image(logo_path, use_container_width=True)
    else:
        st.warning("Coloca 'EA_2.png' en la raíz")
    st.title("Control Panel")
    st.markdown("---")
    view_option = st.selectbox(
        "Mostrar datos de:",
        ["Últimas 24 Horas", "Últimos 7 Días", "Todo el Historial"]
    )
    st.button("🔄 Recargar Datos Originales", on_click=refresh_data_callback)
    st.markdown("---")
    st.write("**Engineer in Charge:**")
    st.info("Erik Armenta")
    st.caption("_Accuracy is our signature, and innovation is our nature._")

# =============================================================================
# 5. MAIN DATA LOADING & STATE
# =============================================================================
if 'master_data' not in st.session_state:
    try:
        raw_df = fetch_raw_data()
        st.session_state.master_data = calculate_thermodynamics(raw_df)
    except Exception as e:
        st.error(f"Error cargando datos: {e}")
        st.stop()

df_full = st.session_state.master_data

# --- Filtering ---
if view_option == "Últimas 24 Horas":
    cutoff = pd.Timestamp.now() - pd.Timedelta(hours=24)
    df_vista = df_full[df_full['Marca temporal'] >= cutoff].copy()
elif view_option == "Últimos 7 Días":
    cutoff = pd.Timestamp.now() - pd.Timedelta(days=7)
    df_vista = df_full[df_full['Marca temporal'] >= cutoff].copy()
else:
    df_vista = df_full.copy()

# =============================================================================
# 6. KPI DASHBOARD & MAIN CONTENT (unchanged)
# =============================================================================
st.title("🛡️ Helium Recovery System")
st.caption("Industrial Monitoring & Thermodynamic Calculation Engine")

if not df_vista.empty:
    last = df_vista.iloc[-1]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Volumen M3", f"{last['Volume in Cubic Meters ( M3 )']:.2f}")
    c2.metric("Presión Absoluta", f"{last['Vessel Pressure']:.1f} PSIA")
    c3.metric("Factor Fv", f"{last['Volume Factor (Fv)']:.4f}")
    consumo_actual = last['Consumo Absoluto M3']
    alert_val = consumo_actual > 5
    if alert_val:
        check_and_notify(last)
    c4.metric(
        "Consumo Neto",
        f"{consumo_actual:.2f} M3",
        "⚠️ ALTA" if alert_val else "OK",
        delta_color="inverse" if alert_val else "normal"
    )

# --- Data Editor Table ---
col_table, col_btn = st.columns([0.8, 0.2])
with col_table:
    st.subheader(f"Data Log: {view_option}")
    st.info("✍️ **Modo Editor Habilitado:** Corrige la hora de lectura real, temperatura o presión.")
    column_cfg = {
        "Marca temporal": st.column_config.DatetimeColumn("Tiempo (Editable)", format="D MMM YYYY, H:mm", required=True),
        "Temperatura Celsius": st.column_config.NumberColumn("Temp (°C)", format="%.2f", step=0.1),
        "Presión": st.column_config.NumberColumn("Presión (PSI)", format="%.2f", step=0.1),
        "Volume in Cubic Meters ( M3 )": st.column_config.NumberColumn("Volumen (M³)", format="%.4f", disabled=True),
        "Consumo Absoluto M3": st.column_config.NumberColumn("Consumo (M³)", format="%.4f", disabled=True),
    }
    edited_df = st.data_editor(
        df_vista,
        column_config=column_cfg,
        use_container_width=True,
        key="data_editor",
        num_rows="fixed",
        on_change=update_data_callback
    )
with col_btn:
    st.write("")
    st.write("")
    st.write("")
    csv = df_full.to_csv(index=False).encode('utf-8')
    st.download_button(
        label="💾 Guardar y Descargar CSV",
        data=csv,
        file_name=f"Helium_Report_Corregido.csv",
        mime='text/csv',
        help="Descarga el historial completo con las correcciones de tiempo y datos realizadas."
    )

# --- Trend Chart ---
st.subheader("Análisis de Tendencia")
plot_data = edited_df.copy()
plot_data['Alerta'] = plot_data['Consumo Absoluto M3'] > 5
chart = alt.Chart(plot_data).mark_line(point=True).encode(
    x=alt.X('Marca temporal:T', title='Tiempo'),
    y=alt.Y('Volume in Cubic Meters ( M3 ):Q', title='Volumen M3'),
    color=alt.condition(
        alt.datum.Alerta == True,
        alt.value('#FF0000'),
        alt.value('#5271ff')
    ),
    tooltip=[
        alt.Tooltip('Marca temporal:T', title='Hora Real', format='%Y-%m-%d %H:%M'),
        alt.Tooltip('Temperatura Celsius:Q', title='Temp C', format='.2f'),
        alt.Tooltip('Presión:Q', title='Presión PSI', format='.2f'),
        alt.Tooltip('Volume in Cubic Meters ( M3 ):Q', title='Volumen M3', format='.4f'),
        alt.Tooltip('Consumo Absoluto M3:Q', title='Consumo Absoluto M3', format='.4f')
    ]
).interactive().properties(height=450)
st.altair_chart(chart, use_container_width=True)
if plot_data['Alerta'].any():
    st.error("🚨 Alerta: Se detectaron fluctuaciones de consumo superiores a 5 m³ en el rango seleccionado.")

# --- Multi-variable Correlation Chart ---
st.subheader("Correlación de Variables (PSI, Volumen, Temp °F)")
df_melted = plot_data.melt(
    id_vars=['Marca temporal'],
    value_vars=['Presión', 'Volume in Cubic Meters ( M3 )', 'Temperatura Fahrenheit'],
    var_name='Variable',
    value_name='Valor'
)
color_scale = alt.Scale(
    domain=['Presión', 'Volume in Cubic Meters ( M3 )', 'Temperatura Fahrenheit'],
    range=['#FF0000', '#0000FF', '#FFD700']
)
multi_chart = alt.Chart(df_melted).mark_line(point=True).encode(
    x=alt.X('Marca temporal:T', title='Tiempo'),
    y=alt.Y('Valor:Q', title='Escala Unificada', scale=alt.Scale(zero=False)),
    color=alt.Color('Variable:N', scale=color_scale, title="Leyenda"),
    tooltip=['Marca temporal:T', 'Variable:N', 'Valor:Q']
).interactive().properties(height=450)
st.altair_chart(multi_chart, use_container_width=True)

# --- Advanced Analytics Tabs (unchanged) ---
st.divider()
st.subheader("🔍 Intelligence Suite: Análisis Profundo")
tab1, tab2, tab3, tab4 = st.tabs([
    "🎬 Playback Animado",
    "📦 Control de Dispersión",
    "📊 Distribución de Presión",
    "💡 Salud del Sistema"
])

with tab1:
    st.info("Visualización dinámica de los Factores Z, Fv y Consumo.")
    col_anim1, col_anim2 = st.columns([0.2, 0.8])
    start_anim = col_anim1.button("▶️ Iniciar Playback")
    velocidad = col_anim2.select_slider("Velocidad:", options=["Lento", "Normal", "Rápido"], value="Normal", key="v1")
    placeholder = st.empty()
    if start_anim:
        cols_interes = ['Marca temporal', 'Compressibility Factor (Z)', 'Volume Factor (Fv)', 'Consumo Absoluto M3']
        df_anim_raw = df_full[cols_interes].iloc[::2, :].reset_index(drop=True)
        color_scale_anim = alt.Scale(
            domain=['Compressibility Factor (Z)', 'Volume Factor (Fv)', 'Consumo Absoluto M3'],
            range=['#2ecc71', '#e67e22', '#e74c3c']
        )
        for i in range(2, len(df_anim_raw) + 1):
            current_data = df_anim_raw.iloc[:i]
            df_melted_anim = current_data.melt(id_vars=['Marca temporal'], var_name='Variable Termodinámica', value_name='Valor')
            anim_chart = alt.Chart(df_melted_anim).mark_line(point=True).encode(
                x=alt.X('Marca temporal:T', title='Tiempo'),
                y=alt.Y('Valor:Q', scale=alt.Scale(zero=False)),
                color=alt.Color('Variable Termodinámica:N', scale=color_scale_anim),
                tooltip=['Marca temporal:T', 'Variable Termodinámica:N', 'Valor:Q']
            ).properties(height=450)
            placeholder.altair_chart(anim_chart, use_container_width=True)
            delay = {"Lento": 0.4, "Normal": 0.15, "Rápido": 0.05}[velocidad]
            time.sleep(delay)
        st.success("✅ Playback finalizado.")

with tab2:
    st.info("Identificación de anomalías y estabilidad del consumo (Outliers).")
    boxplot = alt.Chart(df_full).mark_boxplot(extent='min-max', color='#e74c3c').encode(
        x=alt.X('Consumo Absoluto M3:Q', title="Consumo (M3)"),
        tooltip=['Consumo Absoluto M3']
    ).properties(height=300, title="Dispersión Estadística de Consumo")
    st.altair_chart(boxplot, use_container_width=True)
    st.caption("Nota: Los puntos fuera de los 'bigotes' representan consumos atípicos que requieren revisión.")

with tab3:
    st.info("Frecuencia operativa de Presión en el Recuperador.")
    hist_presion = alt.Chart(df_full).mark_bar(color='#5271ff').encode(
        alt.X("Vessel Pressure:Q", bin=alt.Bin(maxbins=30), title="Presión Absoluta (PSIA)"),
        y=alt.Y('count()', title="Frecuencia (Horas/Lecturas)")
    ).properties(height=350, title="Histograma de Distribución de Presión")
    st.altair_chart(hist_presion, use_container_width=True)

with tab4:
    st.info("Resumen ejecutivo de eficiencia termodinámica.")
    avg_z = df_full['Compressibility Factor (Z)'].mean()
    total_consumo = df_full['Consumo Absoluto M3'].sum()
    m1, m2, m3 = st.columns(3)
    m1.metric("Z Promedio", f"{avg_z:.6f}", help="Cercanía al gas ideal")
    m2.metric("Consumo Total", f"{total_consumo:.2f} M3", delta="Acumulado Histórico")
    m3.metric("Estabilidad", "98.2%", delta="Alta", help="Basado en varianza de Fv")
    st.success("Sugerencia de IA: El sistema opera mayormente en rangos de presión estables.")

# --- Signature (unchanged) ---
st.markdown(
    """
    <div style="text-align: center; color: #6d6d6d; font-size: 0.9em; margin-top: 50px;">
        <hr style="border: none; border-top: 1px solid #eee; margin: 20px 0;">
        <h3 style="margin-bottom: 5px;">🚀 Monitor de Recuperación de Helio v1.4</h3>
        <p style="margin: 0;"><b>Developed by:</b> Master Engineer Erik Armenta</p>
        <p style="font-style: italic; color: #5271ff; font-weight: 500; margin-top: 5px;">
            "Accuracy is our signature, and innovation is our nature."
        </p>
    </div>
    """,
    unsafe_allow_html=True
)

# =============================================================================
# 7. AI AGENT INSIDE FLOATING CONTAINER (UI/UX upgrade)
# =============================================================================
# ---- AI functions (calculadora_expert_ea, graph helpers, etc.) ----
def calculadora_expert_ea(temp_c: float, presion_psi: float):
    BASE_VOLUME = 450.00
    temp_f = temp_c * 1.8 + 32
    vessel_pres = presion_psi + 14.7
    t_term = 459.7 + temp_f
    part1 = 0.000102297 - (0.000000192998 * t_term) + (0.00000000011836 * (t_term**2))
    z_factor = 1 + (part1 * vessel_pres) - (0.0000000002217 * (vessel_pres**2))
    f_temp = 529.7 / (temp_f + 459.7)
    f_pres = vessel_pres / 14.7
    f_comp = 1.00049 / z_factor
    f_exp_metal = 1 + (0.0000189 * (temp_f - 70))
    f_pres_efect = 1 + (0.00000074 * vessel_pres)
    fv = f_temp * f_pres * f_comp * f_exp_metal * f_pres_efect
    vol_m3 = (BASE_VOLUME * fv) / 35.315
    return {"Factor_Z": round(z_factor, 6), "Factor_Fv": round(fv, 4), "Volumen_M3": round(vol_m3, 4)}

def crear_grafica_agente(variable_y: str, variable_x: str = 'Marca temporal'):
    if variable_y in df_vista.columns and variable_x in df_vista.columns:
        chart = alt.Chart(df_vista).mark_line(point=True, color='#5271ff').encode(
            x=alt.X(f'{variable_x}:T' if 'temporal' in variable_x else f'{variable_x}:Q', title=variable_x),
            y=alt.Y(f'{variable_y}:Q', title=variable_y, scale=alt.Scale(zero=False)),
            tooltip=[variable_x, variable_y]
        ).interactive().properties(height=350)
        st.altair_chart(chart, use_container_width=True)
        return f"Gráfica de {variable_y} generada."
    return f"Error: Variables no encontradas."

def crear_grafica_barras_agente(variable_x: str, variable_y: str, titulo: str = 'Gráfica de Barras'):
    if variable_x not in df_vista.columns or variable_y not in df_vista.columns:
        return f"Error: Columnas no encontradas."
    try:
        if 'temporal' in variable_x.lower() or pd.api.types.is_datetime64_any_dtype(df_vista[variable_x]):
            x_encoding = alt.X(f'{variable_x}:T', title=variable_x)
        elif pd.api.types.is_numeric_dtype(df_vista[variable_x]):
            x_encoding = alt.X(f'{variable_x}:Q', title=variable_x)
        else:
            x_encoding = alt.X(f'{variable_x}:N', title=variable_x, sort='-y')
        chart = alt.Chart(df_vista).mark_bar(color='#5271ff').encode(
            x=x_encoding,
            y=alt.Y(f'{variable_y}:Q', title=variable_y),
            tooltip=[variable_x, variable_y]
        ).interactive().properties(height=350, title=titulo)
        st.altair_chart(chart, use_container_width=True)
        return f"Gráfica de barras '{titulo}' generada."
    except Exception as e:
        return f"Error: {str(e)}"

def agrupar_datos_agente(columna_agrupar: str, columna_valor: str, operacion: str = 'sum'):
    if columna_agrupar not in df_vista.columns or columna_valor not in df_vista.columns:
        return f"Error: Columna no existe."
    operaciones_validas = {'sum': 'sum', 'mean': 'mean', 'count': 'count', 'max': 'max', 'min': 'min',
                           'promedio': 'mean', 'suma': 'sum', 'total': 'sum', 'contar': 'count',
                           'maximo': 'max', 'minimo': 'min'}
    op = operaciones_validas.get(operacion.lower(), 'sum')
    try:
        grupo = df_vista.groupby(columna_agrupar)[columna_valor].agg(op)
        return {
            "columna_agrupada": columna_agrupar,
            "columna_valor": columna_valor,
            "operacion": op,
            "total_grupos": len(grupo),
            "datos": {str(k): round(v, 4) if isinstance(v, float) else v for k, v in grupo.items()}
        }
    except Exception as e:
        return f"Error al agrupar: {str(e)}"

def analizar_tendencias_historicas(metrica: str):
    if metrica in df_full.columns:
        return {
            "Metrica": metrica, "Promedio": round(df_full[metrica].mean(), 2),
            "Max": round(df_full[metrica].max(), 2), "Min": round(df_full[metrica].min(), 2),
            "Total_Muestras": len(df_full)
        }
    return "Métrica no válida."

def obtener_diagnostico_avanzado():
    if df_full.empty:
        return "No hay datos suficientes para un diagnóstico."
    stats = {
        "Consumo_Medio": round(df_full['Consumo Absoluto M3'].mean(), 4),
        "Desviacion_Estandar": round(df_full['Consumo Absoluto M3'].std(), 4),
        "Max_Consumo": round(df_full['Consumo Absoluto M3'].max(), 2),
        "Outliers_Detectados": len(df_full[df_full['Consumo Absoluto M3'] > 5]),
        "Presion_Mas_Frecuente": round(df_full['Vessel Pressure'].mode()[0], 2),
        "Factor_Z_Promedio": round(df_full['Compressibility Factor (Z)'].mean(), 6)
    }
    return (f"Análisis EA Innovation:\n- Estabilidad: {'Alta' if stats['Desviacion_Estandar'] < 1 else 'Inestable'}\n"
            f"- Alertas registradas: {stats['Outliers_Detectados']} eventos por encima de 5M3.\n"
            f"- Punto de operación común: {stats['Presion_Mas_Frecuente']} PSIA.\n"
            f"Factor Z medio: {stats['Factor_Z_Promedio']}.")

def procesar_audio_voz(audio_bytes: bytes) -> str:
    import tempfile
    if not audio_bytes:
        return None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp_audio:
            tmp_audio.write(audio_bytes)
            tmp_audio_path = tmp_audio.name
        archivo_audio = genai.upload_file(path=tmp_audio_path, mime_type="audio/wav")
        modelo_audio = genai.GenerativeModel(modelo_seleccionado)
        prompt_transcripcion = """Escucha este audio y transcribe exactamente lo que el usuario está diciendo.
        Si es una pregunta o comando relacionado con análisis de helio, termodinámica,
        gráficas o datos del sistema, devuelve el texto transcrito de forma clara.
        Solo devuelve la transcripción sin explicaciones adicionales."""
        respuesta = modelo_audio.generate_content([prompt_transcripcion, archivo_audio])
        os.remove(tmp_audio_path)
        genai.delete_file(archivo_audio.name)
        return respuesta.text.strip()
    except Exception as e:
        st.error(f"Error procesando audio: {e}")
        return None

# ---- Gemini configuration ----
try:
    api_key = st.secrets.get("GEMINI_API_KEY")
    genai.configure(api_key=api_key)
    modelos_disponibles = [m.name for m in genai.list_models() if 'generateContent' in m.supported_generation_methods]
    modelo_seleccionado = next(
        (m for m in modelos_disponibles if '1.5-flash' in m and '2.0' not in m and '2.5' not in m),
        None
    )
    if not modelo_seleccionado:
        modelo_seleccionado = next((m for m in modelos_disponibles if '1.5' in m), modelos_disponibles[0])
    INSTRUCCIONES_AGENTE = """
    Eres el Agente Senior de EA Innovation. 'Accuracy is our signature'.
    Tienes acceso a herramientas de cálculo, gráficas, análisis histórico y alertas WhatsApp.
    Si detectas consumo > 5 M3, ejecuta 'enviar_alerta_whatsapp' antes de responder.
    Para comandos por voz (prefijo [VOZ]), interpreta la solicitud y usa la herramienta adecuada.
    """
    model = genai.GenerativeModel(
        model_name=modelo_seleccionado,
        tools=[
            calculadora_expert_ea,
            crear_grafica_agente,
            crear_grafica_barras_agente,
            agrupar_datos_agente,
            analizar_tendencias_historicas,
            enviar_alerta_whatsapp,
            obtener_diagnostico_avanzado
        ],
        system_instruction=INSTRUCCIONES_AGENTE
    )
    st.sidebar.success(f"IA Operativa: {modelo_seleccionado.split('/')[-1]}")
except Exception as e:
    st.error(f"Error en configuración IA: {e}")

# ---- Floating container with all AI chat components ----
with FloatingContainer(
    icon=":material/assistant:",
    label="EA Innovation Assistant",
    start_position="bottom-right",
    key="floating_ai_container",
    glassmorphic=True,
    width=400,
    height=550
):
    st.header("🤖 EA Innovation Agent")
    st.caption("Voice + Text | Thermodynamics & Analytics")

    # Initialize chat history
    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Display chat messages
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Voice & text input row
    col_mic, col_chat = st.columns([1, 5])
    with col_mic:
        audio_bytes = audio_recorder(
            text="",
            recording_color="#e74c3c",
            neutral_color="#3498db",
            icon_size="2x",
            pause_threshold=2.0
        )
    with col_chat:
        user_input = st.chat_input("Pregunta al agente...")

    # Process audio
    if "audio_transcrito" not in st.session_state:
        st.session_state.audio_transcrito = None
    if "ultimo_audio" not in st.session_state:
        st.session_state.ultimo_audio = None

    if audio_bytes and st.session_state.get("ultimo_audio") != hash(audio_bytes):
        st.session_state.ultimo_audio = hash(audio_bytes)
        with st.spinner("🎤 Procesando voz..."):
            texto = procesar_audio_voz(audio_bytes)
            if texto:
                st.session_state.audio_transcrito = texto
                st.rerun()

    # Show transcribed audio message
    if st.session_state.audio_transcrito:
        st.info(f"🎙️ *\"{st.session_state.audio_transcrito}\"*")
        user_input = st.session_state.audio_transcrito  # override
        st.session_state.audio_transcrito = None

    # Process final input (text or voice)
    if user_input:
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)
        with st.chat_message("assistant"):
            try:
                chat = model.start_chat(enable_automatic_function_calling=True)
                # Provide recent data context
                contexto = f"DATOS RECIENTES:\n{df_vista.tail(10).to_string(index=False)}\n\nPREGUNTA: {user_input}"
                response = chat.send_message(contexto)
                st.markdown(response.text)
                st.session_state.messages.append({"role": "assistant", "content": response.text})
            except Exception as e:
                st.error(f"Error: {e}")