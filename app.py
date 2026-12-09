"""AgriTrend: display saved national farmgate prices and six-month forecasts."""
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st


# 1. Dashboard configuration
st.set_page_config(page_title="AgriTrend | Farmgate Price Outlook", page_icon="🌱",
                   layout="wide", initial_sidebar_state="expanded")
DATA_DIR = Path(__file__).resolve().parent / "data" / "processed"
STABLE_THRESHOLD = 5.0
GREEN = "#216B48"
GOLD = "#B66C13"


# 2. Load previously generated results (no model training during dashboard use)
@st.cache_data
def load_data():
    history = pd.read_csv(DATA_DIR / "cleaned_farmgate_prices.csv",
                          parse_dates=["Date"])
    evaluations = pd.read_csv(DATA_DIR / "model_evaluation_results.csv")
    best_models = pd.read_csv(DATA_DIR / "best_models.csv")
    forecasts = pd.read_csv(DATA_DIR / "future_six_month_forecasts.csv")
    for column in ["Forecast Date", "Last Observed Date"]:
        forecasts[column] = pd.to_datetime(forecasts[column], format="%Y-%m")
    return history, evaluations, best_models, forecasts


def select_commodity(data, category, commodity):
    """Filter any saved dataset using the same category and commodity."""
    return data.loc[(data["Category"] == category) &
                    (data["Commodity"] == commodity)].copy()


def price_direction(latest_price, final_price):
    """Classify net change from the latest observation to forecast month six."""
    change = (final_price - latest_price) / latest_price * 100
    if change > STABLE_THRESHOLD:
        direction = "Increasing"
    elif change < -STABLE_THRESHOLD:
        direction = "Decreasing"
    else:
        direction = "Relatively stable"
    return direction, change


def build_price_chart(history, forecast, latest_date, latest_price, unit):
    """Display cleaned historical prices, interpolated points, and forecasts."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=history["Date"], y=history["Price"], mode="lines",
        name="Historical prices", line=dict(color=GREEN, width=2.5),
        hovertemplate="%{x|%b %Y}<br>₱%{y:,.2f}<extra>Historical</extra>"))

    # Interpolated values are estimates, not directly observed PSA prices.
    interpolated = history.loc[history["Was_Interpolated"]]
    if not interpolated.empty:
        fig.add_trace(go.Scatter(
            x=interpolated["Date"], y=interpolated["Price"], mode="markers",
            name="Interpolated history", marker=dict(color="#64748B", size=9,
                                                      symbol="diamond-open"),
            hovertemplate="%{x|%b %Y}<br>₱%{y:,.2f}<extra>Interpolated</extra>"))

    # Connect the forecast line to the last historical point for readability.
    # This anchor is not an additional forecast month.
    fig.add_trace(go.Scatter(
        x=[latest_date] + forecast["Forecast Date"].tolist(),
        y=[latest_price] + forecast["Forecast Price"].tolist(),
        mode="lines", name="Forecast", line=dict(color=GOLD, width=3, dash="dash"),
        hoverinfo="skip"))
    fig.add_trace(go.Scatter(
        x=forecast["Forecast Date"], y=forecast["Forecast Price"],
        mode="markers", showlegend=False, marker=dict(color=GOLD, size=8),
        hovertemplate="%{x|%b %Y}<br>₱%{y:,.2f}<extra>Forecast estimate</extra>"))
    fig.add_vrect(x0=forecast["Forecast Date"].iloc[0],
                  x1=forecast["Forecast Date"].iloc[-1] + pd.offsets.MonthEnd(0),
                  fillcolor="#F7D9A7", opacity=0.22, line_width=0, layer="below")
    fig.add_vline(x=latest_date.to_pydatetime(), line_dash="dot", line_color="#88958C")
    fig.update_layout(
        height=410, margin=dict(l=10, r=15, t=25, b=15),
        xaxis_title="Month", yaxis_title=f"Farmgate price ({unit})",
        hovermode="x unified", legend=dict(orientation="h", y=1.12, x=0),
        xaxis=dict(showgrid=False, tickformat="%b %Y"),
        yaxis=dict(tickprefix="₱", gridcolor="#E6ECE7"),
        plot_bgcolor="white", paper_bgcolor="white", font=dict(color="#22362B"))
    return fig


# 3. Read and filter the datasets
try:
    history_data, evaluation_data, best_model_data, forecast_data = load_data()
except (FileNotFoundError, ValueError, KeyError) as error:
    st.error(f"Unable to load the saved project datasets: {error}")
    st.stop()