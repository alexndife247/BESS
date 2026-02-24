import streamlit as st
import logging
from datetime import datetime, timedelta
import time
from config.config import CHARGING_PARAMS, VE_CONFIG
from modules.CETEK_charging_control_functions import createToken, connectorStatus, startCharger, enableCharger, stopCharger, \
    changeActiveCurrent, incrementTransactionID
from modules.VE_charging_control_functions import write_charge_profile, read_tag
from modules.FerroampDcCharger import send_power_FerroampDcCharger, stop_power_FerroampDcCharger

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ChargingController:
    def __init__(self):
        self.voltage = CHARGING_PARAMS['voltage']
        self.VE_token = VE_CONFIG["token"]
        self.VE_cp = VE_CONFIG["cp"]

    # Function to send the charging profile to the charger every hour
    def send_charging_profile_to_charger(self, profiles, user_inputs, transactionID,
                                         cost_reduction_plan, co2_reduction_plan, API_choice):
        tagID = user_inputs["tagID"]
        outlet = int(user_inputs["outlet"])
        duration = int(user_inputs["duration"])
        start_time = datetime.strptime(user_inputs["request_time"], "%Y-%m-%d %H:%M:%S")

        # deactivation of outlet
        if outlet == 1:
            st.session_state.block_outlet1 = True
        else:
            st.session_state.block_outlet2 = True

        # Extract power profile and delta time from the DB
        if cost_reduction_plan:
            opt_profile = profiles["Cost_Optimized"][0]
        elif co2_reduction_plan:
            opt_profile = profiles["Emission_Optimized"][0]
        else:
            opt_profile = profiles["Immediate"][0]
        time_slots = profiles["Immediate"][1]

        logger.info(f"Start time of charging will be at: {start_time}")
        logger.info(f"End time of charging will be at: {start_time + timedelta(minutes=duration * 60)}")

        # Wait for starting the charging process
        time.sleep((start_time - datetime.now()).seconds)
        init_flag = True
        for t in range(len(time_slots)):
            # Now `profiles` contains the queried profiles
            logger.info(f"Time: {datetime.now()} power of outlet {outlet} is {opt_profile[t]} kW for"
                        f"{time_slots[t] * 60} minutes")
            if API_choice == "CETEK":
                print("CETEK API has been selected")
                # send charging control signal to charger via setec  API
                CETEK_token = createToken()
                if connectorStatus(CETEK_token, tagID) == 'AVAILABLE':
                    transactionID = incrementTransactionID(transactionID)
                    enableCharger(CETEK_token, transactionID, tagID, outlet)
                    print(connectorStatus(CETEK_token, tagID))
                    time.sleep(10)
                    startCharger(CETEK_token, transactionID, tagID, outlet)
                    print(connectorStatus(CETEK_token, outlet))
                    time.sleep(10)
                    changeActiveCurrent(CETEK_token, f"{outlet}",
                                        f"{1000 * float(opt_profile[t]) / self.voltage}")
                    print(connectorStatus(CETEK_token, outlet))

            if API_choice == "VE":
                print("VE API has been selected")
                headers = {
                    "Authorization": f"Bearer {self.VE_token}",
                    "accept": "text/plain",
                    "Content-Type": "application/json-patch+json"
                }
                write_charge_profile(1000 * float(opt_profile[t]), headers, self.VE_cp, 1, int(outlet), tagID, init_flag)
                tag = "pause"
                # tag= "connected"
                value = read_tag(tag, self.VE_cp, headers)
                print(value)

            if API_choice == "FerroampDcCharger":
                print("FerroampDcCharger API has been selected")
                send_power_FerroampDcCharger(1000 * float(opt_profile[t]))

            if API_choice == "Test":
                logger.info("The control signal is not sent to the charger")

            time.sleep(time_slots[t] * 60 * 60)
            init_flag = False

        if API_choice == "CETEK":
            stopCharger(CETEK_token, transactionID, outlet)

        if API_choice == "FerroampDcCharger":
            stop_power_FerroampDcCharger()

        logger.info("Charging process has been finished.")

        # Activation of outlet
        if outlet == 1:
            st.session_state.block_outlet1 = False
        else:
            st.session_state.block_outlet2 = False
