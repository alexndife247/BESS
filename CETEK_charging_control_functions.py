import os
import requests
import json


# Functions for sending charging control signals to chargers
# Retrieve access token (authentication)
def createToken():
    # print("createToken")
    client_id = os.getenv("client_id")
    client_secret = os.getenv("client_secret")
    APIServer = os.getenv("APIServer")

    url = APIServer + "/oauth2/token"
    data = {
        'grant_type': 'client_credentials',
        'scope': 'chargeportalservices'
    }

    response = requests.post(url, data=data, auth=(client_id, client_secret))
#    print(response.text)                           #debugging
#    print(response)                                 #debugging
    acc_response_json = response.json()  # Convert response to json object
    acc_token = acc_response_json["access_token"]  # Get the access token from the json object
    return (acc_token)  # Return the access token so that it can be used later


# Get Connector Status
def connectorStatus(token, outletID):
    # print("connectorStatus")
    APIServer = os.getenv("APIServer")
    if outletID == 1:
        outlet = "836c967e-40c7-46db-a9fd-37eedcb32baf"
    else:
        outlet = "edc0a623-e91f-4938-803c-6331866f4b8d"
    headers = {
        'Authorization': 'Bearer ' + token,
    }
    url = APIServer + "/ServicesApi/rest/charger/status/" + outlet
    response = requests.get(url, headers=headers)
    responseJSON = json.loads(response.text)
    status = responseJSON["status"]
#    print(response)
#    print(response.text)
#    print(status)
    return (status)


# Start Charger
# Send the request to activate the connector on the charge station
def startCharger(token, transactionId, tagID, outletID):
    print("startCharger")
    APIServer = os.getenv("APIServer")
    if (outletID == 1):
        outlet = "836c967e-40c7-46db-a9fd-37eedcb32baf"
    else:
        outlet = "edc0a623-e91f-4938-803c-6331866f4b8d"
    tagIDSTR = "\"" + tagID + "\""
    headers = {
        'Authorization': 'Bearer ' + token,
        'Content-Type': 'application/json',
    }
    url = APIServer + "/ServicesApi/rest/charger/uuid/start"
    data = '{"evseId":' + outlet + ',"tagId":' + tagIDSTR + ', "transactionId":' + transactionId + '}'
    response = requests.post(url, headers=headers, data=data)
    # print(data)
    print(response.text)


# Enable charger
def enableCharger(token, transactionId, tagID, outletID):
    print("enableCharger")
    APIServer = os.getenv("APIServer")
    if (outletID == 1):
        outlet = "836c967e-40c7-46db-a9fd-37eedcb32baf"
    else:
        outlet = "edc0a623-e91f-4938-803c-6331866f4b8d"
    tagIDSTR = "\"" + tagID + "\""
    headers = {
        'Authorization': 'Bearer ' + token,
        'Content-Type': 'application/json',
    }
    url = APIServer + "/ServicesApi/rest/charger/uuid/start"
    data = '{"evseId":' + outlet + ',"tagId":' + tagIDSTR + ', "transactionId":' + transactionId + '}'
    response = requests.post(url, headers=headers, data=data)
    # print(data)
    print(response.text)


# Stop Charger
def stopCharger(token, transactionID, outletID):
    print("stopCharger")
    APIServer = os.getenv("APIServer")
    if (outletID == 1):
        outlet = "836c967e-40c7-46db-a9fd-37eedcb32baf"
    else:
        outlet = "edc0a623-e91f-4938-803c-6331866f4b8d"
    headers = {
        'Authorization': 'Bearer ' + token,
        'Content-Type': 'application/json',
    }
    url = APIServer + "/ServicesApi/rest/charger/uuid/stop"
    data = '{"evseId" : ' + outlet + ', "transactionId" :' + transactionID + '}'
    response = requests.post(url, headers=headers, data=data)
    # print(data)
    print(response)


# Notify Stop (request sent by charger)
# Server Response

# Change Active Current (amps)
def changeActiveCurrent(token, connector, current):
    print("changeActiveCurrent")
    APIServer = os.getenv("APIServer")
    headers = {
        'Authorization': 'Bearer ' + token,
        'Content-Type': 'application/json',
    }
    url = APIServer + "/ServicesApi/rest/charger/changeactivecurrent"
    data = '{"current":' + current + ', "chargeboxidentity": "000005354-1","connectorid":' + connector + '}'
    response = requests.post(url, headers=headers, data=data)
    print(response)
    print(response.text)


def incrementTransactionID(currentID):
    # print("incrementing transaction ID") print(currentID) Convert the format of the transactionID to an array of
    # the format [8,4,4,4,12] where each integer is the length of that substring
    splitID = currentID.split("-")
    # Join all the array elements to one single string
    fullString = ''.join(map(str, splitID))
    # Convert the single string to an integer
    integerID = int(fullString)
    # Increment the integer
    integerID += 1
    # Convert the integer back to a string
    incrementedStringID = str(integerID)
    # Fill the integer with zeroes until it is the correct length
    filledIncrementedStringID = incrementedStringID.zfill(8 + 4 + 4 + 4 + 12)
    # Add back the hyphens and add quotation marks to the beginning and end of the string (might be unnecessary)
    newTransactionID = filledIncrementedStringID[:8] + "-" + filledIncrementedStringID[
                                                             8:12] + "-" + filledIncrementedStringID[
                                                                           12:16] + "-" + filledIncrementedStringID[
                                                                                          16:20] + "-" + filledIncrementedStringID[
                                                                                                         20:32]
    # print(newTransactionID)
    # return the new transactionID which has been incremented by 1 and retains the same format
    return (newTransactionID)


