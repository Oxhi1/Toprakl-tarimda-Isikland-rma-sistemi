"""
Yerel MQTT Broker (amqtt tabanlı) — FALLBACK
==============================================
TERCIH EDILEN: Mosquitto'yu Windows'a kurun ve calistirin.

=== Mosquitto Windows Kurulumu ===
1. https://mosquitto.org/download/ → Windows 64-bit installer indir ve kur

2. C:\Program Files\mosquitto\mosquitto.conf dosyasi olustur:
       listener 1883 0.0.0.0
       allow_anonymous true

3. Windows Firewall'da port 1883'u ac (Admin PowerShell):
       netsh advfirewall firewall add rule name="Mosquitto MQTT" `
             dir=in action=allow protocol=TCP localport=1883

4. PC'nin LAN IP'sini bul (firmware.ino'ya yazilacak):
       ipconfig
       → "IPv4 Address" satirini not al (ornek: 192.168.1.105)

5. Mosquitto'yu calistir:
       "C:\Program Files\mosquitto\mosquitto.exe" -c "C:\Program Files\mosquitto\mosquitto.conf" -v

6. Test (ayri terminal):
       mosquitto_sub -h localhost -t iot07/# -v

Bu Python broker yalnizca Mosquitto kurulamayan durumlarda kullanilabilir.
"""

import asyncio
import logging
from amqtt.broker import Broker

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(message)s')

BROKER_CONFIG = {
    "listeners": {
        "default": {
            "type": "tcp",
            "bind": "0.0.0.0:1883",
            "max_connections": 100,
        },
    },
    "sys_interval": 20,
    "auth": {
        "allow-anonymous": True,
    },
    "topic-check": {
        "enabled": False,
    },
}


async def start_broker():
    broker = Broker(BROKER_CONFIG)
    await broker.start()
    print("=" * 60)
    print("  MQTT Broker çalışıyor: tcp://0.0.0.0:1883")
    print("  Anonim bağlantıya izin veriliyor")
    print("  Ctrl+C ile durdurun")
    print("=" * 60)
    try:
        # Sonsuza kadar dinle
        while True:
            await asyncio.sleep(60)
    except KeyboardInterrupt:
        await broker.shutdown()


if __name__ == "__main__":
    try:
        asyncio.run(start_broker())
    except KeyboardInterrupt:
        print("\n[Broker] Kapatıldı.")
