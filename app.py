"""Main application entry point."""
import streamlit as st
from streamlit.components.v1 import html
from datetime import datetime, timedelta
import threading
import random
from modules.data_service import DataService
from modules.influx_client import InfluxDBManager
from modules.validation import validate_charging_input
from modules.navigation import nav_page


def init_session_state():
    """Initialize session state variables."""
    if 'fetch_and_save_DA_prices' not in st.session_state:
        st.session_state.fetch_and_save_DA_prices = False
    if 'fetch_and_save_real_charging_profiles' not in st.session_state:
        st.session_state.fetch_and_save_real_charging_profiles = False
    if 'fetch_and_save_hsb_load_pv_profiles' not in st.session_state:
        st.session_state.fetch_and_save_hsb_load_pv_profiles = False
    if 'block_outlet1' not in st.session_state:
        st.session_state.block_outlet1 = False
    if 'block_outlet2' not in st.session_state:
        st.session_state.block_outlet2 = False


def create_ui():
    """Create the Streamlit user interface."""
    st.title("EV Charging Station of HSB Living Lab")

    # User inputs
    user_id = st.text_input("Your ID:", key="name")
    charging_method = st.radio(
        "Select charging method:",
        ("Unidirectional", "Bidirectional")
    )

    # Outlet selection
    available_outlets = []
    if not st.session_state.block_outlet1:
        available_outlets.append("1")
    if not st.session_state.block_outlet2:
        available_outlets.append("2")

    if available_outlets:
        outlet = st.radio(
            "Outlet",
            available_outlets,
            key="outlet_selection",
            horizontal=True
        )
    else:
        st.warning("No outlets available.")
        return None

    # Charging parameters
    duration = st.slider('Parking duration [h]', 1, 12)
    energy = st.slider('Energy demand [kWh]', 5, 30)
    max_current = st.slider('Maximum charging current [A]', 8, 32)

    # Round up to the nearest 5-minute mark
    def round_and_add_5_minutes(dt):
        minute = (dt.minute // 5 + 1) * 5
        rounded_time = dt.replace(second=0, microsecond=0, minute=0) + timedelta(minutes=minute)
        # Add 5 minutes
        result_time = rounded_time + timedelta(minutes=5)
        return result_time

    # Creat Transaction ID
    def transactionID(request_time):
        return (
            f"{random.randint(10000000, 99999999)}-"
            f"{random.randint(1000, 9999)}-"
            f"{random.randint(1000, 9999)}-"
            f"{random.randint(1000, 9999)}-"
            f"{request_time.strftime('%Y%m%d%H%M')}"
        )

    request_time = round_and_add_5_minutes(datetime.now())
    st.session_state.transactionID = transactionID(request_time)

    return {
        "user_id": user_id,
        "transactionID": st.session_state.transactionID,
        "charging_method": charging_method,
        "outlet": outlet,
        "duration": duration,
        "energy": energy,
        "max_current": max_current,
        "request_time": request_time
    }


def main():
    # Initialize session state variables
    init_session_state()

    # Initialize services
    data_service = DataService()
    db_manager = InfluxDBManager()

    # Start the fetch_and_save_DA_prices thread only if it hasn't started
    if not st.session_state.fetch_and_save_DA_prices:
        try:
            threading.Thread(target=data_service.fetch_and_save_DA_prices).start()
            st.session_state.fetch_and_save_DA_prices = True
        except Exception as e:
            st.session_state.fetch_and_save_DA_prices = False
            st.error(f"Error starting thread for fetch and save DA prices: {e}")

    # Start the fetch_and_save_real_charging_profiles thread only if it hasn't started
    if not st.session_state.fetch_and_save_real_charging_profiles:
        try:
            threading.Thread(target=data_service.fetch_and_save_real_charging_profiles).start()
            st.session_state.fetch_and_save_real_charging_profiles = True
        except Exception as e:
            st.session_state.fetch_and_save_real_charging_profiles = False
            st.error(f"Error starting thread for fetch and save real charging profiles: {e}")

    # Start the fetch_and_save_real_charging_profiles thread only if it hasn't started
    if not st.session_state.fetch_and_save_hsb_load_pv_profiles:
        try:
            threading.Thread(target=data_service.fetch_and_save_hsb_load_pv_profiles).start()
            st.session_state.fetch_and_save_hsb_load_pv_profiles = True
        except Exception as e:
            st.session_state.fetch_and_save_hsb_load_pv_profiles = False
            st.error(f"Error starting thread for fetch and save HSB data: {e}")

    # Create UI and get user inputs
    session_data = create_ui()

    if session_data and st.button('Next'):
        if validate_charging_input(session_data)[0]:
            try:
                db_manager.write_user_preferences(session_data)
                nav_page("EMS")
            except Exception as e:
                st.error(f"Error starting charging session: {str(e)}")
        else:
            if validate_charging_input(session_data)[2] == "energy_max":
                st.error(f"The maximum energy that can be supplied is {validate_charging_input(session_data)[1]} kWh."
                         f" Please reduce the energy demand or "
                         "increase the parking duration.")
            else:
                st.error(f"The minimum energy that can be supplied is {validate_charging_input(session_data)[1]} kWh."
                         f" Please increase the energy demand.")


if __name__ == "__main__":
    main()
