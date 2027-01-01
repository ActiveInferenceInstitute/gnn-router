"""Draw the routing manuscript from the two retained measurement files."""

import argparse
import json
import re
from math import isclose
from pathlib import Path

from research_graphics import (
    GOLD,
    INK,
    MINT,
    MUTED,
    RUST,
    TEAL,
    WHITE,
    publish,
)
from research_graphics import (
    Plate as SourcePlate,
)

SOURCE = Path(__file__).resolve().parents[1] / "docs" / "manuscript"


# Match the publisher's named inks without changing the shared graphics module.
# Keep enough contrast for both white bar labels and dark cover backgrounds.
_PRINT = {
    "#10283D": "#141414",
    "#41576B": "#505050",
    "#F1F5F5": "#f8f8f8",
    "#FFFFFF": "#ffffff",
    "#BACCD3": "#bcbcbc",
    "#087564": "#292929",
    "#FFBC62": "#a8a8a8",
    "#61E1CA": "#f3f3f3",
    "#3962BA": "#333333",
    "#A3411D": "#676767",
}


class Plate(SourcePlate):
    """Use neutral inks and fail on an unreviewed publisher palette."""

    def svg(self):
        return re.sub(
            r"#[a-fA-F0-9]{6}\b",
            lambda mark: _PRINT[mark[0].upper()],
            super().svg(),
        )


def plate(title, n):
    return Plate("GNN Router    /    Evidence transport", title, n)


def draw(data, batch):
    outdoor, indoor = data["inputs"]
    cold, warm = data["target_labels"]
    if (
        (cold, warm) != ("cold", "warm")
        or indoor["labels"] != [warm, cold]
        or outdoor["labels"] != [cold, warm]
    ):
        raise ValueError("The illustrated permutation has changed")
    a, b = outdoor["probabilities"]
    d, c = indoor["probabilities"]
    wa, wb = (data["weights"][x["source"]] for x in (outdoor, indoor))
    mixture = (wa * a + wb * c) / (wa + wb)
    product = a * c / (a * c + b * d)
    for key, p in (("mixture", mixture), ("bayes", product)):
        if any(
            not isclose(x, y, abs_tol=1e-12)
            for x, y in zip(data[key], [p, 1 - p], strict=True)
        ):
            raise ValueError(f"Inconsistent {key} mass")
    pages = {}
    p = pages["cover"] = plate("Two readings, one alphabet", 0)
    # Each strand contributes one unit of mass to the weighted mixture.
    total = 100
    count_a, count_c = (
        round(total * wa * a / (wa + wb)),
        round(total * wb * c / (wa + wb)),
    )
    n_a = round(total * wa / (wa + wb))
    if not isclose((count_a + count_c) / total, mixture):
        raise ValueError("Cover needs a finer sampling grid")
    for j in range(total):
        first = j < n_a
        is_cold = j < count_a if first else j < n_a + count_c
        rank = (
            (j if first else count_a + j - n_a)
            if is_cold
            else (count_a + count_c + j - count_a if first else j)
        )
        y1, y2 = (
            260 + 5 * j + (78 if not first else 0),
            275 + 5 * rank + (38 if not is_cold else 0),
        )
        p.curve(60, y1, 940, y2, MINT if is_cold else GOLD, 3)
    p.text(55, 225, "WEIGHTED, ALIGNED", 24, WHITE, bold=True)
    p.text(945, 225, "LINEAR POOL", 24, WHITE, bold=True, end=True)
    p.text(52, 950, f"{mixture:.0%}  cold", 60, MINT, bold=True)
    p.text(948, 950, f"{1 - mixture:.0%}  warm", 60, GOLD, bold=True, end=True)
    p.text(
        55, 1010, f"Outdoor and indoor estimates combined at {wa} to {wb}.", 28, WHITE
    )

    p = pages["alignment"] = plate("Position changes meaning", 1)
    p.text(50, 243, "INDOOR SOURCE", 24, MUTED, bold=True)
    p.text(950, 243, "STATION TARGET", 24, MUTED, end=True, bold=True)
    for i, (name, mass, color) in enumerate([(warm, d, RUST), (cold, c, TEAL)]):
        y, z = 355 + 220 * i, 575 - 220 * i
        p.curve(297, y, 703, z, WHITE, 40)
        p.curve(297, y, 703, z, color, 18)
        for x, v in [(50, y), (701, z)]:
            p.rect(x, v - 56, 249, 112, color, 12)
            p.text(
                x + 124,
                v + 10,
                f"{name}  {mass:.1f}",
                32,
                WHITE,
                bold=True,
                center=True,
            )
    p.text(50, 740, "Cold probability by input", 32, bold=True)
    p.text(50, 812, f"Outdoor   {a:.2f}                 Indoor   {c:.2f}", 34, TEAL)
    p.note(
        "Match each probability to its label.",
        f"Taking slot zero as cold would substitute {d:.2f} for {c:.2f} indoors.",
    )

    p = pages["reducers"] = plate("The same pair, two questions", 2)
    p.text(50, 232, "COLD    /    LEFT", 24, TEAL, bold=True)
    p.text(950, 232, "WARM    /    RIGHT", 24, RUST, bold=True, end=True)
    p.pair(312, "Outdoor", a)
    p.pair(458, "Indoor, aligned", c)
    p.line(50, 556, 950, 556)
    p.pair(637, f"Weighted mean  ({wa} to {wb})", mixture)
    p.pair(794, "Normalized product", product)
    p.note(
        "Only the product uses conditional independence.",
        "The modeler supplies this assumption and a uniform prior.",
    )

    p = pages["identity"] = plate("One batch, one identity", 3)
    ranks = data["schedule"]["ranks"]
    if not data["same_id_after_reversing_input"] or set(data["refusals"]) != {
        "removed_relabel",
        "swapped_action_owner",
        "reused_bayesian_evidence",
    }:
        raise ValueError("Recheck reversal and negative controls")
    for i, name in enumerate(("outdoor", "indoor")):
        y = 272 + 140 * i
        p.curve(330, y, 670, 342, TEAL, 6)
        p.rect(50, y - 47, 310, 94, INK, 9)
        p.text(205, y + 9, f"{name}   ·   rank {ranks[name]}", 26, WHITE, center=True)
    p.rect(641, 295, 309, 94, TEAL, 9)
    p.text(795, 352, f"station   ·   rank {ranks['station']}", 26, WHITE, center=True)
    p.text(50, 550, "Reversing input order preserves the delivery ID.", 30, bold=True)
    p.line(50, 600, 950, 600)
    for i, label in enumerate(
        [
            "Missing label conversion",
            "Repeated Bayesian evidence ID",
            "Action assigned to the wrong agent",
        ]
    ):
        p.text(50, 676 + 84 * i, label, 28)
        p.text(950, 676 + 84 * i, "REFUSED", 24, RUST, bold=True, end=True)
    p.note(
        "Stable ordering does not certify the source.",
        f"Delivery fingerprint     {data['delivery'][:31]}…",
    )

    p = pages["batch"] = plate("Fewer process launches", 4)
    timings = batch["median_elapsed_ms"]
    counts = batch["cli_processes_per_trial"]
    p.text(
        50,
        245,
        f"{batch['destinations']} destinations   /   {batch['repeats']} trials   /   {batch['system']}",
        29,
        MUTED,
    )
    for i, key in enumerate(("single", "batch")):
        y = 347 + i * 270
        color = INK if i == 0 else TEAL
        p.text(50, y, ["Separate routes", "Batched routes"][i], 30, color, bold=True)
        p.text(950, y, f"{timings[key]:,.3f} ms", 34, color, end=True)
        p.rect(50, y + 30, 900 * timings[key] / max(timings.values()), 55, color)
        for j in range(counts[key]):
            p.rect(50 + 44 * j, y + 122, 30, 30, color, 4)
        p.text(950, y + 146, f"CLI processes     {counts[key]}", 26, MUTED, end=True)
    p.note(
        f"Median elapsed time ratio    {timings['single'] / timings['batch']:.2f} to 1",
        "One retained workload with identical delivery digests.",
    )
    return pages


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    publish(
        SOURCE / "figures",
        draw(
            *(
                json.loads((SOURCE / f).read_text())
                for f in ("evidence.json", "batch-measurement.json")
            )
        ),
        args.check,
    )
