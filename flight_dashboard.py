"""Flight log dashboard. Run with:  streamlit run flight_dashboard.py
Needs flights.csv and airports.csv in the same folder.
"""
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


@st.cache_data
def load():
    f = pd.read_csv("flights.csv", sep=None, engine="python", encoding="utf-8-sig")
    a = pd.read_csv("airports.csv", keep_default_na=False, na_values=[""])
    a = a.dropna(subset=["iata_code"]).drop_duplicates("iata_code").set_index("iata_code")
    a = a[["latitude_deg", "longitude_deg", "iso_country"]]
    for end in ["From", "To"]:
        f[end + "_code"] = f[end].str.extract(r"\(([A-Z]{3})/", expand=False)
        f = f.join(a.add_prefix(end + "_"), on=end + "_code")

    # Great-circle (haversine) distance in miles
    lat1, lon1, lat2, lon2 = (np.radians(f[c]) for c in [
        "From_latitude_deg", "From_longitude_deg", "To_latitude_deg", "To_longitude_deg"])
    h = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    f["Miles"] = 2 * 3958.8 * np.arcsin(np.sqrt(h))

    f["Date"] = pd.to_datetime(f["Date"], errors="coerce")
    f["Year"] = f["Date"].dt.year.astype("Int64")
    f["Month"] = f["Date"].dt.month
    f["Hours"] = pd.to_timedelta(f["Duration"], errors="coerce").dt.total_seconds() / 3600
    f["Departure hour"] = pd.to_numeric(f["Dep time"].astype(str).str[:2], errors="coerce")
    return f


def counts(data, col, title):
    c = data[col].dropna().value_counts().head(15).reset_index()
    c[col] = c[col].astype(str)
    st.plotly_chart(px.bar(c, x=col, y="count", title=title))


st.title("My flights")
flights = load()

years = st.sidebar.multiselect("Years", sorted(flights["Year"].dropna().unique()))
airlines = st.sidebar.multiselect("Airlines", sorted(flights["Airline"].dropna().unique()))
view = flights
if years:
    view = view[view["Year"].isin(years)]
if airlines:
    view = view[view["Airline"].isin(airlines)]

a, b, c, d = st.columns(4)
a.metric("Flights", len(view))
b.metric("Miles", f"{view['Miles'].sum():,.0f}")
c.metric("Hours", f"{view['Hours'].sum():,.0f}")
d.metric("Laps of Earth", f"{view['Miles'].sum() / 24901:.2f}")

mapped = view.dropna(subset=["Miles"])
missing = len(view) - len(mapped)
if missing:
    st.warning(f"{missing} flights have an unmatched airport, so are left out of map and miles.")

routes, habits, aircraft, firsts = st.tabs(["Routes", "Habits", "Aircraft", "First visits"])

with routes:
    fig = go.Figure()
    for _, r in mapped.drop_duplicates(["From_code", "To_code"]).iterrows():
        fig.add_trace(go.Scattergeo(
            lat=[r["From_latitude_deg"], r["To_latitude_deg"]],
            lon=[r["From_longitude_deg"], r["To_longitude_deg"]],
            mode="lines+markers", name=f"{r['From_code']} to {r['To_code']}"))
    fig.update_geos(showcountries=True, showland=True)
    fig.update_layout(showlegend=False)
    st.plotly_chart(fig)
    if len(mapped):
        cols = ["Date", "From_code", "To_code", "Miles"]
        st.write("Longest and shortest")
        st.dataframe(mapped.loc[[mapped["Miles"].idxmax(), mapped["Miles"].idxmin()], cols])

with habits:
    for col, title in [("Year", "By year"), ("Month", "By month"),
                       ("Departure hour", "By departure hour"),
                       ("Flight reason", "By reason code"),
                       ("Seat type", "By seat type code"),
                       ("Flight class", "By class code")]:
        counts(view, col, title)

with aircraft:
    counts(view, "Aircraft", "Aircraft types")
    reg = view["Registration"].dropna().value_counts()
    st.write("Airframes flown more than once")
    st.dataframe(reg[reg > 1])

with firsts:
    visits = pd.concat([
        view[["Date", e + "_code", e + "_iso_country"]].set_axis(["Date", "Airport", "Country"], axis=1)
        for e in ["From", "To"]]).dropna().sort_values("Date")
    for col in ["Airport", "Country"]:
        st.write(f"First time at each {col.lower()}")
        st.dataframe(visits.drop_duplicates(col)[["Date", col]], hide_index=True)
