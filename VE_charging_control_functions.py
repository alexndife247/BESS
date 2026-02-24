import requests
import json
from datetime import datetime, timezone, timedelta
import time

# GET tooken

def get_token():
    # Specify the path to your JSON file
    # It can be added to the .env file
    file_path = "secrets.json"

    # Open the JSON file and load its contents
    with open(file_path, "r") as json_file:
        data = json.load(json_file)
    token = data["token"]
    return token


# READ A VALUE FROM A SPECIFIC TAG
def read_tag(tag, cp, headers):
    url = "https://v2x.fore.dev/api/external/" + cp + "/" + tag
    response = requests.get(url, headers=headers)
    value = response.json()
    return value


# WRITE A VALUE TO A SETPOINT
def write_charge_profile(value, headers, cp, dts, outlet, tagID, init_flag):
    url1 = 'https://v2x.fore.dev/api/external/transaction/' + cp + '/' + str(outlet) + '/' + tagID
    url2 = 'https://v2x.fore.dev/api/external/charging_profile/' + cp + '/' + str(outlet)
    # Current datetime in UTC
    current_time = datetime.now(timezone.utc)
    # Format current time for 'validFrom'
    valid_from_time = current_time.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    # Calculate 'validTo' by adding 'dts' hours and format it
    valid_to_time = (current_time + timedelta(hours=dts)).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

    # JSON data to send in the POST request
    data = {
        "chargingProfileId": 0,
        "transactionId": 0,
        "stackLevel": 0,
        "chargingProfilePurpose": "ChargePointMaxProfile",
        "chargingProfileKind": "Absolute",
        "validFrom": valid_from_time,
        "validTo": valid_to_time,
        "chargingSchedule": {
            "duration": dts*3600,
            "startSchedule": valid_from_time,
            "chargingRateUnit": "W",
            "chargingSchedulePeriod": [
                {
                    "startPeriod": 0,
                    "limit": value,
                    "numberPhases": 3
                }
            ],
            "minChargingRate": 0
        }
    }

    print(data)

    if init_flag:
        response1 = requests.post(url1, headers=headers)
        if response1.status_code == 200:
            print("Success response1:", response1.text)
        else:
            print(f"Error response1 {response1.status_code}: {response1.text}")
        time.sleep(5)

    response2 = requests.post(url2, headers=headers, data=json.dumps(data))
    if response2.status_code == 200:
        print("Success response2:", response2.text)
    else:
        print(f"Error response2 {response2.status_code}: {response2.text}")
