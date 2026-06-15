"""
Subscriber + Veritabanı Yazıcı + YZ Tahmin Entegrasyonu
=========================================================
1. iot07/telemetry topic'ini dinler (ESP-01S + BH1750'den gelen gerçek ışık verisi)
2. Gelen JSON'u doğrular
3. SQLite veritabanına yazar
4. Son 100 ölçümü rolling buffer'da tutar
5. Buffer dolunca predict_next_lux() ile 101. tahmini yapar
6. decide_led() ile LED kararı üretir, iot07/led_command topic'ine gönderir
"""

import json
import sqlite3
import os
from collections import deque
from datetime import datetime, timezone
import paho.mqtt.client as mqtt
from ai_engine import predict_next_lux, decide_led
from plant_profiles import get_profile

# ==================== KONFİGÜRASYON ====================
BROKER_HOST = "localhost"
BROKER_PORT = 1883
TAKIM_NO = "iot07"
TELEMETRY_TOPIC = f"{TAKIM_NO}/telemetry"
LED_COMMAND_TOPIC = f"{TAKIM_NO}/led_command"
DB_PATH = os.path.join(os.path.dirname(__file__), "telemetry.db")
SELECTED_PLANT = "marul"   # marul / nane / fesleğen
ROLLING_WINDOW = 100       # tahmin için gereken minimum ölçüm sayısı


# ==================== VERİTABANI ====================
class TelemetryDatabase:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_schema()

    def _init_schema(self):
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS telemetry (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                isik        REAL    NOT NULL,
                timestamp   TEXT    NOT NULL,
                received_at TEXT    DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS led_decisions (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                predicted_isik  REAL,
                led_on          INTEGER,
                pwm             INTEGER,
                sebep           TEXT,
                created_at      TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cur.execute(
            "CREATE INDEX IF NOT EXISTS idx_telemetry_ts ON telemetry(received_at)"
        )
        conn.commit()
        conn.close()

    def insert_telemetry(self, isik: float, timestamp: str):
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO telemetry (isik, timestamp) VALUES (?, ?)",
            (isik, timestamp)
        )
        conn.commit()
        conn.close()

    def insert_decision(self, predicted_isik: float, decision: dict):
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO led_decisions (predicted_isik, led_on, pwm, sebep)
            VALUES (?, ?, ?, ?)
        """, (predicted_isik,
              int(decision["led_on"]),
              decision["pwm"],
              decision["sebep"]))
        conn.commit()
        conn.close()


# ==================== VERİ DOĞRULAMA ====================
def validate_payload(payload: dict) -> tuple:
    """ESP-01S'den gelen JSON'u doğrular: {"isik": float, "ts": int}"""
    isik = payload.get("isik")
    if isik is None:
        return False, "Eksik alan: isik"
    if not isinstance(isik, (int, float)) or not (0 <= isik <= 120000):
        return False, f"Işık aralık dışı: {isik}"
    return True, "OK"


# ==================== MQTT SUBSCRIBER ====================
class TelemetrySubscriber:
    def __init__(self, broker_host: str, broker_port: int, plant: str):
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.db = TelemetryDatabase(DB_PATH)
        self.profile = get_profile(plant)
        self.light_buffer = deque(maxlen=ROLLING_WINDOW)
        self.message_count = 0
        self.error_count = 0
        self.last_led_on = None  # son gönderilen LED durumu (değişince publish eder)

        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"subscriber_{TAKIM_NO}"
        )
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_disconnect = self._on_disconnect
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)

    def _on_connect(self, client, _userdata, _flags, rc, _properties=None):
        if rc == 0:
            print(f"[Subscriber] Broker'a baglandi")
            client.subscribe(TELEMETRY_TOPIC, qos=1)
            print(f"[Subscriber] Dinleniyor : {TELEMETRY_TOPIC}")
            print(f"[Subscriber] LED topic  : {LED_COMMAND_TOPIC}")
            print(f"[Subscriber] Bitki      : {self.profile['isim']}")
            print(f"[Subscriber] Buffer     : {ROLLING_WINDOW} olcum bekleniyor\n")
        else:
            print(f"[Subscriber] Baglanti hatasi: {rc}")

    def _on_disconnect(self, _client, _userdata, _flags, rc, _properties=None):
        print(f"[Subscriber] Baglanti koptu (rc={rc})")

    def _on_message(self, _client, _userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except json.JSONDecodeError as e:
            self.error_count += 1
            print(f"[Subscriber] Gecersiz JSON: {e}")
            return

        ok, reason = validate_payload(payload)
        if not ok:
            self.error_count += 1
            print(f"[Subscriber] Anomali: {reason}")
            return

        isik = float(payload["isik"])
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        self.db.insert_telemetry(isik, timestamp)
        self.message_count += 1
        self.light_buffer.append(isik)

        if len(self.light_buffer) == ROLLING_WINDOW:
            try:
                predicted = predict_next_lux(list(self.light_buffer))
                decision = decide_led(predicted, self.profile)
                self.db.insert_decision(predicted, decision)

                # Sadece durum değiştiğinde MQTT gönder (ESP'yi her saniye flood'lama)
                if decision["led_on"] != self.last_led_on:
                    self.last_led_on = decision["led_on"]
                    led_command = {
                        "led_on": decision["led_on"],
                        "pwm": decision["pwm"],
                        "timestamp": timestamp,
                    }
                    self.client.publish(
                        LED_COMMAND_TOPIC, json.dumps(led_command), qos=1
                    )
                    durum = "ACIK" if decision["led_on"] else "KAPALI"
                    print(
                        f"[#{self.message_count:04d}] "
                        f"Isik: {isik:7.0f} lux  |  "
                        f"Tahmin: {predicted:7.0f} lux  |  "
                        f"LED {durum}  PWM: {decision['pwm']:3d}  *** KOMUT GONDERILDI ***"
                    )
                else:
                    durum = "ACIK" if decision["led_on"] else "KAPALI"
                    print(
                        f"[#{self.message_count:04d}] "
                        f"Isik: {isik:7.0f} lux  |  "
                        f"Tahmin: {predicted:7.0f} lux  |  "
                        f"LED {durum}  PWM: {decision['pwm']:3d}"
                    )
            except Exception as e:
                self.error_count += 1
                print(f"[#{self.message_count:04d}] AI HATA: {e}")
        else:
            kalan = ROLLING_WINDOW - len(self.light_buffer)
            print(
                f"[#{self.message_count:04d}] "
                f"Isik: {isik:7.0f} lux  |  "
                f"Buffer dolduruluyor ({kalan} kaldi...)"
            )

    def connect(self):
        print(
            f"[Subscriber] Baglaniliyor: "
            f"{self.broker_host}:{self.broker_port}"
        )
        self.client.connect(self.broker_host, self.broker_port, keepalive=60)

    def run(self):
        try:
            self.client.loop_forever()
        except KeyboardInterrupt:
            print(
                f"\n[Subscriber] Toplam {self.message_count} mesaj islendi, "
                f"{self.error_count} hata."
            )
            self.client.disconnect()


# ==================== ENTRY POINT ====================
if __name__ == "__main__":
    sub = TelemetrySubscriber(BROKER_HOST, BROKER_PORT, SELECTED_PLANT)
    sub.connect()
    sub.run()
