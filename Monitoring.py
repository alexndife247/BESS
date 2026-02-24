import time
import datetime
from datetime import timedelta
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from modules.influx_client import InfluxDBManager

# Set up the page configuration
st.set_page_config(page_title="Data Monitoring", layout="wide")

# Initialize database manager
db_manager = InfluxDBManager()

# Define individual field sets for separate plots
start_time = "-1d"


# Function to create a plotly line chart
def create_line_chart(data, x_field, y_field, title, color, x_label, y_label, key):
    fig = px.line(data, x=x_field, y=y_field,
                  labels={x_field: x_label, y_field: y_label},
                  title=title,
                  color_discrete_sequence=[color])
    fig.update_layout(xaxis_title=x_label, yaxis_title=y_label)
    st.plotly_chart(fig, use_container_width=True, key=key)


# Streamlit containers for each chart
placeholder1 = st.empty()
placeholder2 = st.empty()
placeholder3 = st.empty()
placeholder4 = st.empty()
placeholder5 = st.empty()

try:
    # Infinite loop to refresh data periodically
    while True:
        end_time = (datetime.datetime.now(datetime.timezone.utc) + timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M:%SZ')

        # Fetch data from buckets
        real_data_outlet1 = db_manager.get_outlet_data(1, start_time, end_time)
        real_data_outlet2 = db_manager.get_outlet_data(2, start_time, end_time)
        hsb_data = db_manager.get_hsb_data(start_time, end_time)
        da_prices = db_manager.get_DA_prices(start_time, end_time)
        opt_set_points_outlet1 = db_manager.get_opt_set_points(1, start_time, end_time)
        opt_set_points_outlet2 = db_manager.get_opt_set_points(2, start_time, end_time)

        # Day-ahead prices chart
        with placeholder1.container():
            create_line_chart(da_prices, '_time', 'price',
                              title="Day-ahead Prices", color='green',
                              x_label="Timestamp", y_label="DA Price (SEK/kWh)", key="fig_da_price")

        # Outlet 1 charging power monitoring
        if opt_set_points_outlet1 is not None:
            with placeholder2.container():
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=real_data_outlet1['_time'], y=real_data_outlet1['power'],
                    mode='lines', name='Real Data Outlet 1', line=dict(color='blue')
                ))
                fig.add_trace(go.Scatter(
                    x=opt_set_points_outlet1['_time'], y=opt_set_points_outlet1['power'],
                    mode='lines', name='Set Points Outlet 1', line=dict(color='red')
                ))
                fig.update_layout(
                    title="Charging Power Monitoring: Outlet 1",
                    xaxis_title="Timestamp",
                    yaxis_title="Charging Power (kW)"
                )
                st.plotly_chart(fig, use_container_width=True, key="fig_outlet1")

        # Outlet 2 charging power monitoring
        if opt_set_points_outlet2 is not None:
            with placeholder3.container():
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=real_data_outlet2['_time'], y=real_data_outlet2['power'],
                    mode='lines', name='Real Data Outlet 2', line=dict(color='blue')
                ))
                fig.add_trace(go.Scatter(
                    x=opt_set_points_outlet2['_time'], y=opt_set_points_outlet2['power'],
                    mode='lines', name='Set Points Outlet 2', line=dict(color='red')
                ))
                fig.update_layout(
                    title="Charging Power Monitoring: Outlet 2",
                    xaxis_title="Timestamp",
                    yaxis_title="Charging Power (kW)"
                )
                st.plotly_chart(fig, use_container_width=True, key="fig_outlet2")

        # HSB Load Demand chart
        with placeholder4.container():
            create_line_chart(hsb_data, '_time', 'avg_pload',
                              title="Load Demand of the HSB Living Lab", color='black',
                              x_label="Timestamp", y_label="Load (W)", key="fig_pload_hsb")

        # HSB PV Generation chart
        with placeholder5.container():
            create_line_chart(hsb_data, '_time', 'avg_pvp',
                              title="PV Generation of the HSB Living Lab", color='yellow',
                              x_label="Timestamp", y_label="PV (W)", key="fig_ppv_hsb")

        # Refresh data every 60 seconds
        time.sleep(60)

except Exception as e:
    st.error(f"An error occurred: {e}")
