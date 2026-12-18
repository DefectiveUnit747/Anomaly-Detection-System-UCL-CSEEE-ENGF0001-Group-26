import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion
import json

connected = False

def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        print("Client is connected")
        client.subscribe("bioreactor_sim/three_faults/telemetry/summary")
        connected = True
    else:
        print("Client is not connected")

def on_message(client, userdata, message):
    print(f"Message Received")
    print(str(message.payload.decode("utf-8")))
    writeDataToFile(message.payload.decode("utf-8"))

def writeDataToFile(jsonData):
    data = json.loads(jsonData)
    #if not data["faults"]["last_active"]:
    with open("ThreeFaultData.jsonl", "a") as file:
        print("Writing")
        file.write(jsonData + "\n")
    #else:
        #print("Skipping Faulted Data")


clientId = "localComputerCG"
port = 1883
broker = "engf0001.cs.ucl.ac.uk"

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
client.on_message = on_message
client.connect(broker, port, 60)
client.loop_forever()


#"bioreactor_sim/nofaults/telemetry/summary"

