"""Small shared presentation helpers. All charts use Streamlit's Vega-Lite renderer."""
import pandas as pd
import streamlit as st

INK = "#243750"
MUTED = "#8192AB"
GOLD = "#DB792F"


def start(name, area, pages, detail, icon):
    st.set_page_config(page_title=f"{name} | {area}", page_icon=icon, layout="wide")
    with st.sidebar:
        st.title(name)
        st.caption(area)
        page = st.radio("Workspace", pages, key="page", label_visibility="collapsed")
        st.divider()
        st.caption(detail)
    return page


def title(name, caption):
    st.title(name)
    st.caption(caption)


def cards(*pairs):
    for col, (label, value) in zip(st.columns(len(pairs)), pairs):
        col.metric(label, value, border=True)


def export(frame, name, label="Download CSV"):
    # Downloads only contain project fields, numeric calculations and fixed labels.
    st.download_button(label, data=frame.to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"{name}.csv", mime="text/csv", on_click="ignore",
                       icon=":material/download:")


def lines(frame, x, fields, colors, *, pct=False, dates=False, height=255):
    values = frame.melt(id_vars=[x], value_vars=fields, var_name="Series", value_name="Value")
    fmt = ".1%" if pct else ",.1f"
    axis = {"title": None, "labelPadding": 8, "grid": False, "tickCount": 6}
    if dates:
        axis["format"] = "%d %b"
        values[x] = pd.to_datetime(values[x])
    st.vega_lite_chart(values, {
        "height": height,
        "mark": {"type": "line", "strokeWidth": 2.8, "point": len(frame) < 30},
        "encoding": {
            "x": {"field": x, "type": "temporal" if dates else "quantitative", "axis": axis},
            "y": {"field": "Value", "type": "quantitative", "title": None,
                  "axis": {"format": ".0%" if pct else "~s", "tickCount": 5}},
            "color": {"field": "Series", "type": "nominal",
                      "scale": {"domain": fields, "range": colors},
                      "legend": {"orient": "bottom", "title": None}},
            "tooltip": [{"field": x, "type": "temporal" if dates else "quantitative",
                         "format": "%d %b %Y" if dates else ",.0f"},
                        {"field": "Series", "type": "nominal"},
                        {"field": "Value", "type": "quantitative", "format": fmt}]
        }
    }, width="stretch")


def bars(frame, y, x, color, pct=False):
    fmt = ".1%" if pct else ",.1f"
    st.vega_lite_chart(frame[[y, x]], {
        "height": max(130, len(frame) * 29),
        "mark": {"type": "bar", "color": color, "cornerRadiusEnd": 4, "size": 16},
        "encoding": {
            "y": {"field": y, "type": "nominal", "sort": "-x", "title": None,
                  "axis": {"labelLimit": 160, "labelPadding": 6}},
            "x": {"field": x, "type": "quantitative", "title": None,
                  "axis": {"format": ".0%" if pct else "~s", "tickCount": 4}},
            "tooltip": [{"field": y, "type": "nominal"},
                        {"field": x, "type": "quantitative", "format": fmt}]
        }
    }, width="stretch")
