import time
import json
import tkinter as tk
from tkinter import ttk

chosenStream = "single_fault"
clientId = "localComputerCG"
port = 1883
broker = "engf0001.cs.ucl.ac.uk"
chosenTimeForTest = 60 * 60

inputSettings = {
    "lowerThreshold": 4,
    "upperThreshold": 5,
    "windowLength": 10,
    "minInWindow": 6,
    "meanThreshold": 3
}

results = {"TP": 0, "FP": 0, "TN": 0, "FN": 0}
records = []
with open("detectorData2.jsonl", "r", encoding="utf-8") as file:
    records = [json.loads(line) for line in file if line.strip()]

def faultNamesFor(record):
    raw = record.get("raw", record)
    return {
        fault["name"] if isinstance(fault, dict) else fault
        for fault in raw.get("faults", {}).get("last_active", [])
    }


allFaultNames = set().union(
    *(faultNamesFor(record) | set(record.get("faultNames", [])) for record in records)
)
perFaultResults = {
    name: {"TP": 0, "FP": 0, "TN": 0, "FN": 0}
    for name in allFaultNames
}

for record in records:
        trueFaults = faultNamesFor(record)
        predictedFaults = set(record.get("faultNames", []))
        trueAnomaly = bool(trueFaults)
        predictedAnomaly = bool(record.get("detector", {}).get("flag", predictedFaults))

        if trueAnomaly and predictedAnomaly:
            results["TP"] += 1
        elif trueAnomaly:
            results["FN"] += 1
        elif predictedAnomaly:
            results["FP"] += 1
        else:
            results["TN"] += 1

        for faultName, counts in perFaultResults.items():
            actual = faultName in trueFaults
            predicted = faultName in predictedFaults
            if actual and predicted:
                counts["TP"] += 1
            elif actual:
                counts["FN"] += 1
            elif predicted:
                counts["FP"] += 1
            else:
                counts["TN"] += 1

readingCount = len(records)

def printMetrics(title, counts):
    tp, fp, tn, fn = (counts[key] for key in ("TP", "FP", "TN", "FN"))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    accuracy = (tp + tn) / (tp + fp + tn + fn) if tp + fp + tn + fn else 0.0
    falsePositiveRate = fp / (fp + tn) if fp + tn else 0.0

    print(f"{title}")
    print(f"  TP {tp:4}  FP {fp:4}  TN {tn:4}  FN {fn:4}")
    print(
        f"  Precision {precision:.3f}  Recall {recall:.3f}  "
        f"F1 {f1:.3f}  FPR {falsePositiveRate:.3f}"
    )


def metricValues(counts):
    tp, fp, tn, fn = (counts[key] for key in ("TP", "FP", "TN", "FN"))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    accuracy = (tp + tn) / (tp + fp + tn + fn) if tp + fp + tn + fn else 0.0
    falsePositiveRate = fp / (fp + tn) if fp + tn else 0.0
    return tp, fp, tn, fn, precision, recall, f1, accuracy, falsePositiveRate

def showResultsWindow():
    window = tk.Tk()
    window.title("Detector Run Results")
    window.minsize(980, 250)

    heading = ttk.Label(
        window,
        text=f"Detector Run Results — {readingCount} readings",
        font=("TkDefaultFont", 14, "bold"),
    )
    heading.pack(padx=12, pady=(12, 8), anchor="w")

    columns = (
        "result", "TP", "FP", "TN", "FN", "Precision", "Recall",
        "F1", "Accuracy", "FPR"
    )
    table = ttk.Treeview(window, columns=columns, show="headings")

    headings = {
        "result": "Result",
        "TP": "TP",
        "FP": "FP",
        "TN": "TN",
        "FN": "FN",
        "Precision": "Precision",
        "Recall": "Recall",
        "F1": "F1",
        "Accuracy": "Accuracy",
        "FPR": "False Positive Rate",
    }
    widths = {
        "result": 190,
        "TP": 60,
        "FP": 60,
        "TN": 60,
        "FN": 60,
        "Precision": 90,
        "Recall": 80,
        "F1": 70,
        "Accuracy": 85,
        "FPR": 130,
    }

    for column in columns:
        table.heading(column, text=headings[column])
        table.column(column, width=widths[column], anchor="center")
    table.column("result", anchor="w")

    def addRow(name, counts):
        values = metricValues(counts)
        tp, fp, tn, fn, precision, recall, f1, accuracy, falsePositiveRate = values
        table.insert(
            "",
            "end",
            values=(
                name, tp, fp, tn, fn,
                f"{precision:.3f}", f"{recall:.3f}", f"{f1:.3f}",
                f"{accuracy:.3f}", f"{falsePositiveRate:.3f}",
            ),
        )

    addRow("Overall (any fault)", results)
    for faultName, counts in sorted(perFaultResults.items()):
        addRow(faultName, counts)

    table.pack(fill="both", expand=True, padx=12, pady=(0, 12))
    window.mainloop()


print(f"\nDetector results — {readingCount} readings")
printMetrics("Overall (any fault)", results)
for faultName, counts in sorted(perFaultResults.items()):
    printMetrics(faultName, counts)

showResultsWindow()
