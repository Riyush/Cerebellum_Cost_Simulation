"""Editable what-if analysis. No provider calls are made from the report."""

import altair as alt
import streamlit as st

from .projections import (
    cost_per_request, cumulative_totals, forecast, measured_usage, monthly_requests, sample_month,
)


def money(value):
    if 0 < value < 0.01:
        return "<$0.01"
    return f"${value:,.2f}" if value < 10000 else f"${value:,.0f}"


def reset_forecast():
    for key in list(st.session_state):
        if key.startswith("forecast_"):
            del st.session_state[key]


def toggle_sample():
    st.session_state.forecast_sample = not st.session_state.get("forecast_sample", False)
    # Streamlit removes a widget's value while it is off screen.
    if st.session_state.forecast_sample:
        st.session_state.forecast_saved_totals = st.session_state.forecast_cumulative
    else:
        st.session_state.forecast_cumulative = st.session_state.forecast_saved_totals


def assumptions(traffic, usage):
    with st.container(key="scenario"):
        title, reset = st.columns([3, 1])
        title.subheader("Traffic Assumptions")
        reset.button("Reset forecast", on_click=reset_forecast)
        st.caption("The test pattern repeats during operating hours, including the idle gap each cycle. "
                   "Changes update the forecast only. No new requests are sent.")
        a, b, c = st.columns(3)
        steady = a.number_input("Steady requests / second", 0,
                                value=traffic["steady"]["requests_per_second"], key="forecast_steady")
        spike = b.number_input("Spike requests / second", 0,
                               value=traffic["spike"]["requests_per_second"], key="forecast_spike")
        hours = c.number_input("Operating hours / day", 0.0, 24.0, 24.0, step=0.5, key="forecast_hours")
        steady_s = a.number_input("Steady duration (s)", 1,
                                  value=traffic["steady"]["duration_seconds"], key="forecast_steady_s")
        spike_s = b.number_input("Spike duration (s)", 1,
                                 value=traffic["spike"]["duration_seconds"], key="forecast_spike_s")
        days = c.number_input("Operating days / month", 0, 30, 30, key="forecast_days")
        idle = a.number_input("Idle gap (s)", 0, value=traffic["idle_before_first_request_seconds"],
                              key="forecast_idle")
        growth = b.number_input("Monthly growth (%)", -100, 100, 0, key="forecast_growth",
                                help="Compounds from month two. The GPU fleet stays fixed.")
        variation = c.number_input("Demand range (±%)", 0, 100, 20, key="forecast_range",
                                   help="Low and high scenarios vary requests by this percentage each month.")

        with st.expander("Cerebellum Pricing & Request Size", expanded=not usage.samples):
            st.caption("A token is a unit of text. Defaults use average tokens per successful request "
                       "with both counts reported. Unreported cache hits count as uncached.")
            a, b, c = st.columns(3)
            inputs = a.number_input("Input tokens / request", min_value=0.0,
                                    value=usage.input_tokens / usage.samples if usage.samples else None,
                                    key="forecast_inputs")
            outputs = b.number_input("Output tokens / request", min_value=0.0,
                                     value=usage.output_tokens / usage.samples if usage.samples else None,
                                     key="forecast_outputs")
            cached = c.number_input("Cached input (%)", 0.0, 100.0, usage.cached_percent,
                                    key="forecast_cached")
            input_rate = a.number_input("Input ($ / 1M tokens)", 0.0, value=0.75, format="%.3f",
                                        key="forecast_input_price")
            output_rate = b.number_input("Output ($ / 1M tokens)", 0.0, value=2.25, format="%.3f",
                                         key="forecast_output_price")
            cache_rate = c.number_input("Cached input ($ / 1M)", 0.0, value=0.375, format="%.3f",
                                        key="forecast_cache_price")
            st.caption("Starting rates use [Cerebellum Small, full weights]"
                       "(https://www.cerebellumlabs.ai/cloud/docs/models.md). "
                       f"Cache counts available for {usage.cache_samples:,} of {usage.samples:,} samples.")
        with st.expander("GPU Rental Pricing & Capacity"):
            st.caption("Starting price from [Lambda A10 on demand](https://lambda.com/instances). "
                       "Enter a different quote or adjust the fleet to meet your throughput needs.")
            a, b, c = st.columns(3)
            price = a.number_input("Price per GPU-hour ($)", 0.0, value=1.29, format="%.3f",
                                   key="forecast_gpu_price")
            gpus = b.number_input("GPUs rented", 1, value=1, key="forecast_gpus")
            billed = c.number_input("Billed hours / GPU / month", 0, 720, 720, key="forecast_billed")
            if billed < hours * days:
                st.warning("GPU rental hours are shorter than operating hours. This assumes the "
                           "work can be batched or GPUs can shut down during idle periods.")

        volume = monthly_requests(steady, spike, steady_s, spike_s, idle, hours, days)
        unit = cost_per_request(inputs, outputs, cached, input_rate, cache_rate, output_rate)
        gpu = price * billed * gpus
        # Keep the updated bill visible while editing below the chart.
        if unit is not None:
            st.html(f'<div class="scenario-total"><span>Month one · {volume:,.0f} requests</span>'
                    f'<b>Cerebellum {money(volume * unit)}</b><b>GPU rental {money(gpu)}</b></div>')
            with st.expander("How Monthly Requests and Cost Are Calculated"):
                cycle = idle + steady_s + spike_s
                per_cycle = steady * steady_s + spike * spike_s
                seconds = hours * days * 3600
                st.write(f"**One cycle** lasts {cycle:,} seconds including {idle:,} idle seconds. "
                         f"({steady:,} × {steady_s:,}) steady + ({spike:,} × {spike_s:,}) spike "
                         f"= **{per_cycle:,} requests**.")
                st.write(f"**Monthly requests** = {per_cycle:,} ÷ {cycle:,} × {hours:g} hours/day "
                         f"× {days} days × 3,600 seconds/hour = **{volume:,.0f}**.")
                st.caption(f"This applies the average rate across all {seconds:,.0f} operating seconds. "
                           "Partial cycles count proportionally.")
                st.write("**Cost per 1,000 requests** uses the average token counts per request "
                         "and prices per million tokens in the pricing settings above.")
                cache = inputs * cached / 100
                st.text(f"(({inputs - cache:,.4f} uncached × {input_rate:g}) + "
                        f"({cache:,.4f} cached × {cache_rate:g}) + "
                        f"({outputs:,.4f} output × {output_rate:g})) ÷ 1,000")
                st.text(f"{volume:,.2f} requests ÷ 1,000 × ${unit * 1000:,.9f} ≈ {money(volume * unit)}")
                st.caption("The forecast uses full precision before rounding the displayed values.")
    return volume, unit, growth, variation, gpu, gpus, billed, max(steady, spike), days, price


def sample_chart(month, unit, operating_days):
    days = sample_month(month["requests"], unit, operating_days)
    if not month["requests"]:
        st.info("This month has no traffic. Increase the request rate or operating time to see daily variation.")
        return
    base = alt.Chart(alt.Data(values=days)).encode(
        x=alt.X("day:O", title="Day of month",
                axis=alt.Axis(labelAngle=0, values=[1, 5, 10, 15, 20, 25, 30])),
        tooltip=[alt.Tooltip("day:O", title="Day"),
                 alt.Tooltip("requests:Q", title="Daily requests", format=",.0f"),
                 alt.Tooltip("cost:Q", title="Daily cost", format="$,.2f"),
                 alt.Tooltip("spend:Q", title="Total to date", format="$,.2f")])
    bars = base.mark_bar(cornerRadiusTopLeft=2, cornerRadiusTopRight=2).encode(
        y=alt.Y("requests:Q", title="Daily requests",
                axis=alt.Axis(format="~s", orient="right", grid=False, tickCount=4)),
        color=alt.condition("datum.peak !== ''", alt.value("#f9b764"), alt.value("#dceafe")))
    cost = base.encode(y=alt.Y("spend:Q", title="Spend to date",
                               axis=alt.Axis(format="$~s", tickCount=5, orient="left"),
                               scale=alt.Scale(domain=[0, month["expected"] * 1.2 or 1])))
    line = cost.mark_line(color="#285ec6", strokeWidth=3)
    peaks = cost.transform_filter("datum.peak !== ''")
    dots = peaks.mark_circle(size=74, color="#bc570c", opacity=1, stroke="white")
    labels = peaks.mark_text(dy=-14, color="#913c00", fontWeight="bold").encode(text="peak:N")
    chart = (bars + (line + dots + labels)).resolve_scale(y="independent")
    draw_chart(chart, 222)
    st.write(f"**{money(month['expected'])}** in month one · {month['requests']:,.0f} requests")
    if operating_days == 1:
        explanation = "All requests fall on the one operating day."
    else:
        average = month["requests"] / operating_days
        explanation = (f"Orange bars mark days at least 40% above the average of {average:,.0f} "
                       "requests per operating day.")
        if unit:
            explanation += " More requests make the blue spending line steeper."
    st.caption(f"Illustrative daily traffic with the same monthly total. {explanation}")


def draw_chart(chart, height):
    chart = (chart.properties(height=height, background="white")
             .configure_view(stroke=None)
             .configure_axis(labelColor="#536481", titleColor="#536481", gridColor="#e9eef5",
                             domain=False, ticks=False))
    st.altair_chart(chart, theme=None)


def trend(months, unit, operating_days):
    sample = st.session_state.get("forecast_sample", False)
    title, switch = st.columns([2, 1])
    title.subheader("Sample Month" if sample else "12-Month Outlook")
    switch.button("12-Month Outlook" if sample else "Sample Month", on_click=toggle_sample)
    if sample:
        sample_chart(months[0], unit, operating_days)
        return
    cumulative = st.toggle("Show cumulative totals", value=True, key="forecast_cumulative")
    totals = cumulative_totals(months)
    data = totals if cumulative else months
    base = alt.Chart(alt.Data(values=data)).encode(
        x=alt.X("month:O", title="Month", axis=alt.Axis(labelAngle=0)))
    ceiling = max(m["high"] for m in data) * 1.05 or 1
    scale = alt.Scale(domain=[0, ceiling], nice=False)
    band = base.mark_area(color="#dceafe").encode(
        y=alt.Y("low:Q", scale=scale, axis=None), y2="high:Q")
    line = base.mark_line(color="#285ec6", strokeWidth=3, point=True).encode(
        y=alt.Y("expected:Q", scale=scale, title="Spend", axis=alt.Axis(format="$~s", tickCount=5)),
        tooltip=[alt.Tooltip("month:O", title="Month"),
                 alt.Tooltip("requests:Q", title="Requests", format=",.0f"),
                 alt.Tooltip("expected:Q", title="Expected", format="$,.2f"),
                 alt.Tooltip("low:Q", title="Low", format="$,.2f"),
                 alt.Tooltip("high:Q", title="High", format="$,.2f")])
    chart = band + line
    if unit and data[0]["requests"]:
        # One line with two equivalent scales, since spend is proportional to requests.
        volume = base.mark_line(opacity=0).encode(
            y=alt.Y("requests:Q", title="Requests", scale=alt.Scale(domain=[0, ceiling / unit], nice=False),
                    axis=alt.Axis(format="~s", orient="right", tickCount=5, grid=False)))
        chart = band + volume + line
    draw_chart(chart.resolve_scale(y="independent"), 200)
    year = totals[-1]
    st.write(f"**{money(year['expected'])}** over 12 months · {year['requests']:,.0f} requests")
    st.caption("The shaded area shows the low and high demand scenarios.")


def compare(expected, unit, gpu, gpus, billed, peak, price):
    st.subheader("Monthly Cost Comparison")
    st.caption(f"Rental estimate · {gpus:,} GPU{'s' if gpus != 1 else ''} × {billed:,} hours each "
               f"× ${price:,.3f} per GPU-hour")
    largest = max(expected, gpu)
    for name, value, color in (("Cerebellum", expected, "#285ec6"), ("GPU rental", gpu, "#098471")):
        share = 100 * value / largest if largest else 0
        st.html(f'<div class="cost-bar"><span>{name}</span><b>{money(value)}</b>'
                f'<div><div style="width:{share}%;background:{color}"></div></div></div>')
    if abs(gpu - expected) < 0.005:
        st.write("The two estimates are within one cent.")
    else:
        cheaper = "Cerebellum" if expected < gpu else "GPU rental"
        st.write(f"**{cheaper} costs {money(abs(gpu - expected))} less** in month one.")
    if unit > 0:
        st.caption(f"Costs match at {gpu / unit:,.0f} requests/month with this fixed fleet.")
    st.caption("**Capacity assumption** — The default estimate assumes one Lambda A10 can "
               f"serve the full workload, including peaks of {peak:,} requests/second. "
               "We haven't tested GPU throughput or latency. Higher traffic won't increase "
               "the rental estimate unless you adjust the GPU count or billed hours.")


def render_dashboard(rows, traffic):
    usage = measured_usage(rows)
    report = st.container()
    volume, unit, growth, variation, gpu, gpus, billed, peak, days, price = assumptions(traffic, usage)
    with report:
        if unit is None:
            st.warning("No successful response reported both token counts. Enter average input and "
                       "output tokens under Cerebellum Pricing & Request Size to estimate spend.")
            return
        months = forecast(volume, unit, growth, variation)
        first = months[0]
        cards = [
            ("Expected Cost", money(first["expected"]), "Cerebellum · month one", "blue"),
            ("Low Estimate", money(first["low"]), f"{variation}% less demand", "green"),
            ("High Estimate", money(first["high"]), f"{variation}% more demand", "amber"),
            ("Monthly Requests", f"{volume:,.0f}", f"${unit * 1000:,.4f} per 1,000", "slate"),
        ]
        st.html('<div class="forecast-cards">' + "".join(
            f'<div class="{tone}"><span>{name}</span><strong>{value}</strong><small>{note}</small></div>'
            for name, value, note, tone in cards) + '</div>')
        left, right = st.columns([1.3, 1])
        with left.container(key="trend"):
            trend(months, unit, days)
        with right.container(key="comparison"):
            compare(first["expected"], unit, gpu, gpus, billed, peak, price)
        st.caption(f"USD · 30-day months · {usage.samples:,} of {len(rows):,} requests supplied token data. "
                   "Estimates assume all planned traffic is served at the chosen request size. "
                   "The range reflects the selected demand scenarios. "
                   "Excludes test data generation, taxes and hosting overhead.")
