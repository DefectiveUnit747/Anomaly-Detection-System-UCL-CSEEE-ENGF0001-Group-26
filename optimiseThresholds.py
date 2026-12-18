import json, copy
import numpy as np
import matplotlib.pyplot as plt
from scipy.ndimage import uniform_filter
from detector import Detector

FAULTS = ["therm_voltage_bias", "ph_offset_bias", "heater_power_loss"]
template = Detector()          # reads the baseline once; each run uses a fresh copy

def load(path):
    return [json.loads(l)["raw"] for l in open(path) if l.strip()]

def on(s):
    return bool(s[0] if isinstance(s, list) else s)

def truth(raws, fault):
    return np.array([any(f["name"] == fault for f in r["faults"]["last_active"]) for r in raws])

def predict(raws, fault, **params):
    det = copy.deepcopy(template)
    for k, v in params.items():
        setattr(det, k, v)
    return np.array([on(det.isThereAnAnomaly(r)[fault]) for r in raws])

def f1(t, p):
    tp, fp, fn = (t & p).sum(), (~t & p).sum(), (t & ~p).sum()
    d = 2 * tp + fp + fn
    return 2 * tp / d if d else np.nan

def heatmap(datasets, fault, p1, v1, p2, v2):
    Z = np.full((len(v2), len(v1)), np.nan)
    for i, b in enumerate(v2):
        for j, a in enumerate(v1):
            scores = [f1(truth(d, fault), predict(d, fault, **{p1: a, p2: b})) for d in datasets]
            Z[i, j] = np.nanmean(scores)          # average over recordings
    Zs = uniform_filter(np.nan_to_num(Z), size=3, mode="nearest")   # prefer plateaus
    bi, bj = np.unravel_index(Zs.argmax(), Zs.shape)

    fig, ax = plt.subplots(figsize=(6, 5))
    im = ax.imshow(Z, origin="lower", aspect="auto", vmin=0, vmax=1, cmap="viridis")
    ax.set_xticks(range(len(v1)), [f"{v:g}" for v in v1], rotation=60, fontsize=7)
    ax.set_yticks(range(len(v2)), [f"{v:g}" for v in v2], fontsize=7)
    ax.set_xlabel(p1); ax.set_ylabel(p2); ax.set_title(f"F1 – {fault}")
    ax.plot(bj, bi, "r*", ms=14, label=f"chosen: {p1}={v1[bj]:g}, {p2}={v2[bi]:g}")
    cj = np.abs(np.array(v1) - getattr(template, p1)).argmin()
    ci = np.abs(np.array(v2) - getattr(template, p2)).argmin()
    ax.plot(cj, ci, "wo", mfc="none", ms=12, label="current")
    ax.legend(fontsize=7, loc="lower right")
    fig.colorbar(im, label="F1"); fig.tight_layout()
    fig.savefig(f"grid_{fault}_{p1}_{p2}.png", dpi=300)
    return Z

datasets = [load("detectorData2.jsonl")]       # add more recordings to average over

PAIRS = [
    ("therm_voltage_bias", "tempEnterZ", np.linspace(8, 60, 14), "tempLeaveZ", np.linspace(30, 200, 14)),
    ("ph_offset_bias", "phEnterJumpZ", np.linspace(2, 10, 9), "phEnterDevZ", np.linspace(2, 10, 9)),
    ("ph_offset_bias", "phLeaveJumpZ", np.linspace(4, 16, 13), "phLeaveDevZ", np.linspace(6, 24, 13)),
    ("heater_power_loss", "heaterEnterZ", np.linspace(-9, -2, 15), "heaterVotesNeeded", [1, 2, 3]),
]
for fault, p1, v1, p2, v2 in PAIRS:
    heatmap(datasets, fault, p1, v1, p2, v2)
plt.show()
