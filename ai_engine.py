"""
YZ Tahmin Motoru (AI Prediction Engine)
========================================
Son 100 ışık ölçümünden doğrusal regresyon ile bir sonraki (101.) ölçümü
tahmin eder ve tahmine göre LED açma/kapatma kararı verir.

Akış:
    100 ölçüm biriktirilir → LinearRegression fit → 101. tahmin
    tahmin < profil.min_lux  →  LED ON (yeterli doğal ışık olmayacak)
    tahmin >= profil.min_lux →  LED OFF
"""

import numpy as np
from sklearn.linear_model import LinearRegression
from plant_profiles import get_profile


def predict_next_lux(readings: list) -> float:
    """
    Son N ölçümden bir sonraki ışık değerini tahmin eder.

    Args:
        readings: Eskiden yeniye sıralı lux değerleri listesi (en az 2 eleman)
    Returns:
        Tahmini lux değeri (negatif olamaz)
    """
    X = np.arange(len(readings)).reshape(-1, 1)
    y = np.array(readings, dtype=float)
    model = LinearRegression()
    model.fit(X, y)
    predicted = model.predict([[len(readings)]])[0]
    return float(max(0.0, predicted))


def decide_led(predicted_lux: float, plant_profile: dict) -> dict:
    """
    Tahmin edilen ışık değerine ve bitki profiline göre LED kararı üretir.

    Args:
        predicted_lux: predict_next_lux() çıktısı
        plant_profile: plant_profiles.get_profile() ile alınan sözlük
    Returns:
        {"led_on": bool, "pwm": int (0-255), "sebep": str}
    """
    min_lux = plant_profile["isik_min_lux"]
    optimum_lux = plant_profile["isik_optimum_lux"]
    max_pwm = plant_profile["led_max_pwm"]

    if predicted_lux >= optimum_lux:
        led_on = False
        pwm = 0
        sebep = (f"Tahmin yeterli "
                 f"({predicted_lux:.0f} lux >= optimum {optimum_lux})")
    elif predicted_lux >= min_lux:
        eksiklik = (optimum_lux - predicted_lux) / optimum_lux
        pwm = int(max_pwm * 0.4 * eksiklik)
        led_on = True
        sebep = (f"Tahmin hafif eksik "
                 f"({predicted_lux:.0f} lux, min {min_lux})")
    elif predicted_lux >= 1000:
        pwm = int(max_pwm * 0.7)
        led_on = True
        sebep = f"Tahmin yetersiz ({predicted_lux:.0f} lux)"
    else:
        pwm = max_pwm
        led_on = True
        sebep = f"Tahmin karanlık ({predicted_lux:.0f} lux)"

    return {
        "led_on": led_on,
        "pwm": max(0, min(255, pwm)),
        "sebep": sebep,
    }


# ---------- TEST ----------
if __name__ == "__main__":
    import random

    profile = get_profile("marul")
    # Karanlıktan aydınlığa geçiş simülasyonu
    readings = [max(0, 500 + i * 100 + random.gauss(0, 50)) for i in range(100)]
    tahmin = predict_next_lux(readings)
    karar = decide_led(tahmin, profile)

    print(f"Son 5 ölçüm : {[f'{r:.0f}' for r in readings[-5:]]}")
    print(f"Tahmin (101.): {tahmin:.0f} lux")
    print(f"LED Durumu   : {'AÇIK' if karar['led_on'] else 'KAPALI'} | "
          f"PWM: {karar['pwm']}/255")
    print(f"Sebep        : {karar['sebep']}")
