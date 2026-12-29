import network
import time
import socket
import dht
import struct
import machine
import config

from machine import Pin, ADC, deepsleep, WDT


# ===== CONFIG =====
SLEEP_TIME_MS = config.SLEEP_TIME_MS
DHT_PIN = config.DHT_PIN

DEVICE_ID = ubinascii.hexlify(machine.unique_id()).decode() if False else "".join(
    "{:02x}".format(b) for b in machine.unique_id()
)

# ===== HARDWARE =====
led = Pin("LED", Pin.OUT)
sensor = dht.DHT22(Pin(DHT_PIN))
adc = ADC(4)

# ===== WIFI =====
wlan = network.WLAN(network.STA_IF)


def get_mac_id():
    mac = wlan.config("mac")
    return "".join("{:02X}".format(b) for b in mac)


def wifi_connect(wdt):
    wlan.active(True)

    if wlan.isconnected():
        return True

    if not config.SSID or not config.PASS:
        print("Wi-Fi SSID/PASS nie su nastavene v config.py")
        return False

    try:
        wlan.connect(config.SSID, config.PASS)
    except Exception as exc:
        print("Wi-Fi connect error:", exc)
        return False

    timeout = 10
    while timeout > 0:
        if wlan.isconnected():
            print("Wi-Fi pripojene, IP:", wlan.ifconfig()[0])
            return True
        time.sleep(1)
        wdt.feed()
        timeout -= 1

    print("Wi-Fi pripojenie zlyhalo")
    return False


# ===== MQTT PACKET HELPERS =====
def mqtt_encode_length(length):
    encoded = bytearray()
    while True:
        digit = length % 128
        length //= 128
        if length:
            digit |= 0x80
        encoded.append(digit)
        if not length:
            return bytes(encoded)


def mqtt_encode_string(value):
    if isinstance(value, str):
        value = value.encode()
    return struct.pack(">H", len(value)) + value


def socket_send_all(sock, data):
    view = memoryview(data)
    while len(view):
        sent = sock.send(view)
        if sent <= 0:
            raise OSError("MQTT socket send failed")
        view = view[sent:]


def socket_recv_exact(sock, length):
    data = b""
    while len(data) < length:
        chunk = sock.recv(length - len(data))
        if not chunk:
            raise OSError("MQTT connection closed")
        data += chunk
    return data


def mqtt_connect(topic_id, wdt):
    if not config.MQTT_HOST:
        raise ValueError("MQTT_HOST nie je nastaveny v config.py")

    if bool(config.MQTT_USER) != bool(config.MQTT_PASS):
        raise ValueError("MQTT_USER a MQTT_PASS musia byt nastavene spolu")

    sock = None
    try:
        address = socket.getaddrinfo(config.MQTT_HOST, config.MQTT_PORT)[0][-1]
        wdt.feed()

        sock = socket.socket()
        sock.settimeout(5)
        sock.connect(address)
        wdt.feed()

        # MQTT 3.1.1 CONNECT, clean session, keepalive 60 seconds.
        flags = 0x02
        variable_header = mqtt_encode_string("MQTT") + bytes((4,)) + struct.pack(">H", 60)

        payload = mqtt_encode_string(topic_id)
        if config.MQTT_USER:
            flags |= 0xC0
            payload += mqtt_encode_string(config.MQTT_USER)
            payload += mqtt_encode_string(config.MQTT_PASS)

        variable_header = mqtt_encode_string("MQTT") + bytes((4, flags)) + struct.pack(">H", 60)
        remaining = variable_header + payload
        packet = b"\x10" + mqtt_encode_length(len(remaining)) + remaining

        socket_send_all(sock, packet)
        connack = socket_recv_exact(sock, 4)
        if connack[0] != 0x20 or connack[1] != 0x02 or connack[3] != 0:
            raise OSError("MQTT CONNACK rejected: {}".format(connack))

        wdt.feed()
        return sock

    except Exception:
        if sock:
            try:
                sock.close()
            except Exception:
                pass
        raise


def mqtt_publish(sock, topic, payload):
    variable_header = mqtt_encode_string(topic)
    remaining = variable_header + payload
    packet = b"\x30" + mqtt_encode_length(len(remaining)) + remaining
    socket_send_all(sock, packet)


def mqtt_disconnect(sock):
    if sock:
        try:
            socket_send_all(sock, b"\xE0\x00")
        except Exception:
            pass
        try:
            sock.close()
        except Exception:
            pass


# ===== CPU TEMPERATURE =====
def read_cpu_temp():
    reading = adc.read_u16() * 3.3 / 65535
    return 27 - (reading - 0.706) / 0.001721


# ===== DHT22 =====
def read_dht(wdt, retries=3):
    for _ in range(retries):
        try:
            sensor.measure()
            return sensor.temperature(), sensor.humidity()
        except Exception as exc:
            print("DHT22 chyba:", exc)
            time.sleep_ms(500)
            wdt.feed()
    return None, None


# ===== APPLICATION =====
def run():
    wdt = WDT(timeout=8000)
    led.on()

    try:
        if not wifi_connect(wdt):
            return

        mac_id = get_mac_id()
        topic = "temp/{}_{}".format(DEVICE_ID, mac_id)

        temperature, humidity = read_dht(wdt)
        cpu_temperature = read_cpu_temp()

        if temperature is None or humidity is None:
            print("DHT22 meranie zlyhalo; MQTT publish preskoceny")
            return

        # Preserve the server payload: three signed 16-bit big-endian
        # integers, scaled by 100: temperature, humidity, CPU temperature.
        payload = struct.pack(
            ">hhh",
            int(temperature * 100),
            int(humidity * 100),
            int(cpu_temperature * 100),
        )

        print(
            "Teplota:", temperature,
            "°C, Vlhkost:", humidity,
            "%, CPU:", cpu_temperature,
            "°C"
        )

        sock = None
        try:
            sock = mqtt_connect(topic, wdt)
            mqtt_publish(sock, topic, payload)
            print("MQTT sent:", payload, "to topic:", topic)
        finally:
            mqtt_disconnect(sock)

    except Exception as exc:
        print("Aplikacna chyba:", exc)

    finally:
        # Short LED signal before the next deep-sleep cycle.
        led.off()
        time.sleep_ms(200)
        led.on()
        time.sleep_ms(200)
        led.off()

        print("Idem spat na {} ms...".format(SLEEP_TIME_MS))
        deepsleep(SLEEP_TIME_MS)
