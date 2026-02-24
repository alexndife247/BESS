import streamlit as st
from modules.charging_optimizer import ChargingOptimizer
from modules.influx_client import InfluxDBManager
from modules.charging_controller import ChargingController
import time
from datetime import datetime, timedelta
from modules.navigation import nav_page

# Initialize services
optimizer = ChargingOptimizer()
db_manager = InfluxDBManager()
ch_controller = ChargingController()


# Get start and end times of charging session
transactionID = st.session_state.transactionID
user_inputs = db_manager.get_user_preferences(transactionID)
request_time = datetime.strptime(user_inputs["request_time"], '%Y-%m-%d %H:%M:%S')
if request_time.minute == 0:
    start = request_time.strftime('%Y-%m-%dT%H:%M:%SZ')
else:
    start = request_time.replace(minute=0).strftime('%Y-%m-%dT%H:%M:%SZ')
end = (request_time + timedelta(hours=user_inputs["duration"])).strftime('%Y-%m-%dT%H:%M:%SZ')

# Get electricity price and CO2 emission data
DA_prices = db_manager.get_DA_prices(start, end)
CO2_emissions = db_manager.get_CO2_emissions(start, end)

# Calculate different charging profiles
profiles = {
    "Immediate": optimizer.optimize_immediate_charging(user_inputs, DA_prices['price'], CO2_emissions["carbon_intensity"]),
    "Cost_Optimized": optimizer.optimize_cost(user_inputs, DA_prices['price'], CO2_emissions["carbon_intensity"]),
    "Emission_Optimized": optimizer.optimize_emissions(user_inputs, DA_prices['price'], CO2_emissions["carbon_intensity"])
}

# Calculate total cost and emission reduction
total_cost_reduction = {
    "Cost_Optimized": 100 * (profiles['Immediate'][2] - profiles['Cost_Optimized'][2]) / profiles['Immediate'][2],
    "Emission_Optimized": 100 * (profiles['Immediate'][2] - profiles['Emission_Optimized'][2]) / profiles['Immediate'][
        2]
}
total_emission_reduction = {
    "Cost_Optimized": 100 * (profiles['Immediate'][3] - profiles['Cost_Optimized'][3]) / profiles['Immediate'][3],
    "Emission_Optimized": 100 * (profiles['Immediate'][3] - profiles['Emission_Optimized'][3]) / profiles['Immediate'][
        3]
}

# Create the Streamlit user interface
st.write("<h1 style='white-space: nowrap;'>EV Charging Station of HSB Living Lab</h1>", unsafe_allow_html=True)

# API Model selection
API_choice = st.radio("Select a API Model:", ("VE", "CETEK", "FerroampDcCharger", "Test"))

with st.spinner('Please wait...'):
    time.sleep(1)
st.success('Please select one of the following plans!')

# CSS style block to set the width of all buttons to the same value
css_style = """
    <style>
        div.stButton > button:first-child {
            width: 100%;
            height: 100px;
            display: block;
            margin: 0 auto;
        }
    </style>
"""

# Display the CSS style block
st.markdown(css_style, unsafe_allow_html=True)

# Create a layout with three columns
col1, col2, col3 = st.columns([1, 1, 1])

# Button in the first column with cost reduction percentage
with col1:
    cost_reduction_plan = st.button(
        f"Start charging with cost minimization\n **{total_cost_reduction['Cost_Optimized']:.2f}%** cost reduction")

# Button in the second column with CO2 reduction percentage
with col2:
    co2_reduction_plan = st.button(
        f"Start charging with CO2 minimization\n **{total_emission_reduction['Emission_Optimized']:.2f}%** CO2 reduction")

# Button in the third column with no percentage placeholder
with col3:
    direct_plan = st.button("Start charging immediately")

elapsed_time = 0
while True:
    if cost_reduction_plan or co2_reduction_plan or direct_plan:
        # Write charging profiles to the database
        db_manager.write_charging_profiles(profiles, transactionID, user_inputs)
        db_manager.write_opt_results(profiles, transactionID, user_inputs, cost_reduction_plan, co2_reduction_plan,
                                     API_choice)
        nav_page("app")
        ch_controller.send_charging_profile_to_charger(profiles, user_inputs, transactionID, cost_reduction_plan,
                                                       co2_reduction_plan, API_choice)
        break
    elif elapsed_time > 50:
        st.write("Time exceeded! Redirecting...")
        nav_page("app")
        break
    else:
        # Refresh the page every second to recalculate elapsed_time
        time.sleep(1)
        elapsed_time += 1
