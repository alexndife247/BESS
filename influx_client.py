"""InfluxDB client wrapper for database operations."""
import logging
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS
from datetime import datetime, timedelta
from config.config import INFLUX_CONFIG
import pandas as pd

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class InfluxDBManager:
    def __init__(self):
        self.client = InfluxDBClient(
            url=INFLUX_CONFIG["url"],
            token=INFLUX_CONFIG["token"],
            org=INFLUX_CONFIG["org"]
        )
        self.write_api = self.client.write_api(write_options=SYNCHRONOUS)
        self.query_api = self.client.query_api()

    def write_DA_prices(self, DA_prices):
        """Write day-ahead price data to InfluxDB."""
        for timestamp, price in DA_prices.items():
            point = Point("day_ahead_prices") \
                .field("price", float(price)) \
                .time(timestamp.tz_localize(None))
            self.write_api.write(
                bucket=INFLUX_CONFIG["market_data"],
                org=INFLUX_CONFIG["org"],
                record=point)
        logger.info("Day-ahead prices written to InfluxDB successfully!")

    def write_user_preferences(self, session_data):
        query = f'''
        from(bucket: "{INFLUX_CONFIG["user_preferences"]}")
          |> range(start: -1d, stop: 1d)
          |> filter(fn: (r) => r["_measurement"] == "{session_data["transactionID"]}")
          |> aggregateWindow(every: 5m, fn: last, createEmpty: false)
          |> yield(name: "last")
        '''
        if not self.query_api.query(query, org=INFLUX_CONFIG["org"]):
            point = Point(session_data["transactionID"]) \
                .field("tagID", str(session_data["user_id"])) \
                .field("charging_method", session_data["charging_method"]) \
                .field("outlet", str(session_data["outlet"])) \
                .field("duration", int(session_data["duration"])) \
                .field("energy", int(session_data["energy"])) \
                .field("Imax", int(session_data["max_current"])) \
                .field("request_time", str(session_data["request_time"])) \
                .time(session_data["request_time"])

            self.write_api.write(
                bucket=INFLUX_CONFIG["user_preferences"],
                org=INFLUX_CONFIG["org"],
                record=point
            )
            logger.info("User preferences written to InfluxDB successfully!")

    def write_charging_profiles(self, profiles, transactionID, user_inputs):
        query = f'''
        from(bucket: "{INFLUX_CONFIG["charging_profile"]}")
          |> range(start: -1d, stop: 1d)
          |> filter(fn: (r) => r["_measurement"] == "{transactionID}")
          |> aggregateWindow(every: 5m, fn: last, createEmpty: false)
          |> yield(name: "last")
        '''
        if not self.query_api.query(query, org=INFLUX_CONFIG["org"]):
            point = Point(transactionID) \
                .field("Immediate", str(profiles["Immediate"])) \
                .field("Cost_Optimized", str(profiles["Cost_Optimized"])) \
                .field("Emission_Optimized", str(profiles["Emission_Optimized"])) \
                .time(user_inputs["request_time"])

            self.write_api.write(
                bucket=INFLUX_CONFIG["charging_profile"],
                org=INFLUX_CONFIG["org"],
                record=point
            )
            logger.info("Charging profiles written to InfluxDB successfully!")

    def write_opt_results(self, profiles, transactionID, user_inputs, cost_reduction_plan, co2_reduction_plan,
                          API_choice):
        query = f'''
        from(bucket: "{INFLUX_CONFIG["opt_results"]}")
          |> range(start: -1d, stop: 1d)
          |> filter(fn: (r) => r["_measurement"] == "{transactionID}")
          |> aggregateWindow(every: 5m, fn: last, createEmpty: false)
          |> yield(name: "last")
        '''
        if not self.query_api.query(query, org=INFLUX_CONFIG["org"]):
            if cost_reduction_plan:
                point1 = Point(transactionID) \
                    .field("Priority", "cost_reduction") \
                    .field("Charging_power", str(profiles["Cost_Optimized"][0])) \
                    .field("Charging_slot", str(profiles["Cost_Optimized"][1])) \
                    .field("Start_time", str(user_inputs["request_time"])) \
                    .field("Total_cost_reduction", str(profiles["Cost_Optimized"][2])) \
                    .field("Total_emission_reduction", str(profiles["Cost_Optimized"][3])) \
                    .field("API_choice", str(API_choice)) \
                    .field("Outlet", str(user_inputs["outlet"])) \
                    .time(user_inputs["request_time"])
            elif co2_reduction_plan:
                point1 = Point(transactionID) \
                    .field("Priority", "CO2_reduction") \
                    .field("Charging_power", str(profiles["Emission_Optimized"][0])) \
                    .field("Charging_slot", str(profiles["Emission_Optimized"][1])) \
                    .field("Start_time", str(user_inputs["request_time"])) \
                    .field("Total_cost_reduction", str(profiles["Emission_Optimized"][2])) \
                    .field("Total_emission_reduction", str(profiles["Emission_Optimized"][3])) \
                    .field("API_choice", str(API_choice)) \
                    .field("Outlet", str(user_inputs["outlet"])) \
                    .time(user_inputs["request_time"])
            else:
                point1 = Point(transactionID) \
                    .field("Priority", "Immediate") \
                    .field("Charging_power", str(profiles["Immediate"][0])) \
                    .field("Charging_slot", str(profiles["Immediate"][1])) \
                    .field("Start_time", str(user_inputs["request_time"])) \
                    .field("Total_cost_reduction", str(profiles["Immediate"][2])) \
                    .field("Total_emission_reduction", str(profiles["Immediate"][3])) \
                    .field("API_choice", str(API_choice)) \
                    .field("Outlet", str(user_inputs["outlet"])) \
                    .time(user_inputs["request_time"])

            self.write_api.write(
                bucket=INFLUX_CONFIG["opt_results"],
                org=INFLUX_CONFIG["org"],
                record=point1
            )
            logger.info("Optimal results written to InfluxDB successfully!")

            # Generate optimal set points and save in database
            start_time_str = user_inputs['request_time']
            start_time = datetime.strptime(start_time_str, '%Y-%m-%d %H:%M:%S')

            power_list = []
            if cost_reduction_plan:
                opt_power = profiles["Cost_Optimized"][0]
                opt_slots = profiles["Cost_Optimized"][1]
            elif co2_reduction_plan:
                opt_power = profiles["Emission_Optimized"][0]
                opt_slots = profiles["Emission_Optimized"][1]
            else:
                opt_power = profiles["Immediate"][0]
                opt_slots = profiles["Immediate"][1]

            # Create a list of times with 5-minute intervals
            time_list = [start_time + timedelta(minutes=5 * i) for i in
                         range(int(sum(opt_slots) * 12))]

            for i in range(len(opt_power)):
                power_list.extend([opt_power[i]] * int(opt_slots[i] * 12))

            for i in range(len(power_list)):
                point2 = Point("set_points") \
                    .field("power", power_list[i]) \
                    .time(time_list[i])
                if user_inputs["outlet"] == "1":
                    self.write_api.write(
                        bucket=INFLUX_CONFIG["opt_set_points_outlet1"],
                        org=INFLUX_CONFIG["org"],
                        record=point2
                    )
                else:
                    self.write_api.write(
                        bucket=INFLUX_CONFIG["opt_set_points_outlet2"],
                        org=INFLUX_CONFIG["org"],
                        record=point2
                    )

            logger.info("Optimal set points written to InfluxDB successfully!")

    def write_outlet_data(self, outlet, outlet_data):
        point = Point("outlet_real_data") \
            .field("transactionId", outlet_data['transactionId']) \
            .field("tagId", outlet_data['tagId']) \
            .field("currentL1", outlet_data['currentL1']) \
            .field("currentL2", outlet_data['currentL2']) \
            .field("currentL3", outlet_data['currentL3']) \
            .field("energy", outlet_data['energy']) \
            .field("power", outlet_data['power']) \
            .field("voltageL1", outlet_data['voltageL1']) \
            .field("voltageL2", outlet_data['voltageL2']) \
            .field("voltageL3", outlet_data['voltageL3']) \
            .time(outlet_data['timestamp'])
        # Write to InfluxDB
        if outlet == 1:
            self.write_api.write(
                bucket=INFLUX_CONFIG["outlet1_real_data"],
                org=INFLUX_CONFIG["org"],
                record=point
            )
#            logger.info("Outlet1 real data written to InfluxDB successfully!")
        else:
            self.write_api.write(
                bucket=INFLUX_CONFIG["outlet2_real_data"],
                org=INFLUX_CONFIG["org"],
                record=point
            )
#            logger.info("Outlet2 real data written to InfluxDB successfully!")

    def write_hsb_data(self, data):
        point = Point("hsb_data") \
            .tag("lo_time", data["lo_time"]) \
            .tag("hi_time", data["hi_time"]) \
            .field("avg_pload", float(data.get("avg_pload"))) \
            .field("avg_pvp", float(data.get("avg_pvp"))) \
            .time(datetime.strptime(data["timestamp"], '%Y-%m-%d %H:%M:%S'))

        self.write_api.write(
            bucket=INFLUX_CONFIG["hsb_data"],
            org=INFLUX_CONFIG["org"],
            record=point
        )
        logger.info("HSB written to InfluxDB successfully!")

    def get_user_preferences(self, transaction_id):
        """Retrieve user data by a specific transactionID."""
        query = f'''
        from(bucket: "{INFLUX_CONFIG["user_preferences"]}")
          |> range(start: -1d, stop: 1d)
          |> filter(fn: (r) => r["_measurement"] == "{transaction_id}")
          |> filter(fn: (r) => r["_field"] == "Imax" or r["_field"] == "charging_method" or r["_field"] == "duration" or
                               r["_field"] == "energy" or r["_field"] == "tagID" or r["_field"] == "outlet" 
                               or r["_field"] == "request_time")
          |> aggregateWindow(every: 5m, fn: last, createEmpty: false)
          |> yield(name: "last")
        '''

        try:
            # Execute the query
            result = self.query_api.query(query, org=INFLUX_CONFIG["org"])

            # Check if any data is returned
            if result:
                user_data = {}

                # Loop through each FluxTable in the result
                for flux_table in result:
                    for record in flux_table.records:  # Each FluxTable contains one record
                        # Add the field and its value to the user_data dictionary
                        user_data[record.get_field()] = record.get_value()
                return user_data
            else:
                logger.warning(f"No data found for transactionID: {transaction_id}")
                return None  # No data found
        except Exception as e:
            logger.error(f"Error retrieving user data: {str(e)}")
            return None  # Error occurred

    def get_DA_prices(self, start, end):
        query_market_data = f'''
                from(bucket: "{INFLUX_CONFIG["market_data"]}")
                    |> range(start: {start}, stop: {end})
                    |> filter(fn: (r) => r["_measurement"] == "day_ahead_prices")
                    |> pivot(rowKey:["_time"], columnKey: ["_field"], valueColumn: "_value")
                    |> keep(columns: ["_time", "price"])
                    |> sort(columns: ["_time"])
                '''

        tables_market_data = self.query_api.query(query_market_data, org=INFLUX_CONFIG["org"])

        if tables_market_data:
            records = []
            for table in tables_market_data:
                for record in table.records:
                    records.append(record.values)
            df = pd.DataFrame(records)

            if not df.empty:
                df['_time'] = pd.to_datetime(df['_time'])  # Convert to datetime
                return df
            else:
                return pd.DataFrame(
                    columns=['_time', 'price'])
        else:
            return pd.DataFrame(
                columns=['_time', 'price'])

    def get_CO2_emissions(self, start, end):
        query_co2eq_data = f'''
        from(bucket: "{INFLUX_CONFIG["co2eq_data"]}")
          |> range(start: {start}, stop: {end})
          |> filter(fn: (r) => r._measurement == "carbon_intensity")
          |> filter(fn: (r) => r._field == "carbon_intensity_avg")
          |> sort(columns: ["_time"], desc: false)  // Sort by time ascending
        '''
        tables_co2eq_data = self.query_api.query(query_co2eq_data, org=INFLUX_CONFIG["org"])

        if tables_co2eq_data:
            records = []
            for table in tables_co2eq_data:
                for record in table.records:
                    records.append(record.values)
            df = pd.DataFrame(records)

            if not df.empty:
                df['_time'] = pd.to_datetime(df['_time'])  # Convert to datetime
                df = df.rename(columns={'_value': 'carbon_intensity'})
                return df
            else:
                return pd.DataFrame(
                    columns=['_time', 'carbon_intensity'])
        else:
            return pd.DataFrame(
                columns=['_time', 'carbon_intensity'])

    def get_outlet_data(self, outlet, start_time, end_time):
        if outlet == 1:
            bucket = INFLUX_CONFIG["outlet1_real_data"]
        else:
            bucket = INFLUX_CONFIG["outlet2_real_data"]
        query_outlet_real_data = f'''
                from(bucket: "{bucket}")
                    |> range(start: {start_time}, stop: {end_time})
                    |> filter(fn: (r) => r["_measurement"] == "outlet_real_data")
                    |> pivot(rowKey:["_time"], columnKey: ["_field"], valueColumn: "_value")
                    |> keep(columns: ["_time", "power", "energy", "currentL1", "currentL2", "currentL3", "voltageL1",
                     "voltageL2", "voltageL3"])
                    |> sort(columns: ["_time"])
                '''

        result = self.query_api.query(query_outlet_real_data, org=INFLUX_CONFIG["org"])

        if result:
            records = []
            for table in result:
                for record in table.records:
                    records.append(record.values)
            df = pd.DataFrame(records)

            if not df.empty:
                df['_time'] = pd.to_datetime(df['_time'])  # Convert to datetime
                return df
            else:
                return pd.DataFrame(
                    columns=['_time', 'power', 'energy', 'currentL1', 'currentL2', 'currentL3', 'voltageL1',
                             'voltageL2', 'voltageL3'])
        else:
            return pd.DataFrame(
                columns=['_time', 'power', 'energy', 'currentL1', 'currentL2', 'currentL3', 'voltageL1', 'voltageL2',
                         'voltageL3'])

    def get_hsb_data(self, start_time, end_time):
        query_hsb_data = f'''
                from(bucket: "{INFLUX_CONFIG["hsb_data"]}")
                    |> range(start: {start_time}, stop: {end_time})
                    |> filter(fn: (r) => r["_measurement"] == "hsb_data")
                    |> pivot(rowKey:["_time"], columnKey: ["_field"], valueColumn: "_value")
                    |> keep(columns: ["_time", "avg_pload", "avg_pvp"])
                    |> sort(columns: ["_time"])
                '''

        result = self.query_api.query(query_hsb_data, org=INFLUX_CONFIG["org"])

        if result:
            records = []
            for table in result:
                for record in table.records:
                    records.append(record.values)
            df = pd.DataFrame(records)

            if not df.empty:
                df['_time'] = pd.to_datetime(df['_time'])  # Convert to datetime
                return df
            else:
                return pd.DataFrame(
                    columns=['_time', 'avg_pload', 'avg_pvp'])
        else:
            return pd.DataFrame(
                columns=['_time', 'avg_pload', 'avg_pvp'])

    def get_opt_set_points(self, outlet, start_time, end_time):
        if outlet == 1:
            query_opt_set_points = f'''
                    from(bucket: "{INFLUX_CONFIG["opt_set_points_outlet1"]}")
                        |> range(start: {start_time}, stop: {end_time})
                        |> filter(fn: (r) => r["_measurement"] == "set_points")
                        |> pivot(rowKey:["_time"], columnKey: ["_field"], valueColumn: "_value")
                        |> keep(columns: ["_time", "power"])
                        |> sort(columns: ["_time"])
                    '''
        else:
            query_opt_set_points = f'''
                    from(bucket: "{INFLUX_CONFIG["opt_set_points_outlet2"]}")
                        |> range(start: {start_time}, stop: {end_time})
                        |> filter(fn: (r) => r["_measurement"] == "set_points")
                        |> pivot(rowKey:["_time"], columnKey: ["_field"], valueColumn: "_value")
                        |> keep(columns: ["_time", "power"])
                        |> sort(columns: ["_time"])
                    '''

        # Execute the query
        result = self.query_api.query(query_opt_set_points, org=INFLUX_CONFIG["org"])

        # Convert the result to a DataFrame
        if result:
            records = []
            for table in result:
                for record in table.records:
                    records.append(record.values)

            set_points = pd.DataFrame(records)

            if not set_points.empty:
                set_points['_time'] = pd.to_datetime(set_points['_time'])  # Convert to datetime
                return set_points
            else:
                logger.info("No data found in the specified time range.")
                return None
        else:
            logger.info("Query returned an empty result.")
            return None

