#include <WiFi.h>
#include <PubSubClient.h>
#include "secrets.h"

const int PIR_PIN = 27;
WiFiClient wifi;
PubSubClient mqtt(wifi);
int lastState = -1;
unsigned long motionCount = 0;
unsigned long lastBeat = 0;
char topicMotion[64], topicStatus[64];

void connectWiFi() {
  Serial.printf("Connecting to Wi-Fi: %s\n", WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) delay(500);
  Serial.printf("Wi-Fi connected; IP: %s\n", WiFi.localIP().toString().c_str());
}

void connectMQTT() {
  while (!mqtt.connected()) {
    Serial.printf("Connecting to MQTT broker %s:%d\n", MQTT_HOST, MQTT_PORT);
    // Last Will: broker publishes "offline" if the device drops
    if (mqtt.connect(DEVICE_ID, MQTT_USER, MQTT_PASS, topicStatus, 1, true, "offline")) {
      mqtt.publish(topicStatus, "online", true);
      Serial.println("MQTT connected");
    } else {
      Serial.printf("MQTT connection failed, state=%d; retrying\n", mqtt.state());
      delay(2000);
    }
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIR_PIN, INPUT);
  snprintf(topicMotion, sizeof(topicMotion), "sensors/%s/motion", DEVICE_ID);
  snprintf(topicStatus, sizeof(topicStatus), "sensors/%s/status", DEVICE_ID);
  connectWiFi();
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  Serial.println("Warming up PIR sensor for 30 seconds");
  delay(30000); // PIR warm-up
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) connectWiFi();
  if (!mqtt.connected()) connectMQTT();
  mqtt.loop();

  int state = digitalRead(PIR_PIN);
  if (state != lastState) {
  lastState = state;

  if (state == HIGH) {
    motionCount++;

    Serial.printf(
      "MOTION DETECTED | Total detections: %lu\n",
      motionCount
    );
  } else {
    Serial.printf(
      "CLEAR | Total detections: %lu\n",
      motionCount
    );
  }

  mqtt.publish(topicMotion, state ? "1" : "0");
}
  if (millis() - lastBeat > 30000) {        // heartbeat every 30s
    lastBeat = millis();
    mqtt.publish(topicMotion, state ? "1" : "0");
  }
  delay(50);
}