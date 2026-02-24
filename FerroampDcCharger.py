import os
import json
import time
import paho.mqtt.client as mqtt

# Retrieve MQTT broker details from environment variables
broker = os.getenv("FerroampDcChargerBroker")
port = int(os.getenv("FerroampDcChargerPort"))
username = os.getenv("FerroampDcChargerUsername")
password = os.getenv("FerroampDcChargerPassword")
topic1 = os.getenv("FerroampDcChargerTopic1")
topic2 = os.getenv("FerroampDcChargerTopic2")


def send_power_FerroampDcCharger(value):
    payload = json.dumps({
        "timestamp": int(time.time()),
        "value": value
    })

    def on_connect(client, userdata, flags, rc):
        if rc == 0:
            print("Connected to MQTT Broker!")
            client.publish(topic1, payload)
        else:
            print(f"Failed to connect, return code {rc}")

    client = mqtt.Client()
    client.username_pw_set(username, password)
    client.on_connect = on_connect
    client.connect(broker, port)
    client.loop_forever()


def stop_power_FerroampDcCharger():
    payload = json.dumps({
        "timestamp": int(time.time()),
        "value": "STOP"
    })

    def on_connect(client, userdata, flags, rc):
        if rc == 0:
            print("Connected to MQTT Broker!")
            client.publish(topic2, payload)
        else:
            print(f"Failed to connect, return code {rc}")

    client = mqtt.Client()
    client.username_pw_set(username, password)
    client.on_connect = on_connect
    client.connect(broker, port)
    client.loop_forever()
