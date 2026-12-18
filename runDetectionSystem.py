import json
import time

import paho.mqtt.client as mqtt

from detector import Detector


def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        print("Client is connected")
        client.subscribe(f"bioreactor_sim/{userdata['stream']}/telemetry/summary")
    else:
        print("Client is not connected")


def on_message(client, userdata, message):
    decodedDataLine = json.loads(message.payload.decode("utf-8"))
    detectorInstance = userdata["Detector"]

    faultNames = detectorInstance.isThereAnAnomaly(decodedDataLine)
    readingTime = time.strftime(
        "%H:%M:%S",
        time.localtime(decodedDataLine["window"]["end"]),
    )
    activeFaults = [
        name
        for name, state in faultNames.items()
        if (state[0] if isinstance(state, list) else state)
    ]

    if activeFaults:
        print(f"[{readingTime}]  ⚠ ANOMALY DETECTED")
        for faultName in activeFaults:
            print(f"             └─ {faultName}")
    else:
        print(f"[{readingTime}]  ✓ NORMAL")

    writeDataToFile(
        decodedDataLine,
        faultNames,
        userdata["stream"],
        detectorInstance,
    )


def writeDataToFile(jsonData, faultNames, stream, detectorInstance):
    faultStates = faultNames
    activeFaults = [
        name
        for name, state in faultStates.items()
        if (state[0] if isinstance(state, list) else state)
    ]
    writeDataToFile.readingNumber = getattr(writeDataToFile, "readingNumber", 0) + 1

    data = {
        "readingNumber": writeDataToFile.readingNumber,
        "stream": stream,
        "raw": jsonData,
        "trueFaults": jsonData["faults"]["last_active"],
        "faultStates": faultStates,
        "faultNames": activeFaults,
        "detector": {
            "flag": bool(activeFaults),
            "settings": {
                "temp": dict(vars(detectorInstance.temp), hist=None),
                "ph": dict(vars(detectorInstance.ph), hist=None),
                "tempSetpointRest": detectorInstance.tempSetpointRest,
                "heaterEffExpected": detectorInstance.heaterEffExpected,
                "heaterEnterZ": detectorInstance.heaterEnterZ,
            },
        },
    }

    with open("detectorData2.jsonl", "a") as file:
        json.dump(data, file)
        file.write("\n")


chosenStream = "three_faults"
clientId = "localComputerCG"
port = 1883
broker = "engf0001.cs.ucl.ac.uk"
chosenTimeForTest = 60 * 60

DetectorTest = Detector()
client = mqtt.Client(
    mqtt.CallbackAPIVersion.VERSION2,
    userdata={"stream": chosenStream, "Detector": DetectorTest},
)
client.on_connect = on_connect
client.on_message = on_message
client.connect(broker, port, 60)
client.loop_start()

time.sleep(chosenTimeForTest)

client.loop_stop()
client.disconnect()