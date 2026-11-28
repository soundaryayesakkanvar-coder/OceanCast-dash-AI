import streamlit as st
import json
import math
from datetime import datetime

st.set_page_config(page_title="OceanCast AI - Coastal Advisory", layout="centered")

st.title("OCEANCAST AI")
st.subheader("Multi-Horizon Marine Forecasting & Coastal Decision Support")
st.write("Regional Hydrodynamic Advisory System — Karnataka Coast (Arabian Sea)")

try:
    with open("oceancast_model.json", "r") as f:
        weights = json.load(f)

    st.markdown("---")
    st.markdown("#### 1. Coastal Zone & Vessel Configuration")
    c1, c2 = st.columns(2)
    with c1:
        coastal_zone = st.selectbox(
            "Select Coastal Monitoring Zone",
            list(weights["coastal_zones"].keys())
        )
    with c2:
        vessel_type = st.selectbox(
            "Select Target Vessel Class",
            list(weights["vessel_thresholds"].keys())
        )

    st.markdown("#### 2. Live Meteorological & Buoy Telemetry")
    col1, col2 = st.columns(2)
    with col1:
        wind_speed = st.slider("Wind Speed (knots)", 0.0, 50.0, 16.0, step=0.5)
        wind_dir = st.slider("Wind Direction (degrees)", 0, 360, 240)
    with col2:
        sst = st.slider("Sea Surface Temp (SST °C)", 18.0, 34.0, 28.5, step=0.1)
        pressure_drop = st.slider("3-Hr Barometric Pressure Drop (hPa)", 0.0, 15.0, 1.5, step=0.5)

    if st.button("Generate 6-Hour Forecast & Risk Advisory"):
        wh_w = weights["wave_height"]
        wp_w = weights["wave_period"]
        zone_info = weights["coastal_zones"][coastal_zone]
        shoaling = zone_info["shoaling_factor"]

        # 1. Current t+1h Significant Wave Height
        raw_hs = (
            wh_w["base_swell"]
            + (wind_speed * wh_w["wind_factor"])
            + (pressure_drop * wh_w["pressure_drop_factor"])
            + (sst * wh_w["sst_coeff"])
            + (math.sin(math.radians(wind_dir)) * wh_w["dir_decay"])
        )
        hs = max(0.25, raw_hs * shoaling)

        # 2. Peak Wave Period (Tp) & Wave Steepness
        tp = max(3.0, wp_w["base_period"] + (wind_speed * wp_w["wind_period_factor"]) + wp_w["fetch_swell_bonus"])
        wavelength = 1.56 * (tp ** 2)
        steepness = hs / wavelength

        # 3. 6-Hour Multi-Horizon Trajectory Data
        limits = weights["vessel_thresholds"][vessel_type]
        growth_rate = (pressure_drop - 2.0) * 0.045
        horizons = []
        values = []
        hourly_summary = {}

        for hr in range(1, 7):
            projected_hs = round(max(0.25, hs + (growth_rate * (hr - 1))), 2)
            label = f"t+{hr}h"
            horizons.append(label)
            values.append(projected_hs)
            hourly_summary[label] = projected_hs

        st.markdown("---")
        m1, m2, m3 = st.columns(3)
        m1.metric("Wave Height (t+1h Hs)", f"{hs:.2f} m", f"Shoaling x{shoaling}")
        m2.metric("Peak Wave Period (Tp)", f"{tp:.1f} s")
        m3.metric("Wave Steepness", f"{steepness:.3f}")

        # 4. Vessel & Squall Advisory
        if pressure_drop >= 5.0:
            st.warning(f"SQUALL ALERT: Rapid barometric drop ({pressure_drop} hPa / 3h) indicates building storm surge.")

        if hs >= limits["max_hs"] or steepness >= limits["max_steepness"]:
            status_text = "CRITICAL DANGER"
            st.error(
                f"CRITICAL DANGER FOR {vessel_type.upper()} AT {coastal_zone.upper()}: "
                f"Hs={hs:.2f}m, Steepness={steepness:.3f} exceed safe threshold (Max Hs: {limits['max_hs']}m)."
            )
        elif hs >= limits["max_hs"] * 0.75:
            status_text = "CAUTION"
            st.warning(
                f"CAUTION FOR {vessel_type.upper()}: "
                f"Approaching upper wave limit ({limits['max_hs']}m). Restrict operations to sheltered waters."
            )
        else:
            status_text = "SAFE"
            st.success(
                f"SAFE FOR {vessel_type.upper()}: "
                f"Conditions at {coastal_zone} are within safe operating limits (Max Hs: {limits['max_hs']}m)."
            )

        # 5. Graph 1: 6-Hour Wave Height Trajectory SVG Line Graph
        st.markdown("#### 3. 6-Hour Wave Height Trajectory vs. Safe Limit")
        max_y = max(max(values), limits["max_hs"]) * 1.25
        w, h, pad_l, pad_r, pad_t, pad_b = 640, 250, 50, 30, 25, 40
        plot_w = w - pad_l - pad_r
        plot_h = h - pad_t - pad_b

        def to_y(val):
            return pad_t + plot_h - ((val / max_y) * plot_h)

        points = []
        circles_and_labels = []
        for idx, (lbl, val) in enumerate(zip(horizons, values)):
            cx = pad_l + (idx * (plot_w / 5.0))
            cy = to_y(val)
            points.append(f"{cx:.1f},{cy:.1f}")
            circles_and_labels.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="#0284c7" />'
                f'<text x="{cx:.1f}" y="{cy - 10:.1f}" text-anchor="middle" font-size="12" font-weight="bold" fill="#0f172a">{val:.2f}m</text>'
                f'<text x="{cx:.1f}" y="{h - 12}" text-anchor="middle" font-size="12" fill="#475569">{lbl}</text>'
            )

        limit_y = to_y(limits["max_hs"])
        svg_line = (
            f'<svg viewBox="0 0 {w} {h}" style="width:100%; height:auto; background:#f8fafc; border-radius:8px; border:1px solid #e2e8f0;">'
            f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{h - pad_b}" stroke="#94a3b8" stroke-width="1.5"/>'
            f'<line x1="{pad_l}" y1="{h - pad_b}" x2="{w - pad_r}" y2="{h - pad_b}" stroke="#94a3b8" stroke-width="1.5"/>'
            f'<line x1="{pad_l}" y1="{limit_y:.1f}" x2="{w - pad_r}" y2="{limit_y:.1f}" stroke="#dc2626" stroke-width="2" stroke-dasharray="6,6"/>'
            f'<text x="{w - pad_r - 5}" y="{limit_y - 6:.1f}" text-anchor="end" font-size="11" font-weight="bold" fill="#dc2626">Safe Limit: {limits["max_hs"]}m</text>'
            f'<polyline fill="none" stroke="#0284c7" stroke-width="3" points="{" ".join(points)}"/>'
            f'{"".join(circles_and_labels)}'
            f'</svg>'
        )
        st.markdown(svg_line, unsafe_allow_html=True)

        # 6. Graph 2: Vessel Class Safety Threshold SVG Bar Graph
        st.markdown("#### 4. Vessel Class Safe Limit vs. Current Wave Height")
        bw, bh = 640, 210
        b_pad_l, b_pad_r, b_pad_t, b_pad_b = 50, 30, 30, 45
        b_plot_w = bw - b_pad_l - b_pad_r
        b_plot_h = bh - b_pad_t - b_pad_b
        b_max_y = max(6.0, hs * 1.15)

        def b_to_y(val):
            return b_pad_t + b_plot_h - ((val / b_max_y) * b_plot_h)

        bars_svg = []
        vessel_items = list(weights["vessel_thresholds"].items())
        col_step = b_plot_w / len(vessel_items)

        for idx, (v_name, v_info) in enumerate(vessel_items):
            short_name = v_name.split("(")[0].strip()
            safe_val = v_info["max_hs"]
            bar_x = b_pad_l + (idx * col_step) + (col_step * 0.25)
            bar_w = col_step * 0.5
            bar_y = b_to_y(safe_val)
            bar_h = (bh - b_pad_b) - bar_y
            bar_color = "#dc2626" if hs >= safe_val else "#0d9488"

            bars_svg.append(
                f'<rect x="{bar_x:.1f}" y="{bar_y:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" rx="4" fill="{bar_color}" />'
                f'<text x="{bar_x + bar_w/2:.1f}" y="{bar_y - 7:.1f}" text-anchor="middle" font-size="12" font-weight="bold" fill="#0f172a">Max: {safe_val}m</text>'
                f'<text x="{bar_x + bar_w/2:.1f}" y="{bh - 15}" text-anchor="middle" font-size="12" fill="#334155">{short_name}</text>'
            )

        curr_y = b_to_y(hs)
        svg_bar = (
            f'<svg viewBox="0 0 {bw} {bh}" style="width:100%; height:auto; background:#f8fafc; border-radius:8px; border:1px solid #e2e8f0;">'
            f'<line x1="{b_pad_l}" y1="{b_pad_t}" x2="{b_pad_l}" y2="{bh - b_pad_b}" stroke="#94a3b8" stroke-width="1.5"/>'
            f'<line x1="{b_pad_l}" y1="{bh - b_pad_b}" x2="{bw - b_pad_r}" y2="{bh - b_pad_b}" stroke="#94a3b8" stroke-width="1.5"/>'
            f'{"".join(bars_svg)}'
            f'<line x1="{b_pad_l}" y1="{curr_y:.1f}" x2="{bw - b_pad_r}" y2="{curr_y:.1f}" stroke="#2563eb" stroke-width="2.5" stroke-dasharray="5,5"/>'
            f'<text x="{bw - b_pad_r - 5}" y="{curr_y - 6:.1f}" text-anchor="end" font-size="11" font-weight="bold" fill="#2563eb">Forecast Hs: {hs:.2f}m</text>'
            f'</svg>'
        )
        st.markdown(svg_bar, unsafe_allow_html=True)

        # 7. Downloadable Harbor Advisory Bulletin
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        report_text = (
            f"OCEANCAST AI - MARITIME SAFETY BULLETIN\n"
            f"Generated: {timestamp}\n"
            f"Coastal Zone: {coastal_zone} (Avg Depth: {zone_info['depth_m']}m)\n"
            f"Vessel Class: {vessel_type}\n"
            f"Inputs: Wind={wind_speed} kts @ {wind_dir} deg | SST={sst} C | Pressure Drop={pressure_drop} hPa\n"
            f"Forecast (t+1h): Hs={hs:.2f} m | Tp={tp:.1f} s | Steepness={steepness:.3f}\n"
            f"Advisory Status: {status_text}\n"
            f"6-Hour Trend: {hourly_summary}\n"
        )
        st.download_button(
            label="Download Harbor Safety Bulletin (.txt)",
            data=report_text,
            file_name="OceanCast_Safety_Bulletin.txt",
            mime="text/plain"
        )

except FileNotFoundError:
    st.error("Missing 'oceancast_model.json'. Run 'py model_train.py' first.")
