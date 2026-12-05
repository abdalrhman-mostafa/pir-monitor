import os, time
import paho.mqtt.client as mqtt
from prometheus_client import start_http_server, Gauge, Counter

MQTT_HOST = os.getenv("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER")
MQTT_PASS = os.getenv("MQTT_PASS")

motion_state = Gauge("pir_motion_state", "1 if motion detected", ["device"])
motion_events = Counter("pir_motion_events", "Motion events (0->1)", ["device"])
last_seen = Gauge("pir_last_seen_timestamp_seconds", "Last message time", ["device"])
online = Gauge("pir_device_online", "1 if device online", ["device"])

_prev = {}

def handle(topic: str, payload: str):
    _, device, kind = topic.split("/")
    if kind == "motion":
        val = 1 if payload.strip() == "1" else 0
        if val == 1 and _prev.get(device, 0) == 0:
            motion_events.labels(device).inc()
        _prev[device] = val
        motion_state.labels(device).set(val)
        last_seen.labels(device).set(time.time())
    elif kind == "status":
        online.labels(device).set(1 if payload == "online" else 0)

def on_connect(client, userdata, flags, rc, props=None):
    client.subscribe("sensors/+/+")

def on_message(client, userdata, msg):
    try:
        handle(msg.topic, msg.payload.decode())
    except Exception as e:
        print("bad message:", msg.topic, e)

if __name__ == "__main__":
    start_http_server(8000)
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if MQTT_USER:
        c.username_pw_set(MQTT_USER, MQTT_PASS)
    c.on_connect, c.on_message = on_connect, on_message
    c.connect(MQTT_HOST, MQTT_PORT, 60)
    c.loop_forever()