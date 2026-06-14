# 🌱 Topraklı Tarımda Otonom Işıklandırma Yönetim Sistemi

Gerçek donanım tabanlı IoT projesi. ESP-01S + BH1750 ışık sensörü ile sera ortamındaki ışığı ölçer, MQTT üzerinden PC'ye iletir, yapay zeka son 100 ölçümden bir sonraki ışık değerini tahmin ederek LED'i otomatik kontrol eder.

---

## Mimari

```
[ESP-01S + BH1750]
       │  WiFi → MQTT (iot07/telemetry)
       ▼
[PC: Mosquitto Broker :1883]
       │
       ▼
[PC: subscriber.py]
  → SQLite veritabanına yaz
  → 100 ölçüm rolling buffer
  → LinearRegression → 101. tahmini yap
  → LED kararı üret → MQTT publish
       │  MQTT (iot07/led_command)
       ▼
[ESP-01S + MOSFET + 12V LED]
```

---

## Donanım

| Malzeme | Açıklama |
|---------|----------|
| ESP-01S (ESP8266EX) | WiFi + MQTT istemci |
| BH1750 ışık sensörü | I2C, 3.3V, 1–65535 lux |
| Logic-level MOSFET sürücü | 3.3V gate ile 12V LED anahtarlama |
| 12V LED şerit / panel | Sera aydınlatması |
| 12V 2A–3A adaptör | LED güç kaynağı |
| ESP-01S USB programlayıcı | Firmware yükleme |

### Pin Bağlantıları

```
ESP-01S         BH1750          MOSFET
────────        ──────          ──────
GPIO0    ──────  SDA
GPIO2    ──────  SCL
3.3V     ──────  VCC
GND      ──────  GND
GPIO1(TX)────────────────────── IN (gate)
CH_PD    → 3.3V (ZORUNLU)
```

> Detaylı bağlantı şeması için [BAGLANTI_DOKUMANI.md](BAGLANTI_DOKUMANI.md)

---

## Yapay Zeka Mantığı

```
Son 100 ışık ölçümü (1 sn aralıklı)
        │
        ▼
  LinearRegression.fit(X=[0..99], y=lux_values)
        │
        ▼
  predict(X=100) → tahmini 101. lux değeri
        │
        ├── tahmin < bitki_min_lux  →  LED AÇIK  (PWM oransal)
        └── tahmin ≥ bitki_min_lux  →  LED KAPALI
```

İlk 100 ölçüm birikene kadar LED kapalı kalır (warm-up ~100 saniye).

### Desteklenen Bitki Profilleri

| Bitki | Min Lux | Optimum Lux | Max PWM |
|-------|---------|-------------|---------|
| Marul | 8.000 | 12.000 | 200/255 |
| Nane | 10.000 | 18.000 | 230/255 |
| Fesleğen | 15.000 | 22.000 | 255/255 |

---

## Kurulum

### Gereksinimler

- Python 3.10+
- Arduino IDE (firmware için)
- Mosquitto MQTT Broker

### 1. Python Bağımlılıklarını Kur

```bash
pip install -r requirements.txt
```

### 2. Mosquitto Kur (Windows)

[mosquitto.org/download](https://mosquitto.org/download/) adresinden Windows 64-bit installer indir.

`C:\Program Files\mosquitto\mosquitto.conf` dosyası oluştur:

```
listener 1883 0.0.0.0
allow_anonymous true
```

Firewall kuralı ekle (Admin PowerShell):

```powershell
netsh advfirewall firewall add rule name="Mosquitto MQTT" dir=in action=allow protocol=TCP localport=1883
```

### 3. Firmware'i Derle ve Yükle

Arduino IDE'de gerekli kütüphaneleri kur (Library Manager):
- `BH1750` by Christopher Laws
- `PubSubClient` by Nick O'Leary

ESP8266 board paketini ekle (Boards Manager URL):
```
http://arduino.esp8266.com/stable/package_esp8266com_index.json
```

`esp01s_firmware/firmware.ino` dosyasını aç, bu alanları düzenle:

```cpp
const char* WIFI_SSID   = "WIFI_ADINIZ";
const char* WIFI_PASS   = "WIFI_SIFRENIZ";
const char* MQTT_SERVER = "192.168.X.X";  // PC'nin LAN IP'si
```

PC'nin IP'sini bulmak için:
```powershell
ipconfig
# IPv4 Address satırını not al
```

Arduino IDE Board Ayarları:
```
Board       : Generic ESP8266 Module
Flash Size  : 1MB
Upload Speed: 115200
Reset Method: dtr (toggle)
```

`subscriber.py` içindeki `SELECTED_PLANT` değişkenini bitkine göre ayarla:

```python
SELECTED_PLANT = "marul"   # marul / nane / fesleğen
```

---

## Çalıştırma

**3 ayrı terminal penceresi aç:**

**Terminal 1 — Broker:**
```powershell
& "C:\Program Files\mosquitto\mosquitto.exe" -c "C:\Program Files\mosquitto\mosquitto.conf" -v
```

**Terminal 2 — Subscriber (AI + Veritabanı):**
```powershell
python subscriber.py
```

**Terminal 3 — Gerçek donanım yoksa simülasyon:**
```powershell
python publisher.py
```

> Gerçek donanım kullanıyorsan Terminal 3'e gerek yok — ESP-01S açılınca otomatik bağlanır.

### İlk çalıştırmada veya veritabanı hatası alırsan

```powershell
Remove-Item telemetry.db -ErrorAction SilentlyContinue
```

### Dashboard oluştur

```powershell
python dashboard.py
# dashboard.png dosyası üretilir
```

---

## Proje Yapısı

```
📁 iot_proje/
├── 📄 subscriber.py          # MQTT subscriber + SQLite + AI karar motoru
├── 📄 ai_engine.py           # LinearRegression tahmin motoru
├── 📄 plant_profiles.py      # Bitki profilleri (marul/nane/fesleğen)
├── 📄 publisher.py           # Simülasyon publisher (donanım test için)
├── 📄 broker.py              # Python MQTT broker (Mosquitto yoksa)
├── 📄 dashboard.py           # Veri görselleştirme (PNG çıktı)
├── 📄 requirements.txt       # Python bağımlılıkları
├── 📄 BAGLANTI_DOKUMANI.md   # Donanım bağlantı şeması
├── 📁 esp01s_firmware/
│   └── 📄 firmware.ino       # ESP-01S Arduino kodu
└── 📄 telemetry.db           # SQLite veritabanı (otomatik oluşur)
```

---

## Veri Akışı

```json
// ESP-01S → PC  (iot07/telemetry)
{"isik": 12500.0, "ts": 3742}

// PC → ESP-01S  (iot07/led_command)
{"led_on": true, "pwm": 178, "timestamp": "2025-01-01T12:00:00Z"}
```

---

## Kurs

BLM-0482 Nesnelerin İnterneti — Takım 07
