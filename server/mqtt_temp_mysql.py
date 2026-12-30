import os
import struct
from decimal import Decimal
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import mysql.connector
import paho.mqtt.client as mqtt


# =========================
# CONFIGURATION
# =========================

LOCAL_TIMEZONE = ZoneInfo("Europe/Bratislava")
UTC_CUTOVER = datetime(2027, 1, 1, tzinfo=LOCAL_TIMEZONE).astimezone(timezone.utc)

MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "temp/#")
MQTT_USER = os.getenv("MQTT_USER", "")
MQTT_PASS = os.getenv("MQTT_PASS", "")

MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_USER = os.getenv("MYSQL_USER", "")
MYSQL_PASS = os.getenv("MYSQL_PASS", "")
MYSQL_DB = os.getenv("MYSQL_DB", "")

if not MYSQL_USER or not MYSQL_PASS or not MYSQL_DB:
    raise RuntimeError(
        "MYSQL_USER, MYSQL_PASS and MYSQL_DB must be set in "
        "server/mqtt_db_connect.conf"
    )

if bool(MQTT_USER) != bool(MQTT_PASS):
    raise RuntimeError("MQTT_USER and MQTT_PASS must both be set, or both be empty")


# =========================
# MYSQL CONNECTION
# =========================

db = None
cursor = None


def connect_db():
    """Keep one database connection and reconnect it when it drops."""
    global db, cursor

    if db is not None:
        try:
            db.ping(reconnect=True, attempts=3, delay=2)
            return
        except mysql.connector.Error as exc:
            print("MYSQL: connection lost:", exc)
            try:
                db.close()
            except Exception:
                pass
            db = None
            cursor = None

    db = mysql.connector.connect(
        host=MYSQL_HOST,
        user=MYSQL_USER,
        password=MYSQL_PASS,
        database=MYSQL_DB,
        connection_timeout=10,
        autocommit=False
    )
    cursor = db.cursor()
    print("MYSQL: connected to", MYSQL_HOST, "/", MYSQL_DB)


# =========================
# MQTT CALLBACKS
# =========================

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print("MQTT: connected")
        client.subscribe(MQTT_TOPIC)
        print("MQTT: subscribed to", MQTT_TOPIC)
    else:
        print("MQTT: connection refused, rc =", rc)


def on_message(client, userdata, msg):
    topic = msg.topic
    payload = msg.payload

    print()
    print("MQTT:", topic)

    # Both firmware formats use three signed 16-bit big-endian integers:
    # legacy: whole units; current: values multiplied by 100.
    if len(payload) != 6:
        print("ERROR: invalid payload length:", len(payload), "bytes")
        return

    parts = topic.split("/")
    if len(parts) != 2 or parts[0] != "temp" or not parts[1]:
        print("ERROR: unexpected MQTT topic:", topic)
        return

    full_node = parts[1]
    try:
        node, mac = full_node.split("_", 1)
        if not node or not mac:
            raise ValueError("empty node or MAC")
    except ValueError:
        node = full_node
        mac = None

    try:
        temp, hum, cpu = struct.unpack(">hhh", payload)
    except struct.error as exc:
        print("ERROR: payload decode failed:", exc)
        return

    # The CPU sensor is always above 1 C in normal operation. This lets
    # us distinguish old whole-unit payloads (e.g. CPU=30) from the current
    # hundredths format (e.g. CPU=3000), without changing the MQTT payload.
    legacy_format = abs(cpu) <= 100
    divisor = Decimal(1) if legacy_format else Decimal(100)
    payload_format = "legacy integer" if legacy_format else "hundredths"

    # Store both formats consistently in the DECIMAL(7,2) columns.
    temp_db = Decimal(temp) / divisor
    hum_db = Decimal(hum) / divisor
    cpu_db = Decimal(cpu) / divisor

    print(
        "Payload format={}, Temperature={:.2f} C, Humidity={:.2f} %, CPU={:.2f} C".format(
            payload_format, temp_db, hum_db, cpu_db
        )
    )
    now_utc = datetime.now(timezone.utc)
    if now_utc < UTC_CUTOVER:
        # Keep the existing local-time format until the New Year cutover.
        received_at = now_utc.astimezone(LOCAL_TIMEZONE).strftime("%Y-%m-%d %H:%M:%S")
    else:
        received_at = now_utc.strftime("%Y-%m-%d %H:%M:%S")
    press_db = Decimal("0.00")

    try:
        connect_db()
        cursor.execute(
            """
            INSERT INTO temp_hum
                (date, node, mac, temp, hum, press, cputemp)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (received_at, node, mac, temp_db, hum_db, press_db, cpu_db)
        )
        db.commit()
        print("MYSQL: stored node={}, mac={}".format(node, mac or "NULL"))

    except Exception as exc:
        if db is not None:
            try:
                db.rollback()
            except Exception:
                pass
        print("MYSQL ERROR:", exc)


# =========================
# START
# =========================

def main():
    connect_db()

    client = mqtt.Client()

    if MQTT_USER:
        client.username_pw_set(MQTT_USER, MQTT_PASS)

    client.on_connect = on_connect
    client.on_message = on_message

    print("Connecting MQTT {}:{} ...".format(MQTT_HOST, MQTT_PORT))
    client.connect(MQTT_HOST, MQTT_PORT, 60)
    client.loop_forever()


if __name__ == "__main__":
    try:
        main()
    finally:
        if cursor is not None:
            try:
                cursor.close()
            except Exception:
                pass
        if db is not None:
            try:
                db.close()
            except Exception:
                pass
