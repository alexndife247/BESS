import csv
import os
import pandas as pd
from datetime import datetime, timedelta
from entsoe import EntsoePandasClient
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS
from config.config import INFLUX_CONFIG, ENTSOE_API_CONFIG


# Initialize the InfluxDB client
client = client = InfluxDBClient(
            url=INFLUX_CONFIG["url"],
            token=INFLUX_CONFIG["token"],
            org=INFLUX_CONFIG["org"]
        )
write_api = client.write_api(write_options=SYNCHRONOUS)

# Define the path to your CSV file
csv_file = "../SE.csv"

# Read data from the CSV and write it to InfluxDB
with open(csv_file, mode="r") as file:
    csv_reader = csv.DictReader(file)

    for row in csv_reader:
        # Parse datetime and carbon intensity values
        datetime_str = row["datetime"]
        carbon_intensity_avg = float(row["carbon_intensity_avg"])

        # Convert datetime string to a timestamp object
        timestamp = datetime.fromisoformat(datetime_str)

        # Create a point to insert into InfluxDB
        point = Point("carbon_intensity") \
            .field("carbon_intensity_avg", carbon_intensity_avg) \
            .time(timestamp)

        # Write the point to InfluxDB
        write_api.write(bucket=INFLUX_CONFIG["co2eq_data"], org=INFLUX_CONFIG["org"], record=point)

print("Data successfully written to InfluxDB.")


def read_spot_price(dt_start, dt_end):
    api_key = ENTSOE_API_CONFIG["entsoe_token"]
    agent = EntsoePandasClient(api_key)
    start_datetime = pd.Timestamp(dt_start)
    end_datetime = pd.Timestamp(dt_end)
    country_code = 'SE_3'
    DA_prices = agent.query_day_ahead_prices(country_code, start=start_datetime, end=end_datetime)
    mwh_to_kwh = 1000
    DA_prices = DA_prices / mwh_to_kwh
    return DA_prices


currenttime = datetime.now()
currenttimeStart = currenttime.replace(hour=0, minute=0, second=0, microsecond=0)
currenttimeEnd = currenttimeStart + timedelta(hours=23, minutes=1)
start = pd.Timestamp(currenttimeStart, tz='Europe/Brussels')
end = pd.Timestamp(currenttimeEnd, tz='Europe/Brussels')

DA_pricesdata = read_spot_price(start, end)

# Write data points to InfluxDB
for timestamp, price in DA_pricesdata.items():
    point = Point("day_ahead_prices") \
            .field("price", float(price)) \
            .time(timestamp.tz_localize(None))
    write_api.write(bucket=INFLUX_CONFIG["market_data"], org=INFLUX_CONFIG["org"], record=point)

if currenttime.hour > 14:
    currenttimeStart = currenttime.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(hours=24)
    currenttimeEnd = currenttimeStart + timedelta(hours=23, minutes=1)
    start = pd.Timestamp(currenttimeStart, tz='Europe/Brussels')
    end = pd.Timestamp(currenttimeEnd, tz='Europe/Brussels')

    DA_pricesdata = read_spot_price(start, end)

    # Write data points to InfluxDB
    for timestamp, price in DA_pricesdata.items():
        point = Point("day_ahead_prices") \
            .field("price", float(price)) \
            .time(timestamp.tz_localize(None))
        write_api.write(bucket=INFLUX_CONFIG["market_data"], org=INFLUX_CONFIG["org"], record=point)


print("Day-ahead prices written to InfluxDB successfully!")

# Close the InfluxDB client
client.close()
