import numpy as np
import matplotlib.pyplot as plt

# ==========================================
# 1. TEMEL BATARYA VE SİMÜLASYON PARAMETRELERİ
# ==========================================
m_core = 0.045             # Çekirdek kütlesi (kg)
cp_core = 1100.0           # Çekirdek özgül ısısı (J/kg·K)
m_surf = 0.023             # Yüzey/kabuk kütlesi (kg)
cp_surf = 900.0            # Yüzey özgül ısısı (J/kg·K)

R_int = 0.025              # İç direnç (Ohm)
R_cs = 1.5                 # Çekirdek-Yüzey arası ısıl direnç (K/W)
A_surf = 0.0053            # Yüzey alanı (m^2)
h_conv = 15.0              # Hava taşınım katsayısı (W/m^2·K)
dU_dT = -0.0002            # Entropik katsayı (V/K)

T_amb = 25.0               # Ortam sıcaklığı (°C)
T_init = 25.0              # Başlangıç sıcaklığı (°C)
c_rate = 4.0               # 4C Hızlı deşarj
I_discharge = c_rate * 4.5 # 18 Amper

total_time = 900           # 15 dakika (saniye)
dt = 1.0
t_arr = np.arange(0, total_time + 1, dt)

# PCM Temel Parametreleri
m_pcm = 0.025              # 25 gram hibrit PCM kılıfı
cp_pcm = 2100.0
L_pcm_pure = 180000.0      # Saf parafin gizli erime ısısı (J/kg)
T_melt_start = 42.0
T_melt_end = 46.0


def q_bernardi(I, T_c):
    return (I ** 2) * R_int - I * (T_c + 273.15) * dU_dT


def cp_pcm_effective(T_p, graphene_ratio):
    """Grafen kütle oranı arttıkça efektif gizli erime ısısı orantılı azalır."""
    L_eff = L_pcm_pure * (1.0 - graphene_ratio)
    if T_melt_start <= T_p <= T_melt_end:
        return cp_pcm + L_eff / (T_melt_end - T_melt_start)
    return cp_pcm


def simulate_3node(k_pcm=1.8, graphene_ratio=0.05, isc_active=False, isc_start=400):
    """
    3-Düğümlü (Çekirdek -> Hücre Yüzeyi -> PCM Katmanı) Termal Simülasyon.
    """
    T_core = np.zeros(len(t_arr))
    T_surf = np.zeros(len(t_arr))
    T_pcm = np.zeros(len(t_arr))

    T_core[0] = T_init
    T_surf[0] = T_init
    T_pcm[0] = T_init

    # Hücre yüzeyinden PCM merkezine ısı iletim direnci (k_pcm'e doğrudan bağlı)
    pcm_half_thickness = 0.0025  # 5 mm PCM katmanının yarısı (2.5 mm)
    R_sp = pcm_half_thickness / (k_pcm * A_surf)

    # PCM dış yüzeyinden havaya taşınım + iletim direnci
    R_pa = R_sp + (1.0 / (h_conv * A_surf))

    for i in range(1, len(t_arr)):
        tc = T_core[i - 1]
        ts = T_surf[i - 1]
        tp = T_pcm[i - 1]

        # Normal deşarj ısı üretimi
        q_gen = q_bernardi(I_discharge, tc)

        # İç Kısa Devre (ISC) Anomalisi
        q_isc = 0.0
        if isc_active and t_arr[i] >= isc_start:
            elapsed = t_arr[i] - isc_start
            q_isc = min(40.0, 0.35 * elapsed)

        # Isı akışları
        q_cs = (tc - ts) / R_cs
        q_sp = (ts - tp) / R_sp
        q_pa = (tp - T_amb) / R_pa

        # Sıcaklık güncellemeleri
        T_core[i] = tc + ((q_gen + q_isc - q_cs) / (m_core * cp_core)) * dt
        T_surf[i] = ts + ((q_cs - q_sp) / (m_surf * cp_surf)) * dt
        T_pcm[i] = tp + ((q_sp - q_pa) / (m_pcm * cp_pcm_effective(tp, graphene_ratio))) * dt

    return T_core, T_surf, T_pcm


# ==========================================
# 2. SENARYO A: İÇ KISA DEVRE & ERKEN UYARI (%5 Grafenli Optimum PCM)
# ==========================================
Tc_nom, Ts_nom, Tp_nom = simulate_3node(k_pcm=1.8, graphene_ratio=0.05, isc_active=False)
Tc_fault, Ts_fault, Tp_fault = simulate_3node(k_pcm=1.8, graphene_ratio=0.05, isc_active=True, isc_start=400)

# Standart BMS Alarmı: Yüzey sensörü 60 °C'yi geçtiğinde
bms_indices = np.where(Ts_fault >= 60.0)[0]
t_bms_alarm = t_arr[bms_indices[0]] if len(bms_indices) > 0 else None

# PhaseGuard Erken Uyarı: Dijital ikiz yüzey sapması >= 1.0 °C
residual = Ts_fault - Ts_nom
pg_indices = np.where(residual >= 1.0)[0]
t_pg_alarm = t_arr[pg_indices[0]] if len(pg_indices) > 0 else None

# ==========================================
# 3. SENARYO B: HİBRİT PCM KOMPOZİT OPTİMİZASYONU
# ==========================================
# (İsim, k_pcm [W/mK], grafen kütle oranı)
composites = [
    ("Saf Parafin\n(k=0.2)", 0.2, 0.00),
    ("+%2 Grafen\n(k=0.8)", 0.8, 0.02),
    ("+%5 Grafen\n(k=1.8)", 1.8, 0.05),
    ("+%15 Grafen\n(k=3.5)", 3.5, 0.15),
]

opt_names = []
opt_values = []
for name, k_val, g_ratio in composites:
    tc_res, _, _ = simulate_3node(k_pcm=k_val, graphene_ratio=g_ratio, isc_active=False)
    opt_names.append(name)
    opt_values.append(np.max(tc_res))

# ==========================================
# 4. KONSOL KPI RAPORU
# ==========================================
print("==========================================================")
print("     PHASEGUARD - FAZ 2 (3-NODE) DOĞRULAMA RAPORU         ")
print("==========================================================")
print(f"İç Kısa Devre Başlangıcı     : 400. saniye")
print(f"PhaseGuard Erken Uyarı Anı   : {t_pg_alarm:.0f}. saniye (Çekirdek: {Tc_fault[int(t_pg_alarm)]:.1f} °C)")
if t_bms_alarm:
    lead_time = t_bms_alarm - t_pg_alarm
    print(f"Standart BMS Alarm Anı       : {t_bms_alarm:.0f}. saniye (Çekirdek: {Tc_fault[int(t_bms_alarm)]:.1f} °C)")
    print(f"KAZANILAN ERKEN UYARI SÜRESİ : {lead_time:.0f} saniye daha erken!")
print("----------------------------------------------------------")
print("HİBRİT KOMPOZİT OPTİMİZASYONU (4C Maks. Çekirdek Sıcaklığı):")
for n, v in zip(opt_names, opt_values):
    clean_n = n.replace("\n", " ")
    print(f"  • {clean_n:<28} -> {v:.2f} °C")
print("==========================================================")

# ==========================================
# 5. GRAFİKLER (2 PANEL)
# ==========================================
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5))

# Panel 1: Erken Uyarı Karşılaştırması
ax1.plot(t_arr / 60, Tc_fault, label="Hücre Çekirdek Sıcaklığı (Arızalı)", color="#c0392b", linewidth=2.5)
ax1.plot(t_arr / 60, Ts_fault, label="Hücre Yüzey Sıcaklığı (Sensör)", color="#2980b9", linewidth=2.2)
ax1.plot(t_arr / 60, Ts_nom, label="Dijital İkiz Nominal Yüzey", color="#27ae60", linestyle="--", linewidth=1.8)

ax1.axvline(400 / 60, color="gray", linestyle=":", label="İç Kısa Devre Başlangıcı (400. sn)")
if t_pg_alarm:
    ax1.axvline(t_pg_alarm / 60, color="#8e44ad", linestyle="-.", linewidth=2,
                label=f"PhaseGuard Uyarısı ({t_pg_alarm:.0f}. sn)")
if t_bms_alarm:
    ax1.axvline(t_bms_alarm / 60, color="#e67e22", linestyle="-.", linewidth=2,
                label=f"Standart BMS Uyarısı ({t_bms_alarm:.0f}. sn)")

ax1.set_title("Termal Kaçak Erken Uyarı Performansı", fontsize=12, fontweight="bold")
ax1.set_xlabel("Zaman (Dakika)")
ax1.set_ylabel("Sıcaklık (°C)")
ax1.legend(loc="upper left", fontsize=8.5)
ax1.grid(True, linestyle=":", alpha=0.7)

# Panel 2: Kompozit Optimizasyonu
colors = ["#95a5a6", "#3498db", "#2ecc71", "#e67e22"]
bars = ax2.bar(opt_names, opt_values, color=colors, width=0.55)
ax2.set_title("Hibrit PCM Kompozit Optimizasyonu (4C Deşarj)", fontsize=12, fontweight="bold")
ax2.set_ylabel("Maksimum Çekirdek Sıcaklığı (°C)")
ax2.set_ylim(min(opt_values) - 5, max(opt_values) + 6)
ax2.grid(axis="y", linestyle=":", alpha=0.7)

for bar in bars:
    yval = bar.get_height()
    ax2.text(bar.get_x() + bar.get_width() / 2, yval + 0.5, f"{yval:.1f} °C",
             ha="center", va="bottom", fontweight="bold")

plt.tight_layout()
plt.show()


