/*
 * ESP-01S IoT Isik Kontrol Firmware
 * ===================================
 * Donanim:
 *   - ESP-01S (ESP8266EX)
 *   - BH1750 isik sensoru (I2C)
 *   - Logic-level MOSFET surucu -> 12V LED serit/panel
 *
 * Baglanti:
 *   GPIO0 (SDA) -> BH1750 SDA   (BH1750 modulundeki 4.7k pull-up yeterli)
 *   GPIO2 (SCL) -> BH1750 SCL
 *   GPIO1 (TX)  -> MOSFET gate  (Serial.end() sonrasi PWM olarak kullanilir)
 *   3.3V        -> BH1750 VCC
 *   GND         -> BH1750 GND, MOSFET GND
 *
 * Akis:
 *   1. BH1750'den her saniye lux oku
 *   2. {"isik": <lux>, "ts": <saniye>} JSON'u MQTT'ye publish et
 *   3. iot07/led_command mesajini al: {"led_on": true, "pwm": 200}
 *   4. MOSFET'i analogWrite ile PWM surumu yap
 *
 * Arduino IDE Ayarlari:
 *   Board       : Generic ESP8266 Module
 *   Flash Size  : 1MB (FS:64KB OTA:~470KB)
 *   Upload Speed: 115200
 *   Reset Method: dtr (toggle)  -- ESP-01S USB programmer ile
 *
 * Gerekli kutuphaneler (Library Manager):
 *   - BH1750      by Christopher Laws
 *   - PubSubClient by Nick O'Leary
 *   (ESP8266WiFi ve Wire ESP8266 board paketiyle gelir)
 */

#include <ESP8266WiFi.h>
#include <PubSubClient.h>
#include <Wire.h>
#include <BH1750.h>

// ==================== AYARLAR (duzenle) ====================
const char* WIFI_SSID     = "SENIN_WIFI_SSID";
const char* WIFI_PASS     = "SENIN_WIFI_SIFRESI";
const char* MQTT_SERVER   = "192.168.1.129";   // PC'nin LAN IP'si (ipconfig)
const int   MQTT_PORT     = 1883;
const char* MQTT_CLIENT   = "esp01s_iot07";
const char* TOPIC_TEL     = "iot07/telemetry";
const char* TOPIC_LED     = "iot07/led_command";
const long  PUBLISH_MS    = 1000;             // her 1 saniyede bir

// ==================== PIN TANIMLAMALARI ====================
#define SDA_PIN 0    // GPIO0 -> BH1750 SDA
#define SCL_PIN 2    // GPIO2 -> BH1750 SCL
#define PWM_PIN 1    // GPIO1 (TX pini) -> MOSFET gate

// ==================== GLOBAL DEGISKENLER ====================
WiFiClient   espClient;
PubSubClient mqttClient(espClient);
BH1750       lightMeter;
unsigned long lastPublish = 0;

// ==================== WIFI BAGLANTISI ====================
void connectWiFi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 40) {
    delay(500);
    attempts++;
  }
  // Serial kapatildiktan sonra debug mesaji gonderilemez
}

// ==================== MQTT YENIDEN BAGLANTI ====================
void reconnectMQTT() {
  while (!mqttClient.connected()) {
    if (mqttClient.connect(MQTT_CLIENT)) {
      mqttClient.subscribe(TOPIC_LED);
    } else {
      delay(3000);
    }
  }
}

// ==================== LED KOMUT CALLBACK ====================
/*
 * PC'den gelen JSON: {"led_on": true, "pwm": 200}
 * Manuel parse — ArduinoJson olmadan, RAM tasarrufu icin
 */
void onMqttMessage(char* topic, byte* payload, unsigned int length) {
  // Sadece LED komut topic'ini isle
  if (strcmp(topic, TOPIC_LED) != 0) return;

  // Sabit buffer - VLA kullanma (ESP8266 stack'i sinirli)
  char msg[256];
  if (length >= sizeof(msg)) return;  // asiri uzun mesaji yoksay
  memcpy(msg, payload, length);
  msg[length] = '\0';

  // "pwm" degerini bul ve MOSFET'e uygula
  char* pwmPtr = strstr(msg, "\"pwm\":");
  if (pwmPtr != NULL) {
    int pwm = atoi(pwmPtr + 6);
    if (pwm < 0)   pwm = 0;
    if (pwm > 255) pwm = 255;
    analogWrite(PWM_PIN, pwm);
  }
}

// ==================== TELEMETRI PUBLISH ====================
void publishTelemetry() {
  float lux = lightMeter.readLightLevel();
  if (lux < 0) return;  // sensor okuma hatasi

  char buf[64];
  unsigned long ts = millis() / 1000;
  snprintf(buf, sizeof(buf), "{\"isik\":%.1f,\"ts\":%lu}", lux, ts);
  mqttClient.publish(TOPIC_TEL, buf);
}

// ==================== SETUP ====================
void setup() {
  // I2C: GPIO0=SDA, GPIO2=SCL (ESP8266 icin pin override zorunlu)
  Wire.begin(SDA_PIN, SCL_PIN);
  lightMeter.begin(BH1750::CONTINUOUS_HIGH_RES_MODE);

  connectWiFi();

  // Serial kapatilmadan once MQTT ayarla (broker IP daha once tanimli)
  mqttClient.setServer(MQTT_SERVER, MQTT_PORT);
  mqttClient.setCallback(onMqttMessage);
  mqttClient.setKeepAlive(30);
  mqttClient.setSocketTimeout(5);

  /*
   * GPIO1 (TX pinini) PWM olarak kullanmak icin Serial kapatilmali.
   * Bu noktadan sonra Serial.print() calisMAZ — bu kabul edilebilir.
   */
  Serial.end();
  analogWriteRange(255);
  analogWriteFreq(1000);   // 1 kHz PWM frekansi (LED icin yeterli)
  analogWrite(PWM_PIN, 0); // Baslangilcta LED kapali
}

// ==================== LOOP ====================
void loop() {
  if (!mqttClient.connected()) {
    reconnectMQTT();
  }
  mqttClient.loop();

  unsigned long now = millis();
  if (now - lastPublish >= PUBLISH_MS) {
    lastPublish = now;
    publishTelemetry();
  }
}
