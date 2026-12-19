"""Monthly estimates for a repeating workload, independent of the live runner."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Usage:
    samples: int
    input_tokens: int
    output_tokens: int
    cached_tokens: int
    cache_samples: int

    @property
    def cached_percent(self):
        return 100 * self.cached_tokens / self.input_tokens if self.input_tokens else 0.0


def measured_usage(rows):
    samples = [r for r in rows if r["status"] == 200
               and r["input_tokens"] is not None and r["output_tokens"] is not None]
    return Usage(
        len(samples),
        sum(r["input_tokens"] for r in samples),
        sum(r["output_tokens"] for r in samples),
        sum(r.get("cached_tokens") or 0 for r in samples),
        sum(r.get("cached_tokens") is not None for r in samples),
    )


def monthly_requests(steady, spike, steady_seconds, spike_seconds, idle, hours, days):
    cycle_seconds = idle + steady_seconds + spike_seconds
    per_cycle = steady * steady_seconds + spike * spike_seconds
    return per_cycle * (hours * days * 3600 / cycle_seconds)


def sample_month(volume, unit_cost, operating_days):
    """Spread the first month's forecast over a repeatable, illustrative 30-day calendar."""
    # Place operating days evenly. Use the same pattern across edits so changing a
    # price or traffic rate doesn't also change which days are busy.
    weights = [0] * 30
    normal = (88, 106, 71, 93, 117, 64, 52, 101, 79, 112)
    peaks = (210, 245, 218)
    peak_count = (operating_days + 9) // 10
    busy = {int((i + 0.65) * operating_days / peak_count): peaks[i]
            for i in range(peak_count)}
    for i in range(operating_days):
        day = i * 30 // operating_days
        weights[day] = busy.get(i, normal[i % len(normal)])

    total = sum(weights)
    days = []
    running = 0
    for day, weight in enumerate(weights, 1):
        running += weight
        requests = volume * (weight / total) if total else 0
        cumulative = volume * (running / total) if total else 0
        relative = weight * operating_days / total if total and volume else 0
        days.append({
            "day": day, "requests": requests, "cost": requests * unit_cost,
            "spend": cumulative * unit_cost,
            "peak": f"+{relative - 1:.0%}" if relative >= 1.4 else "",
        })
    return days


def cost_per_request(inputs, outputs, cached_percent, input_rate, cache_rate, output_rate):
    if inputs is None or outputs is None:
        return None
    cached = inputs * cached_percent / 100
    return ((inputs - cached) * input_rate + cached * cache_rate + outputs * output_rate) / 1e6


def forecast(volume, unit_cost, growth, variation):
    months = []
    for month in range(1, 13):
        requests = volume * (1 + growth / 100) ** (month - 1)
        expected = requests * unit_cost
        months.append({
            "month": month, "requests": requests, "expected": expected,
            "low": expected * (1 - variation / 100),
            "high": expected * (1 + variation / 100),
        })
    return months


def cumulative_totals(months):
    totals = dict.fromkeys(("requests", "expected", "low", "high"), 0)
    running = []
    for month in months:
        for field in totals:
            totals[field] += month[field]
        running.append({"month": month["month"], **totals})
    return running
