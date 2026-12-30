import numpy as np
import matplotlib.pyplot as plt

# ==========================================
# 1. BATARYA HÜCRESİ PARAMETRELERİ (21700 Li-Ion)
# ==========================================
cell_mass = 0.068                  # Hücre kütlesi (kg) -> 68 gram
cell_specific_heat = 1100.0        # Özgül ısı kapasitesi (J / kg·K)
cell_internal_resistance = 0.025   # İç direnç (Ohm) -> 25 mOhm
cell_surface_area = 0.0053         # Yüzey alanı (m^2)
cell_capacity_ah = 4.5             # Nominal kapasite (Ah)
entropic_coefficient = -0.0002     # Entropik katsayı dU/dT (V/K)

# Çalışma Koşulları
ambient_temp = 25.0                # Ortam sıcaklığı (°C)
initial_temp = 25.0                # Başlangıç sıcaklığı (°C)
c_rate = 4.0                       # Deşarj hızı (4C hızlı deşarj)
discharge_current = c_rate * cell_capacity_ah  # Akım (Amper) -> 18 A
convection_coeff = 15.0            # Hava soğutma ısı taşınım katsayısı (W / m^2·K)

# Simülasyon Zaman Ayarları (4C deşarj = 15 dakika = 900 saniye)
total_time = int(3600 / c_rate)    # Toplam süre (saniye)
time_step = 1.0                    # Zaman adımı (saniye)
time_array = np.arange(0, total_time + 1, time_step)

# ==========================================
# 2. HİBRİT PCM KOMPOZİT PARAMETRELERİ (Parafin + %5 Grafen)
# ==========================================
pcm_mass = 0.030                   # Hücre başına PCM kütlesi (kg) -> 30 gram
pcm_specific_heat = 2100.0         # PCM özgül ısısı (J / kg·K)
pcm_latent_heat = 180000.0         # Gizli erime ısısı (J / kg)
pcm_melt_start = 42.0              # Erime başlangıç sıcaklığı (°C)
pcm_melt_end = 46.0                # Erime bitiş sıcaklığı (°C)


def calculate_heat_generation(current, temperature_c):
    """Bernardi denklemi ile hücre içi ısı üretimini (Watt) hesaplar."""
    temperature_k = temperature_c + 273.15
    joule_heating = (current ** 2) * cell_internal_resistance
    reversible_heating = -current * temperature_k * entropic_coefficient
    return joule_heating + reversible_heating


def get_pcm_effective_heat_capacity(temperature_c):
    """
    Efektif Isı Kapasitesi (Effective Heat Capacity) yöntemi.
    PCM erime aralığındayken gizli ısıyı (latent heat) kapasiteye dahil eder.
    """
    if pcm_melt_start <= temperature_c <= pcm_melt_end:
        melt_range = pcm_melt_end - pcm_melt_start
        return pcm_specific_heat + (pcm_latent_heat / melt_range)
    return pcm_specific_heat


def run_simulation():
    # Sıcaklık dizilerini başlat
    temp_air_cooling = np.zeros(len(time_array))
    temp_hybrid_pcm = np.zeros(len(time_array))

    temp_air_cooling[0] = initial_temp
    temp_hybrid_pcm[0] = initial_temp

    for i in range(1, len(time_array)):
        # --- SENARYO 1: Sadece Hava Soğutma ---
        t_prev_air = temp_air_cooling[i - 1]
        q_gen_air = calculate_heat_generation(discharge_current, t_prev_air)
        q_loss_air = convection_coeff * cell_surface_area * (t_prev_air - ambient_temp)

        dT_air = ((q_gen_air - q_loss_air) / (cell_mass * cell_specific_heat)) * time_step
        temp_air_cooling[i] = t_prev_air + dT_air

        # --- SENARYO 2: PhaseGuard Hibrit PCM ---
        t_prev_pcm = temp_hybrid_pcm[i - 1]
        q_gen_pcm = calculate_heat_generation(discharge_current, t_prev_pcm)
        q_loss_pcm = convection_coeff * cell_surface_area * (t_prev_pcm - ambient_temp)

        cp_pcm_eff = get_pcm_effective_heat_capacity(t_prev_pcm)
        total_thermal_mass = (cell_mass * cell_specific_heat) + (pcm_mass * cp_pcm_eff)

        dT_pcm = ((q_gen_pcm - q_loss_pcm) / total_thermal_mass) * time_step
        temp_hybrid_pcm[i] = t_prev_pcm + dT_pcm

    return temp_air_cooling, temp_hybrid_pcm


# ==========================================
# 3. SİMÜLASYONU ÇALIŞTIR VE SONUÇLARI RAPORLA
# ==========================================
temp_air, temp_pcm = run_simulation()

max_temp_air = np.max(temp_air)
max_temp_pcm = np.max(temp_pcm)
temp_reduction_c = max_temp_air - max_temp_pcm
temp_reduction_pct = (temp_reduction_c / max_temp_air) * 100

print("==========================================")
print("   PHASEGUARD - FAZ 1 SİMÜLASYON RAPORU   ")
print("==========================================")
print(f"Deşarj Hızı              : {c_rate}C ({discharge_current:.1f} A)")
print(f"Standart Hava Maks. Sıc. : {max_temp_air:.2f} °C")
print(f"Hibrit PCM Maks. Sıc.    : {max_temp_pcm:.2f} °C")
print(f"Sıcaklık Düşüşü          : -{temp_reduction_c:.2f} °C (%{temp_reduction_pct:.1f} azalma)")
print("==========================================")

# ==========================================
# 4. GRAFİK ÇİZİMİ
# ==========================================
plt.figure(figsize=(10, 6))
plt.plot(time_array / 60, temp_air, label="Standart Hava Soğutma", color="#e74c3c", linewidth=2.5)
plt.plot(time_array / 60, temp_pcm, label="PhaseGuard Hibrit PCM (Parafin + %5 Grafen)", color="#2ecc71", linewidth=2.5)

# Erime platosu ve kritik sıcaklık çizgileri
plt.axhspan(pcm_melt_start, pcm_melt_end, color="#3498db", alpha=0.15, label="PCM Faz Değişimi Platosu (42-46 °C)")
plt.axhline(60.0, color="#f39c12", linestyle="--", linewidth=1.5, label="Güvenli Çalışma Üst Sınırı (60 °C)")

plt.title(f"PhaseGuard Termal Performans Karşılaştırması ({c_rate}C Hızlı Deşarj)", fontsize=13, fontweight="bold")
plt.xlabel("Zaman (Dakika)", fontsize=11)
plt.ylabel("Batarya Sıcaklığı (°C)", fontsize=11)
plt.legend(loc="upper left")
plt.grid(True, linestyle=":", alpha=0.7)
plt.tight_layout()
plt.show()
