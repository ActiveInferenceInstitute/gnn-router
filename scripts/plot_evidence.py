"""Draw the manuscript figure from the retained JSON using matplotlib 3.10.8."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

PAPER = Path(__file__).resolve().parents[1] / "docs/manuscript"
evidence = json.loads((PAPER / "evidence.json").read_text())
labels = evidence["target_labels"]
rows = [
    [
        dict(zip(item["labels"], item["probabilities"], strict=True))[key]
        for key in labels
    ]
    for item in evidence["inputs"]
]
rows.append(evidence["mixture"])
names = [row["source"].split(".")[0].capitalize() for row in evidence["inputs"]] + [
    "3:1 mixture"
]
fig, ax = plt.subplots(figsize=(6.5, 2.2), layout="constrained")
fig.patch.set_facecolor("white")
for i, (left, right) in enumerate(rows):
    ax.barh(i, left, color="#202020", height=0.57)
    ax.barh(i, right, left=left, color="#dedede", height=0.57)
    ax.text(
        left / 2,
        i,
        f"{labels[0]} {left:.2f}",
        ha="center",
        va="center",
        color="white",
        fontsize=10,
    )
    ax.text(
        left + right / 2,
        i,
        f"{labels[1]} {right:.2f}",
        ha="center",
        va="center",
        color="#141414",
        fontsize=10,
    )
ax.set_yticks(range(len(rows)), names)
ax.invert_yaxis()
ax.set(xlim=(0, 1), xlabel="Probability on the receiving port's ordered states")
ax.set_xticks([0, 0.25, 0.5, 0.75, 1])
ax.tick_params(length=0, pad=5)
ax.spines[["left", "top", "right"]].set_visible(False)
fig.savefig(PAPER / "figures/label-alignment.png", dpi=200)
