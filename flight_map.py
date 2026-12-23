"""Stats and a route map from a myFlightradar24 CSV export.

Needs: pip install pandas plotly
Put these next to this script:
  flights.csv   your export
  airports.csv  from https://ourairports.com/data/
"""
import pandas as pd
import plotly.graph_objects as go

# sep=None works out whether the file uses commas or tabs
flights = pd.read_csv("flights.csv", sep=None, engine="python", encoding="utf-8-sig")
airports = pd.read_csv("airports.csv")
coords = (airports.dropna(subset=["iata_code"])
          .drop_duplicates("iata_code")
          .set_index("iata_code")[["latitude_deg", "longitude_deg"]])

# Airport text looks like "London / Heathrow (LHR/EGLL)": pull out LHR
for col in ["From", "To"]:
    flights[col + "_code"] = flights[col].str.extract(r"\(([A-Z]{3})/", expand=False)

flights = flights.join(coords.add_prefix("from_"), on="From_code")
flights = flights.join(coords.add_prefix("to_"), on="To_code")

hours = pd.to_timedelta(flights["Duration"], errors="coerce").dt.total_seconds() / 3600
year = pd.to_datetime(flights["Date"], errors="coerce").dt.year.astype("Int64")

print(f"Flights: {len(flights)}")
print(f"Hours in the air: {hours.sum():.1f}")
print("\nFlights per year:", year.value_counts().sort_index().to_string(), sep="\n")
for col in ["Airline", "Aircraft"]:
    print(f"\nTop 5 by {col.lower()}:", flights[col].value_counts().head(5).to_string(), sep="\n")

mapped = flights.dropna(subset=["from_latitude_deg", "to_latitude_deg"])
print(f"\nFlights left off the map (airport not matched): {len(flights) - len(mapped)}")

fig = go.Figure()
for _, f in mapped.iterrows():
    fig.add_trace(go.Scattergeo(
        lat=[f["from_latitude_deg"], f["to_latitude_deg"]],
        lon=[f["from_longitude_deg"], f["to_longitude_deg"]],
        mode="lines+markers",
        line=dict(width=1.5),
        name=f"{f['From_code']} to {f['To_code']}",
    ))
fig.update_geos(showcountries=True, showland=True)
fig.update_layout(title="My flights", showlegend=False)
fig.write_html("flight_map.html")
print("Map saved to flight_map.html")
