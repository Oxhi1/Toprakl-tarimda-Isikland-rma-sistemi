# Donanım Bağlantı Dökümanı
## IoT Otonom Işıklandırma — ESP-01S + BH1750 + MOSFET + 12V LED

---

## 1. Malzeme Listesi

| # | Malzeme | Adet | Notlar |
|---|---------|------|--------|
| 1 | ESP-01S modülü (ESP8266EX) | 1 | WiFi + MQTT |
| 2 | ESP-01S USB programlayıcı adaptörü | 1 | Firmware yüklemek için |
| 3 | BH1750 ışık sensörü modülü | 1 | I2C, 3.3V, pull-up dahili |
| 4 | Logic-level MOSFET sürücü modülü | 1 | 3.3V gate ile 12V anahtarlama |
| 5 | 12V beyaz LED şerit (0.5–1 m) veya LED panel | 1 | 12V DC çalışır |
| 6 | 12V 2A veya 3A DC adaptör | 1 | LED güç kaynağı |
| 7 | Breadboard | 1 | Bağlantı için |
| 8 | Erkek–erkek jumper kablo | 1 paket | ESP↔BH1750 |
| 9 | Erkek–dişi jumper kablo | 1 paket | ESP↔breadboard |

---

## 2. ESP-01S Pin Düzeni

```
        ┌─────────────────────────┐
        │   [ Anten ]             │
        │                         │
        │  ┌───┬───┬───┬───┐      │
        │  │GND│ TX│ 5 │ 6 │      │
        │  │   │   │   │   │      │
        │  │ 3 │ 4 │VCC│ 7 │      │
        │  └───┴───┴───┴───┘      │
        └─────────────────────────┘

Numara  Pin Adı     Arduino'daki No   Bu Projede
───────────────────────────────────────────────────────
GND     GND         —                 Ortak GND
TX      TXD/GPIO1   GPIO 1            MOSFET gate (PWM)
3       GPIO2       GPIO 2            BH1750 SCL
4       GPIO0       GPIO 0            BH1750 SDA
VCC     3.3V        —                 BH1750 VCC, 3.3V hattı
5       CH_PD/EN    —                 3.3V'a bağla (ZORUNLU!)
6       RST         —                 10kΩ ile 3.3V'a bağla (veya boş)
7       RXD/GPIO3   GPIO 3            KULLANILMIYOR (boş)
```

> **CH_PD (Enable) pini 3.3V'a bağlanmazsa modül çalışmaz!**
> Breadboard'da 3.3V hattından jumper kablo çek.

---

## 3. Pin Kullanım Gerekçesi

### GPIO1 (TXD) — MOSFET için neden kullanıldı?

ESP-01S'de yalnızca 4 GPIO pini erişilebilir:

| Pin | Normal Fonksiyon | Bu Projede Kullanım |
|-----|-----------------|---------------------|
| GPIO0 | SDA / Boot seçim | BH1750 SDA |
| GPIO2 | SCL / Boot | BH1750 SCL |
| GPIO1 (TXD) | UART TX | MOSFET gate (PWM) — Serial.end() sonrası |
| GPIO3 (RXD) | UART RX | Kullanılmıyor |

Firmware'de `Serial.end()` çağrısı GPIO1'i serbest bırakır ve `analogWrite(1, pwm)` ile PWM sinyali üretilebilir. Bu sırada Serial monitor çalışmaz — üretim ortamında sorun değil.

### Boot sırasında GPIO0 ve GPIO2 HIGH olmalı

BH1750 modülündeki dahili 4.7kΩ pull-up dirençler her iki pini boot sırasında HIGH tutar → Normal boot garantilenir. Ek direnç gerekmez.

---

## 4. Bağlantı Şeması

### 4A — ESP-01S ↔ BH1750

```
ESP-01S         BH1750 Modülü
─────────        ─────────────
GPIO0    ──────  SDA
GPIO2    ──────  SCL
VCC(3.3V)──────  VCC
GND      ──────  GND
                 ADDR ── GND  (I2C adres: 0x23)
```

> BH1750'deki ADDR pini GND'ye bağlı → I2C adresi 0x23 (firmware varsayılanı)
> ADDR pini VCC'ye bağlanırsa adres 0x5C olur — firmware değiştirilmesi gerekir.

### 4B — ESP-01S GPIO1 ↔ MOSFET Modülü

```
ESP-01S         MOSFET Modülü
─────────        ─────────────
GPIO1(TX) ──────  IN (gate sinyal girişi)
GND       ──────  GND
```

### 4C — MOSFET Modülü ↔ LED Şerit ↔ 12V Güç

```
12V Adaptör     MOSFET Modülü      LED Şerit
───────────      ─────────────      ─────────
12V (+) ──────────────────────────  (+) / Kırmızı uç
GND (–) ──────  SOURCE             
                DRAIN ─────────── (–) / Siyah uç (LED katotu)
```

> LED şeridin (+) ucu direkt 12V adaptöre gider.
> LED şeridin (–) ucu MOSFET'in DRAIN girişine gider.
> MOSFET SOURCE → GND (ortak toprak).

### 4C — Güç Dağıtımı

```
12V Adaptör
    │
    ├──── 12V ──── LED şerit (+)
    │
    └──── GND ─── (ortak toprak)
                       │
               ┌───────┼───────────┐
               │                   │
           MOSFET GND          3.3V regulatör / USB programlayıcı
                                   │
                             ESP-01S VCC
                             BH1750 VCC
```

> **ÖNEMLİ:** ESP-01S'e ASLA 12V verme! Yalnızca 3.3V.
> USB programlayıcı takılıyken USB üzerinden 3.3V sağlanır.
> Standalone (programlayıcısız) çalışmak için 12V → 3.3V küçük bir regülatör 
> (AMS1117-3.3 gibi) veya ayrı USB güç kaynağı kullanılabilir.

---

## 5. Tam Breadboard Bağlantı Listesi (Adım Adım)

1. **Breadboard güç rayları kurulumu:**
   - Sol rail: (+) → 3.3V, (–) → GND
   - 12V adaptörü ayrı olarak LED devresine ver

2. **ESP-01S yerleştirme:**
   - ESP-01S'i breadboard ortasına yerleştir
   - `CH_PD` → (+) ray (3.3V) — jumper kablo
   - `VCC` → (+) ray (3.3V) — jumper kablo
   - `GND` → (–) ray — jumper kablo
   - `RST` → 10kΩ direnç ile (+) ray veya boş bırak

3. **BH1750 bağlantısı:**
   - `VCC` → (+) ray (3.3V)
   - `GND` → (–) ray
   - `SDA` → ESP-01S `GPIO0`
   - `SCL` → ESP-01S `GPIO2`
   - `ADDR` → (–) ray (GND) — I2C adres 0x23

4. **MOSFET bağlantısı:**
   - `IN` → ESP-01S `GPIO1 (TXD)`
   - `GND` → (–) ray (ortak GND)
   - `DRAIN` → LED şerit (–) / katot ucu
   - `SOURCE` → (–) ray (GND)

5. **LED şerit bağlantısı:**
   - LED (+) → 12V adaptör (+)
   - LED (–) → MOSFET DRAIN

6. **12V adaptör:**
   - (+) → LED şerit (+)
   - (–) → ortak GND rayı

---

## 6. Test Prosedürü (Donanım Olmadan)

```powershell
# Terminal 1 — Mosquitto broker
& "C:\Program Files\mosquitto\mosquitto.exe" -c "C:\Program Files\mosquitto\mosquitto.conf" -v

# Terminal 2 — Subscriber (AI + DB)
cd C:\Users\fb_02\Desktop\iot\files\iot_proje\iot_proje
python subscriber.py

# Terminal 3 — Simülasyon publisher
python publisher.py
# 100 mesaj sonra LED kararları görünmeye başlar
```

## 7. Test Prosedürü (Gerçek Donanım)

```powershell
# Terminal 1 — Mosquitto
& "C:\Program Files\mosquitto\mosquitto.exe" -c "C:\Program Files\mosquitto\mosquitto.conf" -v

# Terminal 2 — Subscriber
python subscriber.py

# ESP-01S'i güçlendir — otomatik WiFi bağlanır, MQTT publish başlar
# 100 saniye sonra LED kararları gelmeye başlar
# BH1750'yi elinizle kapatın → LED açılmalı
# BH1750'yi güneş ışığına tutun → LED kapanmalı
```

---

## 8. Sık Karşılaşılan Sorunlar

| Sorun | Neden | Çözüm |
|-------|-------|-------|
| ESP-01S boot olmuyor | CH_PD 3.3V'a bağlı değil | CH_PD → 3.3V jumper ekle |
| BH1750 okunmuyor | I2C adresi yanlış | ADDR pinini kontrol et (GND=0x23, VCC=0x5C) |
| LED yanmıyor | MOSFET GND ortak değil | 12V GND ve ESP-01S GND'yi birleştir |
| LED sürekli açık | GPIO1 pull-up | `analogWrite(1, 0)` setup'ta çağrılıyor — boot glitch normaldir |
| Flash yüklenmiyor | GPIO0 LOW değil | Programlayıcıdaki FLASH/PROG düğmesine bas, reset at |

---

## 9. Firmware'deki Pin Tanımları (Referans)

```cpp
#define SDA_PIN 0    // GPIO0 → BH1750 SDA
#define SCL_PIN 2    // GPIO2 → BH1750 SCL  
#define PWM_PIN 1    // GPIO1 (TXD) → MOSFET gate
```

`Wire.begin(0, 2)` — ESP8266'da I2C pin override zorunlu (varsayılan GPIO4/GPIO5'tir).
