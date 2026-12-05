import logging
import os
import time

import paho.mqtt.client as mqtt
from prometheus_client import Counter, Gauge, start_http_server

MQTT_HOST = os.getenv("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER")
MQTT_PASS = os.getenv("MQTT_PASS")

motion_state = Gauge("pir_motion_state", "1 if motion detected", ["device"])
motion_events = Counter("pir_motion_events", "Motion events (0->1)", ["device"])
last_seen = Gauge("pir_last_seen_timestamp_seconds", "Last message time", ["device"])
online = Gauge("pir_device_online", "1 if device online", ["device"])

_previous_state = {}
logger = logging.getLogger(__name__)


def handle(topic: str, payload: str) -> None:
    parts = topic.split("/")
    if len(parts) != 3 or parts[0] != "sensors" or not parts[1]:
        raise ValueError("expected topic sensors/<device_id>/<motion|status>")

    _, device, kind = parts
    if kind == "motion":
        if payload not in ("0", "1"):
            raise ValueError("motion payload must be '0' or '1'")
        state = int(payload)
        if state == 1 and _previous_state.get(device) == 0:
            motion_events.labels(device).inc()
        _previous_state[device] = state
        motion_state.labels(device).set(state)
    elif kind == "status":
        if payload not in ("online", "offline"):
            raise ValueError("status payload must be 'online' or 'offline'")
        online.labels(device).set(1 if payload == "online" else 0)
    else:
        raise ValueError(f"unsupported message type: {kind}")

    last_seen.labels(device).set(time.time())


def on_connect(client, userdata, flags, reason_code, properties) -> None:
    if reason_code != 0:
        logger.error("MQTT connection failed: %s", reason_code)
        return
    client.subscribe("sensors/+/+")
    logger.info("Subscribed to sensors/+/+")


def on_message(client, userdata, message) -> None:
    try:
        handle(message.topic, message.payload.decode("utf-8").strip())
    except (UnicodeDecodeError, ValueError) as error:
        logger.warning("Ignoring invalid MQTT message on %s: %s", message.topic, error)


def main() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    if MQTT_USER and not MQTT_PASS:
        raise ValueError("MQTT_PASS is required when MQTT_USER is configured")

    start_http_server(int(os.getenv("METRICS_PORT", "8000")))
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if MQTT_USER:
        client.username_pw_set(MQTT_USER, MQTT_PASS)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect_async(MQTT_HOST, MQTT_PORT, keepalive=60)
    client.loop_forever(retry_first_connection=True)


if __name__ == "__main__":
    main()
