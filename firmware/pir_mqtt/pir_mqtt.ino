#include <WiFi.h>
#include <PubSubClient.h>

const char* WIFI_SSID = "Orange-Ahmed";
const char* WIFI_PASS = "0243115292";
const char* MQTT_HOST = "192.168.1.7";
const int   MQTT_PORT = 1883;
const char* MQTT_USER = "esp32";
const char* MQTT_PASS = "CHANGE_ME";
const char* DEVICE_ID = "esp32-01";

const int PIR_PIN = 27;
WiFiClient wifi;
PubSubClient mqtt(wifi);
int lastState = -1;
unsigned long lastBeat = 0;
char topicMotion[64], topicStatus[64];

void connectWiFi() {
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) delay(500);
}

void connectMQTT() {
  while (!mqtt.connected()) {
    // Last Will: broker publishes "offline" if the device drops
    if (mqtt.connect(DEVICE_ID, MQTT_USER, MQTT_PASS, topicStatus, 1, true, "offline")) {
      mqtt.publish(topicStatus, "online", true);
    } else delay(2000);
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIR_PIN, INPUT);
  snprintf(topicMotion, sizeof(topicMotion), "sensors/%s/motion", DEVICE_ID);
  snprintf(topicStatus, sizeof(topicStatus), "sensors/%s/status", DEVICE_ID);
  connectWiFi();
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  delay(30000); // PIR warm-up
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) connectWiFi();
  if (!mqtt.connected()) connectMQTT();
  mqtt.loop();

  int state = digitalRead(PIR_PIN);
  if (state != lastState) {                 // publish on change
    lastState = state;
    mqtt.publish(topicMotion, state ? "1" : "0");
    Serial.println(state ? "Motion" : "Clear");
  }
  if (millis() - lastBeat > 30000) {        // heartbeat every 30s
    lastBeat = millis();
    mqtt.publish(topicMotion, state ? "1" : "0");
  }
  delay(50);
}