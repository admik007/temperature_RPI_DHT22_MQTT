import network, time, os, dht, struct, config, ubinascii
from machine import Pin, ADC, deepsleep, WDT
from umqtt.simple import MQTTClient


# ===== CONFIG =====
SSID = "WIFI_NETWORK"
PASSWORD = "WIFI_PASSWORD"

my_id = ubinascii.hexlify(machine.unique_id()).decode()
BASE_ID = my_id

MQTT_SERVER = "MQTT.SERVER.COM"
MQTT_PORT = 1883
SLEEP_TIME_MS = 40000  # 40s

# ===== HW =====
led = Pin("LED", Pin.OUT)
sensor = dht.DHT22(Pin(15))
adc = ADC(4)

# ===== WDT =====
wdt = WDT(timeout=8000)

# ===== WIFI =====
wlan = network.WLAN(network.STA_IF)
wlan.active(True)

def get_mac_id():
    mac = wlan.config("mac")
    return "".join("{:02X}".format(b) for b in mac)

def wifi_connect():
    wlan.connect(SSID, PASSWORD)
    timeout = 10
    while timeout > 0:
        if wlan.isconnected():
            return True
        time.sleep(1)
        wdt.feed()
        timeout -= 1
    return False

# ===== MQTT =====
def mqtt_connect(topic_id):
    try:
        client = MQTTClient(topic_id, MQTT_SERVER, port=MQTT_PORT)
        client.connect()
        return client
    except:
        return None

# ===== CPU TEMP =====
def read_cpu_temp():
    reading = adc.read_u16() * 3.3 / 65535
    return 27 - (reading - 0.706) / 0.001721

# ===== DHT =====
def read_dht(retries=3):
    for _ in range(retries):
        try:
            sensor.measure()
            return sensor.temperature(), sensor.humidity()
        except:
            time.sleep(0.5)
            wdt.feed()
    return None, None

# ===== MAIN =====
led.on()

if wifi_connect():
    print("WiFi pripojene, IP:", wlan.ifconfig()[0])
    mac_id = get_mac_id()
    topic_full = "temp/{}_{}".format(BASE_ID, mac_id)
    client = mqtt_connect(topic_full)

    if client:
        print("MQTT pripojene, topic:", topic_full)
        temp, hum = read_dht()
        cpu = read_cpu_temp()

        if temp is not None:
            print("Teplota:", temp, "°C, Vlhkost:", hum, "%, CPU:", cpu, "°C")
            t = int(temp * 100)
            h = int(hum * 100)
            c = int(cpu * 100)
        if temp is None:
            t = 10
            h = 60
            c = int(cpu)
#        else:
#            print("DHT chyba / nepripojeny")

            payload = struct.pack(">hhh", t, h, c)

            try:
                client.publish(topic_full, payload)
                print("Sent:", payload, "to topic:", topic_full)
            except:
                pass

        client.disconnect()

# krátky blink signal
led.off()
time.sleep(0.2)
led.on()
time.sleep(0.2)
led.off()

print("Idem spať na 40s...")
# sleep
deepsleep(SLEEP_TIME_MS)
