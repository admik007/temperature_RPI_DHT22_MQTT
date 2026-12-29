import paho.mqtt.client as mqtt
import struct
import mysql.connector
from datetime import datetime

# ===== MySQL config =====
# =========================
# CONFIG
# =========================

MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "temp/#")

MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_USER = os.environ["MYSQL_USER"]
MYSQL_PASS = os.environ["MYSQL_PASS"]
MYSQL_DB = os.environ["MYSQL_DB"]



# ===== MQTT callback =====
def on_message(client, userdata, msg):
    payload = msg.payload
    topic = msg.topic
    press = 0

    if len(payload) == 6:
        # Dekódovanie binárneho payloadu
        t_raw, h_raw, c_raw = struct.unpack(">hhh", payload)
        temp = t_raw
        hum = h_raw
        cpu = c_raw

        print(f"{topic}: Teplota={temp:.1f}°C, Vlhkosť={hum:.1f}%, CPU={cpu:.1f}°C")

        # Rozdelenie node a MAC z topicu: temp/<node>_<MAC>
        full_node = topic.split("/")[-1]   # pico_01_AABBCCDDEEFF
        try:
            node, mac = full_node.split("_", 1)
        except ValueError:
            node = full_node
            mac = None

        date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        try:
            conn = mysql.connector.connect(
                host=MYSQL_HOST,
                user=MYSQL_USER,
                password=MYSQL_PASS,
                database=MYSQL_DB
            )
            cursor = conn.cursor()
            sql = """
                INSERT INTO temp_hum (date,node,mac,temp,hum,press,cputemp)
                VALUES (%s,%s,%s,%s,%s,%s,%s)
            """
            cursor.execute(sql, (date, node, mac, temp, hum, press, cpu))
            conn.commit()
            cursor.close()
            conn.close()
            print("Ulozene do MySQL")
        except Exception as e:
            print("Chyba MySQL:", e)
    else:
        print(f"{topic}: Nespravny payload ({len(payload)}B)")

