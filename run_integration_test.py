"""
Entegrasyon Testi - Tüm sistemi tek script'te çalıştırır
=========================================================
Broker, Publisher ve Subscriber'ı aynı process içinde threading ile
başlatır, ~30 saniye veri akışı sağlar, sonra dashboard'u oluşturur.

NOT: Üretim kullanımında her bileşen ayrı terminalde çalıştırılmalıdır.
Bu script sadece sistemin uçtan uca doğru çalıştığını göstermek içindir.
"""

import asyncio
import threading
import time
import os
import sys
from amqtt.broker import Broker

# Aynı dizinden modülleri import et
sys.path.insert(0, os.path.dirname(__file__))

# Test öncesi eski veritabanını sil
DB_PATH = os.path.join(os.path.dirname(__file__), "telemetry.db")
if os.path.exists(DB_PATH):
    os.remove(DB_PATH)
    print(f"[Test] Eski veritabanı silindi.")


# ==================== BROKER THREAD ====================
def run_broker_in_thread():
    """asyncio broker'ı kendi event loop'unda çalıştırır"""
    config = {
        "listeners": {"default": {"type": "tcp", "bind": "0.0.0.0:1883"}},
        "auth": {"allow-anonymous": True},
    }
    
    async def _start():
        broker = Broker(config)
        await broker.start()
        print("[Test/Broker] ✓ Çalışıyor: tcp://0.0.0.0:1883")
        # 60 sn aktif kal
        await asyncio.sleep(60)
        await broker.shutdown()
    
    asyncio.run(_start())


# ==================== ANA TEST ====================
def main():
    print("=" * 70)
    print("  IoT SİSTEMİ UÇTAN UCA ENTEGRASYON TESTİ")
    print("=" * 70)
    
    # 1) Broker'ı thread'de başlat
    broker_thread = threading.Thread(target=run_broker_in_thread, daemon=True)
    broker_thread.start()
    time.sleep(2)  # broker'ın bağlanmaya hazır olmasını bekle
    
    # 2) Subscriber'ı thread'de başlat
    from subscriber import TelemetrySubscriber
    subscriber = TelemetrySubscriber("127.0.0.1", 1883, "fesleğen")
    subscriber.connect()
    sub_thread = threading.Thread(target=subscriber.client.loop_forever, daemon=True)
    sub_thread.start()
    time.sleep(2)
    
    # 3) Publisher'ı thread'de başlat
    from publisher import TelemetryPublisher
    publisher = TelemetryPublisher("127.0.0.1", 1883, "takim_07/telemetry")
    publisher.connect()
    
    # Hızlı veri için 1 sn aralıkla 30 saniye yayınla
    print("\n" + "=" * 70)
    print("  30 SANİYE BOYUNCA VERİ AKIŞI")
    print("=" * 70 + "\n")
    
    end_time = time.time() + 30
    pub_count = 0
    while time.time() < end_time:
        publisher.publish_telemetry()
        pub_count += 1
        time.sleep(1)
    
    # Subscriber'ın son mesajları işlemesi için bekle
    time.sleep(2)
    
    print("\n" + "=" * 70)
    print(f"  TEST TAMAMLANDI - {pub_count} mesaj yayınlandı, "
          f"{subscriber.message_count} mesaj işlendi")
    print(f"  Hata sayısı: {subscriber.error_count}")
    print("=" * 70 + "\n")
    
    # 4) Dashboard üret
    from dashboard import build_dashboard
    build_dashboard()


if __name__ == "__main__":
    main()
