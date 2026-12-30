import numpy as np
import matplotlib.pyplot as plt
import streamlit as st

# ==========================================
# SAYFA AYARLARI
# ==========================================
st.set_page_config(
    page_title="PhaseGuard | Termal Dijital İkiz",
    page_icon="🔋",
    layout="wide",
)

# ==========================================
# SABİT HÜCRE VE PCM PARAMETRELERİ (21700 Li-Ion)
# ==========================================
M_CORE = 0.045          # Çekirdek kütlesi (kg)
CP_CORE = 1100.0        # Çekirdek özgül ısısı (J/kg·K)
M_SURF = 0.023          # Yüzey/kabuk kütlesi (kg)
CP_SURF = 900.0         # Yüzey özgül ısısı (J/kg·K)

CELL_CAP_AH = 4.5       # Nominal kapasite (Ah)
R_INT = 0.025           # İç direnç (Ohm)
R_CS = 1.5              # Çekirdek-Yüzey ısıl direnci (K/W)
A_SURF = 0.0053         # Hücre yüzey alanı (m^2)
DU_DT = -0.0002         # Entropik katsayı (V/K)

CP_PCM = 2100.0         # PCM özgül ısısı (J/kg·K)
L_PCM_PURE = 180000.0   # Saf parafin gizli erime ısısı (J/kg)
T_MELT_START = 42.0     # Erime başlangıç sıcaklığı (°C)
T_MELT_END = 46.0       # Erime bitiş sıcaklığı (°C)
PCM_HALF_THICK = 0.0025 # 5 mm PCM kılıfının yarı kalınlığı (m)

# Faz 2 referans noktaları ile uyumlu grafen kütle oranı -> ısıl iletkenlik (W/m·K)
GRAPHENE_POINTS = [0.00, 0.02, 0.05, 0.15]
K_POINTS = [0.2, 0.8, 1.8, 3.5]


def get_k_pcm(graphene_ratio: float) -> float:
    return float(np.interp(graphene_ratio, GRAPHENE_POINTS, K_POINTS))


def q_bernardi(current: float, temp_c: float) -> float:
    return (current ** 2) * R_INT - current * (temp_c + 273.15) * DU_DT


def cp_pcm_effective(temp_p: float, graphene_ratio: float) -> float:
    l_eff = L_PCM_PURE * (1.0 - graphene_ratio)
    if T_MELT_START <= temp_p <= T_MELT_END:
        return CP_PCM + l_eff / (T_MELT_END - T_MELT_START)
    return CP_PCM


def simulate_3node(
    c_rate: float,
    t_amb: float,
    h_conv: float,
    m_pcm: float,
    graphene_ratio: float,
    isc_active: bool = False,
    isc_start: int = 400,
    isc_slope: float = 0.35,
):
    total_time = int(round(3600.0 / c_rate))
    dt = 1.0
    t_arr = np.arange(0, total_time + 1, dt)
    current = c_rate * CELL_CAP_AH

    k_pcm = get_k_pcm(graphene_ratio)
    r_sp = PCM_HALF_THICK / (k_pcm * A_SURF)
    r_pa = r_sp + (1.0 / (h_conv * A_SURF))

    t_core = np.zeros(len(t_arr))
    t_surf = np.zeros(len(t_arr))
    t_pcm = np.zeros(len(t_arr))

    t_core[0] = t_amb
    t_surf[0] = t_amb
    t_pcm[0] = t_amb

    for i in range(1, len(t_arr)):
        tc, ts, tp = t_core[i - 1], t_surf[i - 1], t_pcm[i - 1]
        q_gen = q_bernardi(current, tc)

        q_isc = 0.0
        if isc_active and t_arr[i] >= isc_start:
            q_isc = min(40.0, isc_slope * (t_arr[i] - isc_start))

        q_cs = (tc - ts) / R_CS
        q_sp = (ts - tp) / r_sp
        q_pa = (tp - t_amb) / r_pa

        t_core[i] = tc + ((q_gen + q_isc - q_cs) / (M_CORE * CP_CORE)) * dt
        t_surf[i] = ts + ((q_cs - q_sp) / (M_SURF * CP_SURF)) * dt
        t_pcm[i] = tp + ((q_sp - q_pa) / (m_pcm * cp_pcm_effective(tp, graphene_ratio))) * dt

    return t_arr, t_core, t_surf, t_pcm


def simulate_air_only(c_rate: float, t_amb: float, h_conv: float):
    total_time = int(round(3600.0 / c_rate))
    dt = 1.0
    t_arr = np.arange(0, total_time + 1, dt)
    current = c_rate * CELL_CAP_AH
    r_sa = 1.0 / (h_conv * A_SURF)

    t_core = np.zeros(len(t_arr))
    t_surf = np.zeros(len(t_arr))
    t_core[0] = t_amb
    t_surf[0] = t_amb

    for i in range(1, len(t_arr)):
        tc, ts = t_core[i - 1], t_surf[i - 1]
        q_gen = q_bernardi(current, tc)
        q_cs = (tc - ts) / R_CS
        q_sa = (ts - t_amb) / r_sa

        t_core[i] = tc + ((q_gen - q_cs) / (M_CORE * CP_CORE)) * dt
        t_surf[i] = ts + ((q_cs - q_sa) / (M_SURF * CP_SURF)) * dt

    return t_arr, t_core, t_surf


# ==========================================
# YAN MENÜ (KULLANICI PARAMETRELERİ)
# ==========================================
st.sidebar.title("⚙️ Simülasyon Ayarları")

st.sidebar.subheader("1. Çalışma Koşulları")
c_rate = st.sidebar.slider("Deşarj Hızı (C-Rate)", 1.0, 6.0, 4.0, 0.5)
t_amb = st.sidebar.slider("Ortam Sıcaklığı (°C)", 15.0, 40.0, 25.0, 1.0)
h_conv = st.sidebar.slider("Hava Soğutma Katsayısı (W/m²·K)", 5.0, 40.0, 15.0, 1.0)

st.sidebar.subheader("2. Hibrit PCM Tasarımı")
graphene_pct = st.sidebar.slider("Grafen Katkı Oranı (% kütle)", 0, 15, 5, 1)
graphene_ratio = graphene_pct / 100.0
m_pcm_g = st.sidebar.slider("Hücre Başına PCM Kütlesi (g)", 10, 40, 25, 5)
m_pcm = m_pcm_g / 1000.0

total_sim_sec = int(round(3600.0 / c_rate))
st.sidebar.subheader("3. İç Kısa Devre (Anomali) Testi")
isc_active = st.sidebar.checkbox("İç Kısa Devre Senaryosunu Aktifleştir", value=True)
default_isc_start = min(400, max(60, total_sim_sec // 2))
isc_start = st.sidebar.slider(
    "Kısa Devre Başlangıç Anı (sn)",
    min_value=30,
    max_value=max(60, total_sim_sec - 60),
    value=default_isc_start,
    step=10,
    disabled=not isc_active,
)
isc_slope = st.sidebar.slider(
    "Anomali Isı Artış Hızı (W/sn)",
    min_value=0.10,
    max_value=0.80,
    value=0.35,
    step=0.05,
    disabled=not isc_active,
)
residual_thresh = st.sidebar.slider(
    "PhaseGuard Sapma Eşiği (°C)",
    min_value=0.4,
    max_value=3.0,
    value=1.0,
    step=0.2,
    disabled=not isc_active,
)
bms_thresh = st.sidebar.slider(
    "Standart BMS Yüzey Alarm Eşiği (°C)",
    min_value=50.0,
    max_value=75.0,
    value=60.0,
    step=1.0,
)

# ==========================================
# SİMÜLASYONLARI ÇALIŞTIR
# ==========================================
t_arr, tc_air, ts_air = simulate_air_only(c_rate, t_amb, h_conv)
_, tc_nom, ts_nom, tp_nom = simulate_3node(
    c_rate, t_amb, h_conv, m_pcm, graphene_ratio, isc_active=False
)
_, tc_fault, ts_fault, tp_fault = simulate_3node(
    c_rate, t_amb, h_conv, m_pcm, graphene_ratio,
    isc_active=isc_active, isc_start=isc_start, isc_slope=isc_slope
)

residual = ts_fault - ts_nom

bms_idx = np.where(ts_fault >= bms_thresh)[0]
t_bms = int(t_arr[bms_idx[0]]) if len(bms_idx) > 0 else None

pg_idx = np.where(residual >= residual_thresh)[0]
t_pg = int(t_arr[pg_idx[0]]) if (isc_active and len(pg_idx) > 0) else None

k_selected = get_k_pcm(graphene_ratio)
l_eff_selected = (L_PCM_PURE * (1.0 - graphene_ratio)) / 1000.0  # kJ/kg
max_tc_air = float(np.max(tc_air))
max_tc_pcm = float(np.max(tc_nom))
temp_drop = max_tc_air - max_tc_pcm
temp_drop_pct = (temp_drop / max_tc_air) * 100.0 if max_tc_air > 0 else 0.0

# ==========================================
# BAŞLIK VE KPI ÖZET KARTLARI
# ==========================================
st.title("🔋 PhaseGuard: Hibrit PCM ve Termal Kaçak Dijital İkizi")
st.caption(
    f"21700 Li-Ion ({CELL_CAP_AH} Ah) | {c_rate:.1f}C ({c_rate * CELL_CAP_AH:.1f} A) Deşarj | "
    f"3 Düğümlü (Çekirdek–Yüzey–PCM) Sayısal Termal Model"
)

col1, col2, col3, col4 = st.columns(4)

with col1:
    if not isc_active:
        st.metric("Erken Uyarı Kazancı", "Anomali Kapalı")
    elif t_pg is not None and t_bms is not None:
        lead = t_bms - t_pg
        st.metric("Erken Uyarı Kazancı", f"{lead} sn", delta=f"{lead / 60:.2f} dk daha erken")
    elif t_pg is not None and t_bms is None:
        st.metric("Erken Uyarı Kazancı", "BMS Tetiklenmedi", delta=f"PhaseGuard: {t_pg}. sn")
    else:
        st.metric("Erken Uyarı Kazancı", "Eşik Aşılmadı")

with col2:
    st.metric(
        "Maks. Çekirdek (Normal Deşarj)",
        f"{max_tc_pcm:.1f} °C",
        delta=f"-{temp_drop:.1f} °C (%{temp_drop_pct:.1f})",
        delta_color="inverse",
    )

with col3:
    st.metric(
        "Seçili Kompozit (k_eff)",
        f"{k_selected:.2f} W/m·K",
        delta=f"Gizli ısı: {l_eff_selected:.0f} kJ/kg",
        delta_color="off",
    )

with col4:
    if isc_active and t_pg is not None:
        tc_at_pg = float(tc_fault[t_pg])
        if t_bms is not None:
            tc_at_bms = float(tc_fault[t_bms])
            st.metric(
                "Uyarı Anı Çekirdek Sıcaklığı",
                f"{tc_at_pg:.1f} °C",
                delta=f"BMS anında {tc_at_bms:.1f} °C",
                delta_color="off",
            )
        else:
            st.metric("PhaseGuard Uyarı Çekirdek", f"{tc_at_pg:.1f} °C")
    else:
        st.metric("Hava Soğutma Maks. Çekirdek", f"{max_tc_air:.1f} °C")

st.divider()

# ==========================================
# SEKME YAPISI
# ==========================================
tab1, tab2, tab3 = st.tabs([
    "🚨 Termal Kaçak Erken Uyarı",
    "❄️ Hava Soğutma vs. PhaseGuard",
    "🧪 Hibrit PCM Kompozit Optimizasyonu",
])

# --- SEKME 1: ERKEN UYARI VE ARTIK (RESIDUAL) ANALİZİ ---
with tab1:
    fig1, (ax1, ax_res) = plt.subplots(
        2, 1, figsize=(11, 6.8), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]}
    )

    ax1.plot(t_arr / 60, tc_fault, color="#c0392b", linewidth=2.4, label="Hücre Çekirdek Sıcaklığı")
    ax1.plot(t_arr / 60, ts_fault, color="#2980b9", linewidth=2.1, label="Hücre Yüzey Sıcaklığı (Sensör)")
    ax1.plot(t_arr / 60, ts_nom, color="#27ae60", linestyle="--", linewidth=1.8, label="Dijital İkiz Nominal Yüzey")
    ax1.axhspan(T_MELT_START, T_MELT_END, color="#3498db", alpha=0.12, label="PCM Erime Platosu (42–46 °C)")

    if isc_active:
        ax1.axvline(isc_start / 60, color="gray", linestyle=":", linewidth=1.6, label=f"İç Kısa Devre ({isc_start}. sn)")
    if t_pg is not None:
        ax1.axvline(t_pg / 60, color="#8e44ad", linestyle="-.", linewidth=2.0, label=f"PhaseGuard Uyarısı ({t_pg}. sn)")
    if t_bms is not None:
        ax1.axvline(t_bms / 60, color="#e67e22", linestyle="-.", linewidth=2.0, label=f"Standart BMS Uyarısı ({t_bms}. sn)")

    ax1.set_title("Çekirdek–Yüzey Sıcaklık Dinamiği ve Erken Uyarı Karşılaştırması", fontweight="bold")
    ax1.set_ylabel("Sıcaklık (°C)")
    ax1.legend(loc="upper left", fontsize=8.5, ncol=2)
    ax1.grid(True, linestyle=":", alpha=0.7)

    # Alt grafik: Yüzey sıcaklık sapması (residual)
    ax_res.plot(t_arr / 60, residual, color="#8e44ad", linewidth=2.0, label="Sapma: T_ölçülen − T_nominal")
    if isc_active:
        ax_res.axhline(residual_thresh, color="#c0392b", linestyle="--", linewidth=1.4, label=f"Uyarı Eşiği ({residual_thresh:.1f} °C)")
    if t_pg is not None:
        ax_res.axvline(t_pg / 60, color="#8e44ad", linestyle="-.", linewidth=1.8)

    ax_res.set_title("Dijital İkiz Yüzey Sapma Sinyali (Erime Platosu Körlüğünü Aşma)", fontsize=10.5, fontweight="bold")
    ax_res.set_xlabel("Zaman (Dakika)")
    ax_res.set_ylabel("Sapma (°C)")
    ax_res.legend(loc="upper left", fontsize=8.5)
    ax_res.grid(True, linestyle=":", alpha=0.7)

    plt.tight_layout()
    st.pyplot(fig1)
    plt.close(fig1)

    if isc_active and t_pg is not None and t_bms is not None:
        st.info(
            f"**Nasıl çalışıyor?** PCM erime platosunda yüzey sıcaklığı ~42–46 °C aralığında baskılanırken "
            f"standart BMS **{t_bms}. saniyeye** kadar alarm üretemez. PhaseGuard dijital ikiz modeli, "
            f"yüzeydeki **{residual_thresh:.1f} °C** sapmayı **{t_pg}. saniyede** yakalayarak "
            f"**{t_bms - t_pg} saniye** erken müdahale penceresi oluşturur."
        )

# --- SEKME 2: HAVA SOĞUTMA VS PHASEGUARD ---
with tab2:
    fig2, ax2 = plt.subplots(figsize=(11, 5.2))
    ax2.plot(t_arr / 60, tc_air, color="#e74c3c", linewidth=2.4, label="Standart Hava Soğutma (Çekirdek)")
    ax2.plot(t_arr / 60, tc_nom, color="#2ecc71", linewidth=2.4, label=f"PhaseGuard + %{graphene_pct} Grafen (Çekirdek)")
    ax2.plot(t_arr / 60, ts_nom, color="#16a085", linestyle="--", linewidth=1.8, label=f"PhaseGuard + %{graphene_pct} Grafen (Yüzey)")
    ax2.axhspan(T_MELT_START, T_MELT_END, color="#3498db", alpha=0.14, label="PCM Faz Değişim Platosu (42–46 °C)")
    ax2.axhline(bms_thresh, color="#f39c12", linestyle="--", linewidth=1.5, label=f"BMS Üst Eşiği ({bms_thresh:.0f} °C)")

    ax2.set_title(f"Normal {c_rate:.1f}C Deşarjda Standart Hava Soğutma vs. PhaseGuard", fontweight="bold")
    ax2.set_xlabel("Zaman (Dakika)")
    ax2.set_ylabel("Sıcaklık (°C)")
    ax2.legend(loc="upper left", fontsize=9)
    ax2.grid(True, linestyle=":", alpha=0.7)
    plt.tight_layout()
    st.pyplot(fig2)
    plt.close(fig2)

# --- SEKME 3: KOMPOZİT OPTİMİZASYONU ---
with tab3:
    presets = [
        ("Saf Parafin", 0.00),
        ("+%2 Grafen", 0.02),
        ("+%5 Grafen (Optimum)", 0.05),
        ("+%10 Grafen", 0.10),
        ("+%15 Grafen", 0.15),
    ]

    labels, max_temps, table_rows = [], [], []
    for label, g_ratio in presets:
        _, tc_p, _, _ = simulate_3node(c_rate, t_amb, h_conv, m_pcm, g_ratio, isc_active=False)
        k_val = get_k_pcm(g_ratio)
        l_val = (L_PCM_PURE * (1.0 - g_ratio)) / 1000.0
        mt = float(np.max(tc_p))
        labels.append(f"{label}\n(k={k_val:.2f})")
        max_temps.append(mt)
        table_rows.append({
            "Kompozit": label,
            "Grafen (%)": f"%{g_ratio * 100:.0f}",
            "Isıl İletkenlik (W/m·K)": f"{k_val:.2f}",
            "Efektif Gizli Isı (kJ/kg)": f"{l_val:.1f}",
            "Maks. Çekirdek Sıc. (°C)": f"{mt:.2f}",
        })

    col_chart, col_tbl = st.columns([1.4, 1])

    with col_chart:
        fig3, ax3 = plt.subplots(figsize=(7.5, 4.6))
        colors = ["#95a5a6", "#3498db", "#2ecc71", "#1abc9c", "#e67e22"]
        bars = ax3.bar(labels, max_temps, color=colors, width=0.58)
        y_min = min(max_temps) - 4.0
        y_max = max(max_temps) + 5.0
        ax3.set_ylim(max(0.0, y_min), y_max)
        ax3.set_title(f"Grafen Oranına Göre Maks. Çekirdek Sıcaklığı ({c_rate:.1f}C)", fontweight="bold")
        ax3.set_ylabel("Maksimum Çekirdek Sıcaklığı (°C)")
        ax3.grid(axis="y", linestyle=":", alpha=0.7)

        for bar in bars:
            yval = bar.get_height()
            ax3.text(
                bar.get_x() + bar.get_width() / 2,
                yval + 0.35,
                f"{yval:.1f} °C",
                ha="center",
                va="bottom",
                fontweight="bold",
                fontsize=9,
            )

        plt.tight_layout()
        st.pyplot(fig3)
        plt.close(fig3)

    with col_tbl:
        st.subheader("Malzeme & Performans Tablosu")
        st.dataframe(table_rows, hide_index=True)
        st.caption(
            "Grafen kütle oranı arttıkça ısıl iletkenlik yükselirken efektif gizli erime ısısı "
            "L_eff = L_saf × (1 − w_grafen) oranında azalır. Yüksek oranlarda marjinal soğutma kazancı "
            "düşerken malzeme maliyeti yükselir."
        )

st.divider()
st.caption(
    "Not: Bu uygulama sayısal doğrulama amaçlı bir prototiptir (Bernardi ısı üretimi + efektif ısı kapasitesi "
    "yaklaşımıyla 3 düğümlü lumped termal model). Laboratuvar kalorimetri ve hücre testleriyle doğrulama sonraki aşamadır."
)


