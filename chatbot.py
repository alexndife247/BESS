import streamlit as st
import google.generativeai as genai
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
from config.config import Gemini_API_CONFIG

# Gemini API Key
Gemini_API_KEY = url = Gemini_API_CONFIG["Gemini_API_KEY"]


# Function to interact with Gemini API
def ask_gemini(query):
    genai.configure(api_key=Gemini_API_KEY)
    model = genai.GenerativeModel("gemini-1.5-pro")

    if "price" in query.lower():
        prompt = f"""
        You are a Python code assistant. Generate Python code based on the following query without providing any
         explanations. Use the given details and requirements below:
        1. Import the following module: `from modules.influx_client import InfluxDBManager`
        2. Initialize the database manager using: `db_manager = InfluxDBManager()`
        3. Retrieve day-ahead price data using: `db_manager.get_DA_prices(start_time, end_time)`
           - The `start_time` and `end_time` parameters should be strings formatted as '%Y-%m-%dT%H:%M:%SZ'.
           - The method returns a DataFrame with the following columns: `['_time', 'price']`.
        4. In the query for reading price data from InfluxDB:
           - Use `_time` to read timestamps.
           - Use `price` to read price values.

        Query: '{query}'
        """
        response = model.generate_content(prompt)

        code = response.text.strip("```python\n").strip("```")
        # Safely execute the code
        return code

    if "demand" or "load" or "solar" or "pv" in query.lower():
        prompt = f"""
        You are a Python code assistant. Generate Python code based on the following query without providing any
         explanations. Use the given details and requirements below:
        1. Import the following module: `from modules.influx_client import InfluxDBManager`
        2. Initialize the database manager using: `db_manager = InfluxDBManager()`
        3. Retrieve data using: `db_manager.get_hsb_data(start_time, end_time)`
           - The `start_time` and `end_time` parameters should be strings formatted as '%Y-%m-%dT%H:%M:%SZ'.
           - The method returns a DataFrame with the following columns: `['_time', 'avg_pload', 'avg_pvp']`.
           - The avg_pload is the average hourly power demand.
           - The avg-pvp is the average hourly pv generation.
        4. In the query for reading data from InfluxDB:
           - Use `_time` to read timestamps.
           - Use filter(fn: (r) => r["_measurement"] == "hsb_data".

        Query: '{query}'
        """

        response = model.generate_content(prompt)

        code = response.text.strip("```python\n").strip("```")
        # Safely execute the code
        return code


# Streamlit UI
st.title("Chatbot Assistant for Visualizing Data and Results")

# User query
user_query = st.text_input("Ask the Chatbot about Day ahead price, HSB load demand and PV generation:",
                           placeholder="e.g., Plot the maximum daily price for the last 30 days.")

# Generate and execute code
if st.button("Generate & Run Code"):
    if not user_query:
        st.warning("Please enter a query.")
    else:
        try:
            # Get Python code from Gemini
            st.write("Generating code...")
            python_code = ask_gemini(user_query)
            st.code(python_code, language="python")

            # Execute the code
            exec_globals = {"plt": plt, "pd": pd, "np": np}
            exec(python_code, exec_globals)

            # Display plot if available
            buf = exec_globals.get("buf", None)
            if plt.get_fignums():  # check if figure exists.
                st.pyplot(plt)
            else:
                st.write("No plot was generated.")
        except Exception as e:
            st.error(f"An error occurred: {e}")
