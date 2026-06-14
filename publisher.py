"""
Publisher (Simulasyon) — DEPRECATED
=====================================
Bu dosya gercek donanim ile degistirilmistir.
Gercek sistem: ESP-01S + BH1750 sensoru, iot07/telemetry topic'ine publish eder.
Bkz: esp01s_firmware/firmware.ino

Bu dosya yalnizca donanim olmadan yazilim testi icin kullanilabilir.
Payload formati gercek ESP-01S ciktisinla uyumlu hale getirilmistir:
    {"isik": <float>, "ts": <int>}
"""

import json
import time
import math
import random
import paho.mqtt.client as mqtt

# ==================== KONFİGÜRASYON ====================
BROKER_HOST = "localhost"
BROKER_PORT = 1883
TAKIM_NO = "iot07"
TOPIC = f"{TAKIM_NO}/telemetry"
SENSOR_ID = "sim_esp01s"
PUBLISH_INTERVAL = 1.0  # saniye (gercek ESP-01S ile ayni hiz)

# ==================== SENSÖR SİMÜLASYONU ====================
class SensorSimulator:
    """
    Gerçekçi sensör verisi üretir:
    - Işık: gün/gece döngüsünü taklit eden sinüs dalgası + gürültü
    - Sıcaklık: gün boyunca yumuşak değişim
    - Nem: sıcaklıkla ters korelasyonlu
    """
    
    def __init__(self, start_hour: float = 7.0):
        self.start_time = time.time()
        self.start_hour = start_hour  # Simülasyona başlanacak sera saati
        # 1 gercek saniye = 1 simule dakika
        # 100 saniye gercek = ~1.67 saat simule → isik yavasca degisir
        # Bu sayede LinearRegression anlamli trend bulur (gercek donanimla ayni davranis)
        self.time_scale = 60.0
        
    def _simulated_hour(self) -> float:
        """0-24 arası simüle edilmiş saat"""
        elapsed = time.time() - self.start_time
        sim_hours = (self.start_hour + elapsed * self.time_scale / 3600.0) % 24
        return sim_hours
    
    def read_light(self) -> float:
        """LDR/BH1750 ışık verisi (lux) - gün-gece döngüsü"""
        hour = self._simulated_hour()
        # Gündüz (6:00-18:00) sinüs eğrisi ile pik öğlen
        if 6 <= hour <= 18:
            normalized = (hour - 6) / 12.0  # 0-1 arası
            base_lux = 25000 * math.sin(normalized * math.pi)
        else:
            base_lux = random.uniform(50, 300)  # Gece - ay ışığı
        
        # Sensör gürültüsü (±%5)
        noise = random.gauss(0, base_lux * 0.05)
        lux = max(0, base_lux + noise)
        return round(lux, 2)
    
    def read_temperature(self) -> float:
        """DHT22 sıcaklık (°C) - gündüz daha sıcak"""
        hour = self._simulated_hour()
        # 18-28 °C arası gün döngüsü
        base_temp = 23 + 5 * math.sin((hour - 6) / 24.0 * 2 * math.pi)
        noise = random.gauss(0, 0.3)
        return round(base_temp + noise, 2)
    
    def read_humidity(self) -> float:
        """DHT22 nem (%) - sıcaklıkla ters korelasyon"""
        hour = self._simulated_hour()
        base_humidity = 65 - 10 * math.sin((hour - 6) / 24.0 * 2 * math.pi)
        noise = random.gauss(0, 1.5)
        humidity = max(30, min(90, base_humidity + noise))
        return round(humidity, 2)
    
    def read_all(self) -> dict:
        """Tüm sensör değerlerini oku"""
        return {
            "sicaklik": self.read_temperature(),
            "nem": self.read_humidity(),
            "isik": self.read_light()
        }


# ==================== MQTT PUBLISHER ====================
class TelemetryPublisher:
    def __init__(self, broker_host: str, broker_port: int, topic: str):
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.topic = topic
        self.sensor = SensorSimulator()
        # paho-mqtt v2 API
        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"publisher_{SENSOR_ID}"
        )
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self._setup_reconnect()
        
    def _setup_reconnect(self):
        """Otomatik yeniden bağlanma (risk analizi gereği)"""
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)
    
    def _on_connect(self, client, userdata, flags, rc, properties=None):
        if rc == 0:
            print(f"[Publisher] ✓ Broker'a bağlanıldı: {self.broker_host}:{self.broker_port}")
            print(f"[Publisher] Yayın topic'i: {self.topic}")
        else:
            print(f"[Publisher] ✗ Bağlantı hatası, kod={rc}")
    
    def _on_disconnect(self, client, userdata, flags, rc, properties=None):
        print(f"[Publisher] ! Bağlantı koptu (rc={rc}), yeniden bağlanılıyor...")
    
    def connect(self):
        print(f"[Publisher] Broker'a bağlanılıyor: {self.broker_host}:{self.broker_port}")
        self.client.connect(self.broker_host, self.broker_port, keepalive=60)
        self.client.loop_start()
        time.sleep(1)
    
    def publish_telemetry(self):
        """Gercek ESP-01S formatinda JSON publish eder: {"isik": float, "ts": int}"""
        values = self.sensor.read_all()
        payload = {
            "isik": values["isik"],
            "ts": int(time.time()),
        }
        json_payload = json.dumps(payload)
        result = self.client.publish(self.topic, json_payload, qos=1)
        if result.rc == mqtt.MQTT_ERR_SUCCESS:
            print(f"[Publisher/SIM] Isik: {values['isik']:.0f} lux")
        else:
            print(f"[Publisher/SIM] Yayin hatasi, rc={result.rc}")
    
    def run(self, interval: float):
        """Periyodik veri yayınlama döngüsü"""
        try:
            while True:
                self.publish_telemetry()
                time.sleep(interval)
        except KeyboardInterrupt:
            print("\n[Publisher] Kapatılıyor...")
            self.client.loop_stop()
            self.client.disconnect()


# ==================== ENTRY POINT ====================
if __name__ == "__main__":
    publisher = TelemetryPublisher(BROKER_HOST, BROKER_PORT, TOPIC)
    publisher.connect()
    print(f"[Publisher] {PUBLISH_INTERVAL}sn aralıkla veri yayınlanıyor (Ctrl+C ile durdur)")
    publisher.run(PUBLISH_INTERVAL)
