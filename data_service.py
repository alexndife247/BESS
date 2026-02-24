from datetime import datetime, timedelta
import time
from entsoe import EntsoePandasClient
import pandas as pd
import logging
from config.config import ENTSOE_API_CONFIG, MQTT_CONFIG, HSB_API_CONFIG
from modules.influx_client import InfluxDBManager
import threading
import json
import requests
import paho.mqtt.client as mqtt

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DataService:
    def __init__(self):
        self.db_manager = InfluxDBManager()
        # Validate ENTSO-E token
        if not ENTSOE_API_CONFIG['entsoe_token']:
            logger.error("ENTSO-E API token not configured")
            raise ValueError("ENTSO-E API token is required for fetching price data")
        else:
            self.ENTSOE_API_token = ENTSOE_API_CONFIG['entsoe_token']
            self.ENTSOE_API_country_code = ENTSOE_API_CONFIG['country_code']
        # Validate MQTT broker
        if not MQTT_CONFIG['broker']:
            logger.error("MQTT protocol not configured")
            raise ValueError("MQTT broker is required for fetching price data")
        else:
            self.mqtt_broker = MQTT_CONFIG['broker']
            self.mqtt_port = MQTT_CONFIG['port']
            self.mqtt_username = MQTT_CONFIG['username']
            self.mqtt_password = MQTT_CONFIG['password']
            self.mqtt_topic1 = MQTT_CONFIG['topics'][0]
            self.mqtt_topic2 = MQTT_CONFIG['topics'][1]

        if not HSB_API_CONFIG['hsb_url']:
            logger.error("HSB API not configured")
            raise ValueError("HSB configuration is required for fetching data")
        else:
            self.hsb_url = HSB_API_CONFIG['hsb_url']
            self.hsb_api_key = HSB_API_CONFIG['hsb_api_key']

    def fetch_and_save_DA_prices(self):
        while True:
            currenttime = datetime.now()
            currenttimeStart = currenttime.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(hours=24)
            currenttimeEnd = currenttimeStart + timedelta(hours=23, minutes=1)
            start_time = pd.Timestamp(currenttimeStart, tz='Europe/Brussels')
            end_time = pd.Timestamp(currenttimeEnd, tz='Europe/Brussels')

            # Wait until the prices are released (Release time is: 12:45:00)
            if currenttime.hour < 14:
                wait_time = (14 - currenttime.hour) * 3600 - currenttime.minute * 60
                logger.info(f"Current hour is {currenttime}. Waite for {wait_time} seconds until releasing DA prices")
                time.sleep(wait_time)
                continue

            """Fetch day-ahead prices from ENTSO-E API and store locally"""
            try:
                agent = EntsoePandasClient(self.ENTSOE_API_token)
                prices = agent.query_day_ahead_prices(
                    self.ENTSOE_API_country_code,
                    start=pd.Timestamp(start_time),
                    end=pd.Timestamp(end_time)
                )
                DA_prices = prices / 1000  # Convert MWh to kWh

                # Save price data to InfluxDB
                self.db_manager.write_DA_prices(DA_prices)

                # Wait for the next cycle (after 24 hours)
                currenttime = datetime.now()
                wait_time = ((24 - (currenttime.hour - 14)) * 3600 - currenttime.minute * 60)
                logger.info(f"Current time is {currenttime}. Waite for {wait_time} seconds until the next cycle")
                time.sleep(wait_time)

            except Exception as e:
                logger.error(f"Failed to fetch day-ahead prices: {str(e)}")
                raise

    def fetch_and_save_real_charging_profiles(self):
        # Shared global variables
        global outlet1_data, outlet2_data
        outlet1_data = "None"
        outlet2_data = "None"
        outlet1_data_lock = threading.Lock()
        outlet2_data_lock = threading.Lock()

        def on_connect(client, userdata, flags, rc):
            if rc == 0:
                print("Connected to MQTT Broker!")
            else:
                print(f"Failed to connect, return code {rc}")

        def on_message(client, userdata, message):
            global outlet1_data, outlet2_data

            try:
                parsed_data = json.loads(message.payload.decode("utf-8"))

                # Check which topic the message is from and process accordingly
                if message.topic == self.mqtt_topic1:
                    with outlet1_data_lock:
                        outlet1_data = parsed_data
                        self.db_manager.write_outlet_data(self, 1, outlet1_data)
                elif message.topic == self.mqtt_topic2:
                    with outlet2_data_lock:
                        outlet2_data = parsed_data
                        self.db_manager.write_outlet_data(self, 1, outlet1_data)
            except json.JSONDecodeError as e:
                logger.info(f"Error parsing message: {e}")
            except KeyError as e:
                logger.info(f"Missing key in data: {e}")

        client = mqtt.Client()
        client.username_pw_set(self.mqtt_username, self.mqtt_password)
        client.connect(self.mqtt_broker, self.mqtt_port)
        client.on_connect = on_connect
        client.on_message = on_message
        client.subscribe(self.mqtt_topic1, qos=1)
        client.subscribe(self.mqtt_topic2, qos=1)
        client.loop_start()

    def fetch_and_save_hsb_load_pv_profiles(self):
        def format_time(dt):
            return dt.strftime('%d-%b-%Y%%20%H:%M:%S')

        def generate_api_url(start_time, end_time, base_url, api_key):
            start_time_str = format_time(start_time)
            end_time_str = format_time(end_time)
            return f"{base_url}?key={api_key}&start={start_time_str}&stop={end_time_str}"

        hsb_url = self.hsb_url
        hsb_api_key = self.hsb_api_key

        while True:
            start_time = datetime.now().replace(second=0, microsecond=0)
            start_time = start_time.replace(
                minute=start_time.minute - (start_time.minute - 5 * (start_time.minute // 5)))
            end_time = start_time + timedelta(minutes=5)

            hsb_api_url = generate_api_url(start_time, end_time, hsb_url, hsb_api_key)

            response = requests.get(hsb_api_url)
            if response.status_code == 200:
                self.db_manager.write_hsb_data(response.json()[0])

            time.sleep(5*60)