# -*- coding: utf-8 -*-
"""
Equipment Log Parser (Streamlit)
Run: streamlit run log_parser.py
Network: streamlit run log_parser.py --server.address 0.0.0.0
"""
import streamlit as st
import re

# ===================== TANK DEFINITIONS =====================
# Binary string read LEFT to RIGHT = IO label order (Out1, Out2, Out3...)
# So Out1 = highest bit, OutN = bit0
#
# Example (3 outputs): value=5 -> "101"
#   Out1=bit2=1(Charge ON), Out2=bit1=0(N2 OFF), Out3=bit0=1(Exhaust ON)
# Example (2 outputs): value=1 -> "01"
#   Out1=bit1=0(Charge OFF), Out2=bit0=1(Drain ON)
#
# Inputs same rule: In3,In4,In5,In6,In7 left-to-right = bit4..bit0
# Normal dispensing: "00111" = Lower/Start/Stop ON, Upper/PairCharge OFF

TANKS = {
    "3011": {
        "name": "Thinner Tank 1", "group": "Thinner", "pair": "3012", "type": "chemical",
        "inputs": [
            {"bit": 4, "label": "In3", "desc": "Tank2 Charge", "role": "pair_charge"},
            {"bit": 3, "label": "In4", "desc": "Upper Limit", "role": "upper"},
            {"bit": 2, "label": "In5", "desc": "Stop/End", "role": "stop"},
            {"bit": 1, "label": "In6", "desc": "Start", "role": "start"},
            {"bit": 0, "label": "In7", "desc": "Lower Limit", "role": "lower"},
        ],
        "outputs": [
            {"bit": 2, "label": "Out1", "desc": "Charge Valve", "role": "charge"},
            {"bit": 1, "label": "Out2", "desc": "N2 Charge", "role": "n2_charge"},
            {"bit": 0, "label": "Out3", "desc": "N2 Exhaust", "role": "n2_exhaust"},
        ],
    },
    "3012": {
        "name": "Thinner Tank 2", "group": "Thinner", "pair": "3011", "type": "chemical",
        "inputs": [
            {"bit": 4, "label": "In3", "desc": "Tank1 Charge", "role": "pair_charge"},
            {"bit": 3, "label": "In4", "desc": "Upper Limit", "role": "upper"},
            {"bit": 2, "label": "In5", "desc": "Stop/End", "role": "stop"},
            {"bit": 1, "label": "In6", "desc": "Start", "role": "start"},
            {"bit": 0, "label": "In7", "desc": "Lower Limit", "role": "lower"},
        ],
        "outputs": [
            {"bit": 2, "label": "Out1", "desc": "Charge Valve", "role": "charge"},
            {"bit": 1, "label": "Out2", "desc": "N2 Charge", "role": "n2_charge"},
            {"bit": 0, "label": "Out3", "desc": "N2 Exhaust", "role": "n2_exhaust"},
        ],
    },
    "2011": {
        "name": "Dev Tank 1", "group": "Developer", "pair": "2012", "type": "chemical",
        "inputs": [
            {"bit": 4, "label": "In2", "desc": "Tank2 Charge", "role": "pair_charge"},
            {"bit": 3, "label": "In3", "desc": "Upper Limit", "role": "upper"},
            {"bit": 2, "label": "In4", "desc": "Stop/End", "role": "stop"},
            {"bit": 1, "label": "In5", "desc": "Start", "role": "start"},
            {"bit": 0, "label": "In6", "desc": "Lower Limit", "role": "lower"},
        ],
        "outputs": [
            {"bit": 2, "label": "Out1", "desc": "Charge Valve", "role": "charge"},
            {"bit": 1, "label": "Out2", "desc": "N2 Charge", "role": "n2_charge"},
            {"bit": 0, "label": "Out3", "desc": "N2 Exhaust", "role": "n2_exhaust"},
        ],
    },
    "2012": {
        "name": "Dev Tank 2", "group": "Developer", "pair": "2011", "type": "chemical",
        "inputs": [
            {"bit": 4, "label": "In2", "desc": "Tank1 Charge", "role": "pair_charge"},
            {"bit": 3, "label": "In3", "desc": "Upper Limit", "role": "upper"},
            {"bit": 2, "label": "In4", "desc": "Stop/End", "role": "stop"},
            {"bit": 1, "label": "In5", "desc": "Start", "role": "start"},
            {"bit": 0, "label": "In6", "desc": "Lower Limit", "role": "lower"},
        ],
        "outputs": [
            {"bit": 2, "label": "Out1", "desc": "Charge Valve", "role": "charge"},
            {"bit": 1, "label": "Out2", "desc": "N2 Charge", "role": "n2_charge"},
            {"bit": 0, "label": "Out3", "desc": "N2 Exhaust", "role": "n2_exhaust"},
        ],
    },
    "4011": {
        "name": "HMDS Tank", "group": "HMDS", "pair": None, "type": "hmds",
        "inputs": [
            {"bit": 3, "label": "In2", "desc": "Upper Limit", "role": "upper"},
            {"bit": 2, "label": "In3", "desc": "Stop/End", "role": "stop"},
            {"bit": 1, "label": "In4", "desc": "Start", "role": "start"},
            {"bit": 0, "label": "In5", "desc": "Lower Limit", "role": "lower"},
        ],
        "outputs": [
            {"bit": 1, "label": "Out1", "desc": "Charge Valve", "role": "charge"},
            {"bit": 0, "label": "Out2", "desc": "Organic Drain (Exhaust)", "role": "drain"},
        ],
    },
}

GROUP_COLOR = {"Thinner": "#0d9488", "Developer": "#2563eb", "HMDS": "#7c3aed"}


# ===================== PARSE =====================
def parse_line(line):
    m = re.match(
        r"\[\s*(\d{2}:\d{2}:\d{2}\.\d+)\s*\]\s*\[ID\s*=\s*(\d+)\]\s*\[(.*?)\]\s*(.*)", line
    )
    if not m:
        return None
    time_str, tank_id, tag_raw, body = m.groups()
    is_alarm = "ALM" in tag_raw.upper()
    is_logic = "LOGIC" in tag_raw.upper()
    alarm_num = None
    if is_alarm:
        alm_match = re.search(r"ALM\s*=\s*(\d+)", tag_raw)
        if alm_match:
            alarm_num = int(alm_match.group(1))
    vals = {}
    for k, v in re.findall(r"(\w+)\s*=\s*(-?\d+)", body):
        vals[k] = int(v)
    return {
        "time": time_str, "id": tank_id, "tag": tag_raw.strip(),
        "body": body.strip(), "vals": vals,
        "is_alarm": is_alarm, "is_logic": is_logic, "alarm_num": alarm_num,
    }


def decode_bits(value, mappings):
    """Decode value into bit states. Mappings are in display order (high bit first)."""
    return [{**m, "on": bool((value >> m["bit"]) & 1)} for m in mappings]


def to_bin(value, mappings):
    """Convert to binary string matching display order (leftmost = first mapping = highest bit)."""
    n_bits = mappings[0]["bit"] + 1  # highest bit + 1
    return format(value & ((1 << n_bits) - 1), f"0{n_bits}b")


# ===================== STATUS INTERPRETATION =====================
def interpret_status(in_bits, out_bits, tank_def):
    def get(bits, role):
        return next((b for b in bits if b["role"] == role), None)

    lower = get(in_bits, "lower")
    start = get(in_bits, "start")
    stop = get(in_bits, "stop")
    upper = get(in_bits, "upper")
    pair_chg = get(in_bits, "pair_charge")
    charge_v = get(out_bits, "charge")
    n2_c = get(out_bits, "n2_charge")
    n2_e = get(out_bits, "n2_exhaust")
    drain = get(out_bits, "drain")
    msgs = []

    if upper and upper["on"]:
        msgs.append(("error", "Upper Limit ON \u2192 OVERFLOW!"))
    if lower and not lower["on"]:
        msgs.append(("warn", "Lower Limit OFF \u2192 Level critically low"))
    if start and not start["on"] and lower and lower["on"]:
        msgs.append(("warn", "Start OFF \u2192 Charge trigger (level below Start)"))
    if pair_chg and pair_chg["on"]:
        pair_id = tank_def.get("pair", "?")
        msgs.append(("info", f"Pair tank ({pair_id}) is currently charging"))

    if charge_v and charge_v["on"]:
        if tank_def["type"] == "chemical" and n2_e and n2_e["on"]:
            msgs.append(("active", "CHARGING \u2014 Charge Valve + N2 Exhaust OPEN"))
        elif tank_def["type"] == "hmds" and drain and drain["on"]:
            msgs.append(("active", "CHARGING \u2014 Charge Valve + Organic Drain OPEN"))
        else:
            msgs.append(("active", "Charge Valve OPEN"))

    if tank_def["type"] == "chemical" and n2_c and n2_c["on"] and charge_v and not charge_v["on"]:
        msgs.append(("ok", "DISPENSING \u2014 N2 pressurizing, Charge closed"))

    if tank_def["type"] == "hmds" and drain and drain["on"] and charge_v and not charge_v["on"]:
        msgs.append(("ok", "DISPENSING \u2014 Organic Drain open, Charge closed"))

    if stop and stop["on"] and start and start["on"] and lower and lower["on"]:
        if not (upper and upper["on"]):
            if not any(m[0] in ("active",) for m in msgs):
                if not any("DISPENSING" in m[1] for m in msgs):
                    msgs.append(("ok", "Normal level \u2014 Lower/Start/Stop all ON"))

    if not msgs:
        msgs.append(("ok", "\u2014 No issues"))
    return msgs


# ===================== STREAMLIT =====================
st.set_page_config(page_title="Log Parser", page_icon="\u25c6", layout="wide")

st.markdown("""
<style>
    .stApp { background-color: #ffffff !important; }
    section[data-testid="stSidebar"] { background-color: #f8f9fa !important; }
    .stTextArea textarea {
        background: #ffffff !important; color: #111 !important;
        border: 1px solid #ccc !important; font-size: 13px !important;
    }
    ::-webkit-scrollbar { width: 18px !important; height: 18px !important; }
    ::-webkit-scrollbar-track { background: #f1f1f1 !important; border-radius: 8px; }
    ::-webkit-scrollbar-thumb {
        background: #aaa !important; border-radius: 8px;
        border: 3px solid #f1f1f1 !important; min-height: 40px;
    }
    ::-webkit-scrollbar-thumb:hover { background: #888 !important; }
    * { scrollbar-width: auto !important; scrollbar-color: #aaa #f1f1f1 !important; }

    .log-raw {
        font-family: 'Consolas', 'Courier New', monospace;
        font-size: 13px; color: #333; background: #f5f5f5;
        padding: 6px 10px; border-radius: 4px; margin-bottom: 4px;
        border-left: 3px solid #999;
    }
    .log-raw .time { color: #b45309; font-weight: bold; }
    .alarm-raw {
        font-family: 'Consolas', 'Courier New', monospace;
        font-size: 14px; color: #991b1b; background: #fef2f2;
        padding: 8px 10px; border-radius: 4px; margin-bottom: 4px;
        border-left: 4px solid #dc2626; font-weight: 600;
    }
    .alarm-raw .time { color: #dc2626; font-weight: bold; }
    .other-raw {
        font-family: 'Consolas', 'Courier New', monospace;
        font-size: 13px; color: #555; background: #fafafa;
        padding: 5px 10px; border-radius: 4px; margin-bottom: 4px;
        border-left: 3px solid #ddd;
    }
    .other-raw .time { color: #6b7280; }

    .status-box { padding: 5px 10px; border-radius: 4px; margin-bottom: 6px; font-size: 13px; }
    .status-ok { background: #f0fdf4; border-left: 3px solid #22c55e; color: #166534; }
    .status-warn { background: #fffbeb; border-left: 3px solid #f59e0b; color: #92400e; }
    .status-error { background: #fef2f2; border-left: 3px solid #ef4444; color: #991b1b; font-weight:700; }
    .status-active { background: #eff6ff; border-left: 3px solid #3b82f6; color: #1e40af; }
    .status-info { background: #f9fafb; border-left: 3px solid #9ca3af; color: #374151; }

    .bit-on {
        display: inline-block; background: #dcfce7; color: #166534;
        border: 1px solid #86efac; padding: 2px 10px; border-radius: 3px;
        font-family: 'Consolas', monospace; font-size: 12px; margin: 2px;
    }
    .bit-off {
        display: inline-block; background: #f3f4f6; color: #9ca3af;
        border: 1px solid #e5e7eb; padding: 2px 10px; border-radius: 3px;
        font-family: 'Consolas', monospace; font-size: 12px; margin: 2px;
    }
    .bit-changed { border-color: #f59e0b !important; background: #fffbeb !important; }
    .change-arrow {
        background: #fffbeb; color: #92400e; padding: 4px 10px;
        border-radius: 3px; font-family: 'Consolas', monospace;
        font-size: 12px; margin-top: 4px; border: 1px solid #fde68a;
    }
    .section-label {
        font-family: 'Consolas', monospace; font-size: 11px; color: #6b7280;
        font-weight: bold; letter-spacing: 0.5px; margin: 6px 0 2px 0;
    }
    .entry-divider { border: none; border-top: 1px solid #e5e7eb; margin: 14px 0; }
    .alarm-nav-box {
        background: #fef2f2; border: 1px solid #fecaca; border-radius: 6px;
        padding: 10px 14px; margin-bottom: 12px; color: #991b1b;
    }
    .alarm-nav-box b { color: #dc2626; }
</style>
""", unsafe_allow_html=True)

# ---- Sidebar ----
with st.sidebar:
    st.markdown("## \u25c6 Log Parser")
    st.caption("Tank Logic \u2192 Binary Decode & Status")
    st.markdown("---")

    tank_options = {tid: f"{td['name']} ({tid})" for tid, td in TANKS.items()}
    selected_id = st.selectbox(
        "Tank ID",
        options=list(tank_options.keys()),
        format_func=lambda x: tank_options[x],
        index=2,
    )
    td = TANKS[selected_id]
    color = GROUP_COLOR[td["group"]]
    pair_info = f" (Pair: {td['pair']})" if td["pair"] else " (Single)"
    st.markdown(
        f"<span style='color:{color};font-weight:bold;font-size:15px'>{td['name']}</span>"
        f"<span style='color:#666'>{pair_info}</span>",
        unsafe_allow_html=True,
    )

    st.markdown("---")
    with st.expander("Bit Map Reference"):
        st.markdown("**Cur_In (Sensor)** \u2014 read binary L\u2192R")
        in_tbl = "| Pos | Label | Meaning | Normal |\n|-----|-------|---------|--------|\n"
        for i, inp in enumerate(td["inputs"]):
            normal = "ON" if inp["role"] in ("lower", "start", "stop") else "OFF"
            in_tbl += f"| {i} | {inp['label']} | {inp['desc']} | {normal} |\n"
        st.markdown(in_tbl)

        disp = "Dispensing `010`" if td["type"] == "chemical" else "Dispensing `01`"
        chrg = "Charging `101`" if td["type"] == "chemical" else "Charging `10`"
        st.markdown(f"**Cur_Out (Valve)** \u2014 {disp} / {chrg}")
        out_tbl = "| Pos | Label | Meaning |\n|-----|-------|--------|\n"
        for i, o in enumerate(td["outputs"]):
            out_tbl += f"| {i} | {o['label']} | {o['desc']} |\n"
        st.markdown(out_tbl)

    st.markdown("---")
    with st.expander("Operation Logic"):
        st.markdown("""
        **Normal Dispensing**
        - Lower/Start/Stop = ON, Upper = OFF
        - Chemical: N2 Charge ON (pushes liquid)
        - HMDS: Organic Drain ON

        **Charging (Start \u2192 OFF triggers)**
        - Chemical: Charge Valve + N2 Exhaust ON, N2 OFF
        - HMDS: Charge Valve ON, Drain OFF
        - Pair tank takes over dispensing

        **Alerts**
        - Upper Limit ON = OVERFLOW
        - Lower Limit OFF = Level critically low
        """)

# ---- Main ----
st.markdown("### Paste log text (Ctrl+V)")
log_text = st.text_area(
    "log_input",
    height=200,
    placeholder="[ 13:51:52.776 ] [ID = 3011][LOGIC] Cur_Out =2, Cur_In = 7, Dst_Out =2",
    label_visibility="collapsed",
)

if not log_text.strip():
    st.info("Paste log text above, then press Ctrl+Enter or click outside.")
    st.stop()

# ---- Parse ----
lines = log_text.strip().split("\n")
entries = []
total = 0
for line in lines:
    if not line.strip():
        continue
    total += 1
    p = parse_line(line)
    if p and p["id"] == selected_id:
        entries.append(p)

matched = len(entries)
logic_count = sum(1 for e in entries if e["is_logic"])
alarm_indices = [i for i, e in enumerate(entries) if e["is_alarm"]]
alarm_count = len(alarm_indices)

changes = 0
overflow_count = 0
for e in entries:
    if e["is_logic"]:
        if e["vals"].get("Cur_Out") != e["vals"].get("Dst_Out"):
            changes += 1
        in_bits = decode_bits(e["vals"].get("Cur_In", 0), td["inputs"])
        if any(b["role"] == "upper" and b["on"] for b in in_bits):
            overflow_count += 1

# ---- Stats ----
cols = st.columns(6)
cols[0].metric("Total", total)
cols[1].metric(f"ID={selected_id}", matched)
cols[2].metric("LOGIC", logic_count)
cols[3].metric("Out Change", changes)
cols[4].metric("Overflow", overflow_count)
cols[5].metric("ALARM", alarm_count)

if not entries:
    st.warning(f"No logs for ID={selected_id}")
    st.stop()

# ---- Alarm Navigation ----
CONTEXT_LINES = 5  # lines before/after alarm to show when jumping

if "alarm_pos" not in st.session_state:
    st.session_state.alarm_pos = 0
if "view_mode" not in st.session_state:
    st.session_state.view_mode = "all"  # "all" or "alarm_focus"

if alarm_count > 0:
    st.session_state.alarm_pos = min(st.session_state.alarm_pos, alarm_count - 1)
    cur_ai = alarm_indices[st.session_state.alarm_pos]
    ae = entries[cur_ai]

    st.markdown(
        f'<div class="alarm-nav-box">'
        f'\u26a0 <b>ALARM: {alarm_count}</b></div>',
        unsafe_allow_html=True,
    )

    nc = st.columns([1, 1, 2, 1, 1, 3])
    with nc[0]:
        if st.button("\u25c0 Prev"):
            st.session_state.alarm_pos = max(0, st.session_state.alarm_pos - 1)
            st.session_state.view_mode = "all"
            st.rerun()
    with nc[1]:
        if st.button("Next \u25b6"):
            st.session_state.alarm_pos = min(alarm_count - 1, st.session_state.alarm_pos + 1)
            st.session_state.view_mode = "all"
            st.rerun()
    with nc[2]:
        st.markdown(
            f"<div style='padding:6px;text-align:center;color:#dc2626;font-weight:bold'>"
            f"{st.session_state.alarm_pos + 1}/{alarm_count} "
            f"[{ae['time']}]</div>",
            unsafe_allow_html=True,
        )
    with nc[3]:
        if st.button("\u27a1 Go"):
            st.session_state.view_mode = "alarm_focus"
            st.rerun()
    with nc[4]:
        if st.session_state.view_mode == "alarm_focus":
            if st.button("Show All"):
                st.session_state.view_mode = "all"
                st.rerun()

    st.markdown(
        f"<div style='background:#fef2f2;padding:4px 10px;border-radius:4px;"
        f"font-size:13px;color:#991b1b;border:1px solid #fecaca;margin-bottom:8px'>"
        f"[{ae['time']}] [{ae['tag']}] {ae['body']}</div>",
        unsafe_allow_html=True,
    )

st.markdown("---")

# ---- Determine which entries to show ----
if st.session_state.view_mode == "alarm_focus" and alarm_count > 0:
    focus_idx = alarm_indices[st.session_state.alarm_pos]
    view_start = max(0, focus_idx - CONTEXT_LINES)
    view_end = min(len(entries), focus_idx + CONTEXT_LINES + 1)
    view_entries = list(range(view_start, view_end))
    st.caption(
        f"Showing entries {view_start+1}~{view_end} of {len(entries)} "
        f"(alarm at #{focus_idx+1}, \u00b1{CONTEXT_LINES} context)"
    )
else:
    view_entries = list(range(len(entries)))

# ---- Render ----
prev_logic = None
# Build prev_logic from entries before view window
if view_entries and view_entries[0] > 0:
    for i in range(view_entries[0] - 1, -1, -1):
        if entries[i]["is_logic"]:
            prev_logic = entries[i]
            break

for idx in view_entries:
    entry = entries[idx]
    row_label = f"<span style='color:#aaa;font-size:10px'>#{idx+1}</span> "

    # Is this the focused alarm?
    is_focused = (
        st.session_state.view_mode == "alarm_focus"
        and alarm_count > 0
        and idx == alarm_indices[st.session_state.alarm_pos]
    )

    # -- ALARM --
    if entry["is_alarm"]:
        alm_text = entry["body"]
        if entry["alarm_num"] is not None:
            alm_text = f"ALM #{entry['alarm_num']}: {entry['body']}"
        border = "4px solid #dc2626"
        bg = "#fef2f2"
        if is_focused:
            border = "6px solid #dc2626"
            bg = "#fee2e2"
        st.markdown(
            f'<div style="font-family:Consolas,monospace;font-size:14px;color:#991b1b;'
            f'background:{bg};padding:8px 10px;border-radius:4px;margin-bottom:4px;'
            f'border-left:{border};font-weight:600;">'
            f'{row_label}\u26a0 [<span style="color:#dc2626;font-weight:bold">'
            f'{entry["time"]}</span>] [{entry["tag"]}] {alm_text}</div>',
            unsafe_allow_html=True,
        )
        if is_focused:
            st.markdown(
                '<div style="text-align:center;color:#dc2626;font-size:11px;'
                'margin-bottom:4px">\u25b2\u25b2\u25b2 CURRENT ALARM \u25b2\u25b2\u25b2</div>',
                unsafe_allow_html=True,
            )
        st.markdown('<hr class="entry-divider">', unsafe_allow_html=True)
        continue

    # -- LOGIC --
    if entry["is_logic"]:
        vals = entry["vals"]
        cur_in_val = vals.get("Cur_In", 0)
        cur_out_val = vals.get("Cur_Out", 0)
        dst_out_val = vals.get("Dst_Out", 0)

        cur_in = decode_bits(cur_in_val, td["inputs"])
        cur_out = decode_bits(cur_out_val, td["outputs"])
        dst_out = decode_bits(dst_out_val, td["outputs"])

        prev_in = decode_bits(prev_logic["vals"].get("Cur_In", 0), td["inputs"]) if prev_logic else None
        prev_out = decode_bits(prev_logic["vals"].get("Cur_Out", 0), td["outputs"]) if prev_logic else None

        out_changing = cur_out_val != dst_out_val

        st.markdown(
            f'<div class="log-raw">'
            f'{row_label}[<span class="time">{entry["time"]}</span>] [{entry["tag"]}] {entry["body"]}'
            f'</div>',
            unsafe_allow_html=True,
        )

        statuses = interpret_status(cur_in, cur_out, td)
        top_lv = statuses[0][0]
        css_map = {"error": "status-error", "warn": "status-warn", "active": "status-active", "info": "status-info", "ok": "status-ok"}
        css_cls = css_map.get(top_lv, "status-ok")
        icons = {"error": "\U0001f534", "warn": "\U0001f7e1", "active": "\U0001f535", "ok": "\U0001f7e2", "info": "\u2139\ufe0f"}
        status_html = "".join(f"<div>{icons.get(lv, '')} {msg}</div>" for lv, msg in statuses)
        st.markdown(f'<div class="status-box {css_cls}">{status_html}</div>', unsafe_allow_html=True)

        # Render bit chips - already in display order (high bit first = label ascending)
        def render_bits(bits, prev_bits=None):
            html = ""
            for i, b in enumerate(bits):
                changed = prev_bits and i < len(prev_bits) and b["on"] != prev_bits[i]["on"]
                cls = "bit-on" if b["on"] else "bit-off"
                if changed:
                    cls += " bit-changed"
                state = "ON" if b["on"] else "OFF"
                html += f'<span class="{cls}">{b["label"]} {b["desc"]} <b>{state}</b></span> '
            return html

        in_bin = to_bin(cur_in_val, td["inputs"])
        out_bin = to_bin(cur_out_val, td["outputs"])
        dst_bin = to_bin(dst_out_val, td["outputs"])

        st.markdown(
            f'<div class="section-label">Sensor Cur_In={cur_in_val} ({in_bin})</div>'
            + render_bits(cur_in, prev_in),
            unsafe_allow_html=True,
        )
        st.markdown(
            f'<div class="section-label">Output Cur_Out={cur_out_val} ({out_bin})</div>'
            + render_bits(cur_out, prev_out),
            unsafe_allow_html=True,
        )

        hl = ' style="color:#b45309;font-weight:bold"' if out_changing else ""
        fl = " \u26a1" if out_changing else ""
        st.markdown(
            f'<div class="section-label"{hl}>Target Dst_Out={dst_out_val} ({dst_bin}){fl}</div>'
            + render_bits(dst_out, cur_out),
            unsafe_allow_html=True,
        )

        if out_changing:
            parts = []
            for i, c in enumerate(cur_out):
                d = dst_out[i]
                if c["on"] != d["on"]:
                    arrow = "ON\u2192OFF" if c["on"] else "OFF\u2192ON"
                    parts.append(f'{c["desc"]} {arrow}')
            st.markdown(
                f'<div class="change-arrow">\u2192 {" / ".join(parts)}</div>',
                unsafe_allow_html=True,
            )

        prev_logic = entry
        st.markdown('<hr class="entry-divider">', unsafe_allow_html=True)
        continue

    # -- OTHER --
    st.markdown(
        f'<div class="other-raw">'
        f'{row_label}[<span class="time">{entry["time"]}</span>] [{entry["tag"]}] {entry["body"]}'
        f'</div>',
        unsafe_allow_html=True,
    )
    st.markdown('<hr class="entry-divider">', unsafe_allow_html=True)
