import json
import statistics

FEATURES = ["temperature", "pH", "heaterPWM", "heaterEnergyWh"]

def loadResult(line, results):
    results["temperature"].append(line["temperature_C"]["mean"] - line["setpoints"]["temperature_C"])
    results["pH"].append(line["pH"]["mean"] - line["setpoints"]["pH"])
    results["heaterPWM"].append(line["actuators_avg"]["heater_pwm"])
    results["heaterEnergyWh"].append(line["heater_energy_Wh"])

def calculateMAD(data):
    median = statistics.median(data)
    return statistics.median([abs(i - median) for i in data])

def calculateHeaterEffExpected(path="noFaultData.jsonl"):
    efficiencies = []

    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            reading = json.loads(line)
            pwm = reading["actuators_avg"]["heater_pwm"]
            samples = reading["window"]["samples"]

            if pwm > 0 and samples > 0:
                efficiencies.append(
                    reading["heater_energy_Wh"] / (pwm * samples)
                )

    if not efficiencies:
        raise ValueError("No valid heater efficiency readings found")

    return statistics.median(efficiencies)

def calculateFinalResults(path="noFaultData.jsonl"):
    results = {name: [] for name in FEATURES}
    lineNumber = 0

    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            lineNumber += 1
            loadResult(json.loads(line), results)

    finalResults = {}
    for name in FEATURES:
        finalResults[name] = {
            "median": statistics.median(results[name]),
            "MAD": calculateMAD(results[name])
        }
    return finalResults

if __name__ == "__main__":
    for name, stats in calculateFinalResults().items():
        print(name, stats)
    print("heaterEffExpected: ", calculateHeaterEffExpected())
