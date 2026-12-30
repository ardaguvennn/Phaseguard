# 🔋 PhaseGuard: Li-Ion Bataryalar İçin Hibrit PCM ve Termal Kaçak Dijital İkizi

**PhaseGuard**, elektrikli araçlar, İHA'lar ve enerji depolama sistemlerindeki lityum-iyon batarya paketlerinde **termal kaçak (thermal runaway)** riskini azaltmak ve **faz değiştiren malzeme (PCM) erime platosu kaynaklı sensör körlüğünü** aşmak için geliştirilmiş malzeme + yazılım hibrit termal yönetim ve erken uyarı platformudur.

👉 **Canlı İnteraktif Web Demosu:** [PhaseGuard Dijital İkizini Tarayıcıda Dene](https://phaseguard.streamlit.app)

---

## 🎯 Temel Problem ve Özgün Değer Önerisi
* **Pasif Soğutma Darboğazı:** Saf parafin bazlı PCM'ler yüksek gizli ısıya sahip olsa da düşük ısıl iletkenlikleri (k ≈ 0.2 W/m·K) nedeniyle yüksek akımlı (4C) deşarjlarda ısıyı hücreden yeterince hızlı çekemez.
* **Erime Platosu Körlüğü:** PCM faz değiştirirken (42–46 °C) yüzey sıcaklığı sabit kalır. Bu sırada hücre çekirdeğinde başlayan bir iç kısa devre (ISC), standart Batarya Yönetim Sistemleri (BMS) tarafından yüzey 60 °C'yi geçene kadar fark edilemez.
* **PhaseGuard Çözümü:** Hibrit **Parafin + %5 Grafen** kompozit optimizasyonunu, 3 düğümlü (Çekirdek–Yüzey–PCM) fizik tabanlı bir **Dijital İkiz Sapma (Residual) Gözlemcisi** ile birleştirerek termal kaçağı yüzey henüz erime platosundayken tespit eder.

---

## 🏗️ Sistem Mimarisi (Girdi – İşlem – Çıktı Akışı)

```mermaid
flowchart LR
    A["21700 Li-Ion Hücre<br/>(Akım I, Ortam T_amb)"] --> B["Fizik Tabanlı Dijital İkiz<br/>(Bernardi + 3-Node Termal Model)"]
    C["Hibrit PCM Katmanı<br/>(Parafin + %5 Grafen)"] --> B
    B --> D["Nominal Yüzey Tahmini<br/>(T_nominal)"]
    E["Hücre Yüzey Sensörü<br/>(T_ölçülen)"] --> F["Sapma (Residual) Motoru<br/>ΔT = T_ölçülen - T_nominal"]
    D --> F
    F -->|"ΔT >= 1.0 °C"| G["🚨 PhaseGuard Erken Uyarı<br/>(BMS'ye 155 sn Erken Müdahale)"]
    F -->|"ΔT < 1.0 °C"| H["✅ Normal Çalışma / İzleme"]
```

---

## 📊 Sayısal Doğrulama Sonuçları (KPI Özeti)
*Test Senaryosu: 21700 Li-Ion Hücre (4.5 Ah), 4C Hızlı Deşarj (18 A), 25 °C Ortam Sıcaklığı, 400. Saniyede İç Kısa Devre Başlangıcı*

| Performans Göstergesi (KPI) | Referans / Standart Sistem | PhaseGuard (%5 Grafen PCM) | Net Kazanç |
| :--- | :---: | :---: | :---: |
| **Normal Deşarj Maks. Çekirdek Sıcaklığı** | 106.8 °C (Hava Soğutma) | **61.5 °C** | **-45.3 °C (%42.4 düşüş)** |
| **Kompozit Isıl Optimizasyonu** | 78.0 °C (Saf Parafin) | **61.5 °C** (k = 1.80 W/m·K) | **-16.5 °C düşüş** |
| **İç Kısa Devre Alarm Zamanı** | 606. saniye (Standart BMS) | **451. saniye** | **155 sn (2.58 dk) daha erken** |
| **Alarm Anındaki Çekirdek Sıcaklığı** | 117.7 °C (Kritik Bölge) | **65.4 °C** (Güvenli Müdahale) | **-52.3 °C daha düşük risk** |

![PhaseGuard Sayısal Doğrulama Grafikleri](faz2sonuc.png)

---

## 📂 Proje Dosya Yapısı
* `app.py` — Streamlit tabanlı canlı etkileşimli Dijital İkiz web arayüzü
* `phaseguard_v2.py` — 3 düğümlü (Çekirdek–Yüzey–PCM) termal model, iç kısa devre erken uyarı algoritması ve kompozit optimizasyon betiği
* `simulation.py` — Faz 1 tek düğümlü Bernardi ısı üretimi ve PCM faz değişim karşılaştırma betiği
* `requirements.txt` — Python bağımlılıkları (`numpy`, `matplotlib`, `streamlit`)
* `faz2sonuc.png` — Sayısal doğrulama ve optimizasyon çıktıları

---

## 🚀 Yerel Kurulum ve Çalıştırma
```bash
pip install -r requirements.txt
streamlit run app.py
```

---

## ⚠️ Bilgilendirme
Bu depo, **PhaseGuard** projesinin sayısal fiziksel doğrulama (TRL 3) prototipini içerir. Sonraki aşamada laboratuvar kalorimetri (DSC) ve gerçek hücre testleriyle deneysel doğrulama planlanmaktadır.





