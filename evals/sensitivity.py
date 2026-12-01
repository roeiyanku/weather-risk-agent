"""Sensitivity checks: does the hub ranking depend on choices we made?

1. The NOAA window length. Scores every hub with a 10-, 20- (the one we use) and 30-year window and reports:
  - each window's ranking, and how much each hub's rank moves vs 20 years
  - the Spearman rank correlation with the 20-year ranking (1.0 = identical order)
  - whether the top 3 investment priorities stay the same, since that is the business decision

Only the NOAA events (snow, cold, heat, wind) change with the window; FEMA events are long-term
county averages. Rates are counted over days with a reading, so gaps in older snowfall records
shrink the data used rather than looking like calm weather. Caveat: snowfall before 2006 is mostly
blank at Denver, Seattle and Atlanta, so for their snow events the 30-year window effectively uses
about 20 years. Temperature and wind are complete for all 30 years.

2. The days-lost estimates (our biggest assumption). Halves and doubles each of the 11 "days lost per
event" values, one at a time, and reports whether the top 3 stays the same.

Run:  python evals/sensitivity.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app import scoring  # noqa: E402

WINDOWS = [10, 20, 30]


def spearman(order_a, order_b):
    """Spearman rank correlation between two orderings of the same hubs (no ties)."""
    rank_b = {hub: i for i, hub in enumerate(order_b)}
    n = len(order_a)
    d2 = sum((i - rank_b[hub]) ** 2 for i, hub in enumerate(order_a))
    return 1 - 6 * d2 / (n * (n * n - 1))


def main():
    results = {years: scoring.score_all(years) for years in WINDOWS}
    orders = {years: [s["hub_id"] for s in scores] for years, scores in results.items()}
    base = orders[scoring.WINDOW_YEARS]
    windows = {years: scores[0]["noaa_window"] for years, scores in results.items()}

    print("Hub disruption days per year, by NOAA window length\n")
    print(f"{'Hub':<13}" + "".join(f"{f'{y} yr ({windows[y]})':>22}" for y in WINDOWS))
    totals = {y: {s["hub_id"]: (s["total_disruption_days"], i + 1) for i, s in enumerate(results[y])}
              for y in WINDOWS}
    for hub_id in base:
        name = scoring.load_hubs()[hub_id]["name"]
        print(f"{name:<13}" + "".join(f"{f'{totals[y][hub_id][0]:.1f}  (#{totals[y][hub_id][1]})':>22}"
                                      for y in WINDOWS))

    print()
    for years in WINDOWS:
        top3 = [scoring.load_hubs()[h]["name"] for h in orders[years][:3]]
        moves = max(abs(orders[years].index(h) - base.index(h)) for h in base)
        same = "same" if set(orders[years][:3]) == set(base[:3]) else "DIFFERENT"
        print(f"{years} yr: Spearman vs 20 yr = {spearman(orders[years], base):.3f}, "
              f"largest rank move = {moves}, top 3 = {', '.join(top3)} ({same})")

    print("\nNote: snowfall before 2006 is mostly blank at Denver, Seattle and Atlanta, so their 30-year "
          "snow rates effectively use about 20 years. Temperature and wind cover all 30 years.")

    days_lost_check(base)


def days_lost_check(base):
    """Halve and double each event's days-lost estimate, one at a time: does the top 3 survive?"""
    names = scoring.load_hubs()
    print("\nDays-lost assumptions: each estimate halved and doubled, one at a time\n")
    kept, total = 0, 0
    for event in scoring.EVENTS:
        original = event["days"]
        for factor in (0.5, 2.0):
            event["days"] = original * factor
            order = [s["hub_id"] for s in scoring.score_all()]
            event["days"] = original
            total += 1
            same = set(order[:3]) == set(base[:3])
            kept += same
            if not same:
                print(f"  {event['label']}: {original:g} -> {original * factor:g} days per event changes the "
                      f"top 3 to {', '.join(names[h]['name'] for h in order[:3])} "
                      f"(Spearman {spearman(order, base):.2f})")
    print(f"Top 3 unchanged in {kept} of {total} cases.")


if __name__ == "__main__":
    main()
