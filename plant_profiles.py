"""
Bitki Profilleri - Her bitki türü için optimal yetiştirme parametreleri
YZ karar motoru bu profilleri kullanarak LED kontrolü yapar
"""

PLANT_PROFILES = {
    "marul": {
        "isim": "Marul (Lactuca sativa)",
        "isik_min_lux": 8000,
        "isik_max_lux": 17000,
        "isik_optimum_lux": 12000,
        "gunluk_isik_saati": 14,
        "sicaklik_min": 15,
        "sicaklik_max": 22,
        "nem_min": 50,
        "nem_max": 70,
        "led_max_pwm": 200,  # 0-255 arası
        "aciklama": "Serin sever, yumuşak ışık tercih eder"
    },
    "nane": {
        "isim": "Nane (Mentha)",
        "isik_min_lux": 10000,
        "isik_max_lux": 25000,
        "isik_optimum_lux": 18000,
        "gunluk_isik_saati": 16,
        "sicaklik_min": 18,
        "sicaklik_max": 25,
        "nem_min": 55,
        "nem_max": 75,
        "led_max_pwm": 230,
        "aciklama": "Orta yoğun ışık, nemli ortam ister"
    },
    "fesleğen": {
        "isim": "Fesleğen (Ocimum basilicum)",
        "isik_min_lux": 15000,
        "isik_max_lux": 30000,
        "isik_optimum_lux": 22000,
        "gunluk_isik_saati": 16,
        "sicaklik_min": 20,
        "sicaklik_max": 28,
        "nem_min": 40,
        "nem_max": 65,
        "led_max_pwm": 255,
        "aciklama": "Yoğun ışık ve sıcaklık sever"
    }
}


def get_profile(plant_name: str) -> dict:
    """Bitki adına göre profili döndürür"""
    return PLANT_PROFILES.get(plant_name.lower(), PLANT_PROFILES["marul"])


def list_plants() -> list:
    """Mevcut bitki listesini döndürür"""
    return list(PLANT_PROFILES.keys())
