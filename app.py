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


# Compact desktop layout; columns still wrap naturally on smaller screens.
st.markdown("""
<style>
    [data-testid="stMainBlockContainer"], .main .block-container {
        padding-top: 2.65rem;
        padding-bottom: 1rem;
        padding-left: 1.5rem;
        padding-right: 1.5rem;
        max-width: 1500px;
    }
    [data-testid="stMain"] [data-testid="stVerticalBlock"] {
        gap: 0.55rem;
    }
    [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
        gap: 0.75rem;
    }
    [data-testid="stSidebar"] [data-testid="stSidebarContent"] {
        padding-top: 0;
    }
    [data-testid="stMain"] h1 {font-size: 1.9rem; padding: 0; line-height: 1.15;}
    [data-testid="stMain"] h2 {font-size: 1.25rem; padding: 0;}
    [data-testid="stMain"] h3 {font-size: 1.02rem; padding: 0;}
    [data-testid="stMain"] [data-testid="stMetricValue"] {font-size: 1.6rem; color: #216B48;}
    [data-testid="stMain"] [data-testid="stMetricLabel"] p {font-size: 0.82rem;}
    [data-testid="stMain"] [data-testid="stCaptionContainer"] p {font-size: 0.79rem;}
    [data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"] > div {
        padding: 0.75rem;
        background: #FFFFFF;
        border-radius: 0.65rem;
    }
    [data-testid="stMain"] [data-testid="stAlert"] p {font-size: 0.83rem;}
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] p {margin-bottom: 0;}
    @media (max-width: 700px) {
        [data-testid="stMainBlockContainer"], .main .block-container {
            padding-left: 0.8rem; padding-right: 0.8rem;
        }
    }
</style>
""", unsafe_allow_html=True)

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
        height=260, margin=dict(l=8, r=12, t=30, b=8),
        xaxis_title=None, yaxis_title=f"Farmgate price ({unit})",
        hovermode="x unified", legend=dict(orientation="h", y=1.08, x=0, font=dict(size=11)),
        xaxis=dict(showgrid=False, tickformat="%b %Y", nticks=9),
        yaxis=dict(tickprefix="₱", gridcolor="#E6ECE7"),
        plot_bgcolor="white", paper_bgcolor="white", font=dict(color="#22362B", size=12))
    return fig


# 3. Read and filter the datasets
try:
    history_data, evaluation_data, best_model_data, forecast_data = load_data()
except (FileNotFoundError, ValueError, KeyError) as error:
    st.error(f"Unable to load the saved project datasets: {error}")
    st.stop()

# Use only commodities that have saved forecast results.
commodity_options = best_model_data[["Category", "Commodity"]].drop_duplicates()
categories = sorted(commodity_options["Category"].unique())

with st.sidebar:
    st.title("🌱 AgriTrend")
    st.caption("Agricultural commodity price forecasting")
    st.markdown("**Select a commodity**")
    category = st.selectbox("Agricultural category", categories,
                            index=categories.index("Cereals") if "Cereals" in categories else 0)
    commodities = sorted(commodity_options.loc[
        commodity_options["Category"] == category, "Commodity"].unique())
    default_commodity = next((i for i, name in enumerate(commodities)
                              if name.startswith("Palay")), 0)
    commodity = st.selectbox("Commodity", commodities, index=default_commodity,
                             key=f"commodity_{category}")
    period = st.selectbox("Historical period", ["Last 12 months", "Last 24 months",
                           "Last 60 months", "All available history"], index=1)
    st.markdown("**Data coverage**")
    st.caption(f"Philippines · National level\n\n{len(commodity_options)} commodities · "
               f"{len(categories)} categories")
    st.markdown("[PSA OpenSTAT](https://openstat.psa.gov.ph/)  · Monthly farmgate prices")


history = select_commodity(history_data, category, commodity).sort_values("Date")
forecast = select_commodity(forecast_data, category, commodity).sort_values("Forecast Date")
selected_model = select_commodity(best_model_data, category, commodity)
evaluations = select_commodity(evaluation_data, category, commodity).sort_values(["MAE", "RMSE"])

if history.empty or len(forecast) != 6 or len(selected_model) != 1 or len(evaluations) != 3:
    st.error("The saved results for this commodity are incomplete. Please check the processed CSV files.")
    st.stop()

latest_date = history["Date"].iloc[-1]
latest_price = float(history["Price"].iloc[-1])
first_date = forecast["Forecast Date"].iloc[0]
final_date = forecast["Forecast Date"].iloc[-1]
final_price = float(forecast["Forecast Price"].iloc[-1])
model = selected_model.iloc[0]
expected_dates = pd.date_range(latest_date + pd.offsets.MonthBegin(1), periods=6, freq="MS")
if (latest_price <= 0 or not forecast["Forecast Date"].reset_index(drop=True).eq(pd.Series(expected_dates)).all()
        or not forecast["Last Observed Date"].eq(latest_date).all()
        or not forecast["Last Observed Price"].sub(latest_price).abs().lt(1e-8).all()
        or not forecast["Model"].eq(model["Model"]).all()):
    st.error("Saved forecasts do not match the historical data or selected model.")
    st.stop()

direction, change = price_direction(latest_price, final_price)
# Keep the currency label used by the current dashboard.
unit = "PHP"


# 4. Compact header and price cards
st.title("Commodity Price Outlook")
st.caption("Philippine national farmgate prices · Six-month estimates")
st.subheader(commodity)
st.caption(f"{category} · Latest observation: {latest_date:%B %Y} · "
           f"Forecast: {first_date:%b %Y} – {final_date:%b %Y}")

left, middle, right = st.columns(3)
with left:
    with st.container(border=True):
        st.metric("Latest recorded price", f"₱{latest_price:,.2f}")
        st.caption(f"{latest_date:%B %Y}")
with middle:
    with st.container(border=True):
        st.metric("Sixth-month forecast", f"₱{final_price:,.2f}")
        st.caption(f"{final_date:%B %Y}")
with right:
    with st.container(border=True):
        st.metric("Expected price direction", f"{change:+.2f}%")
        st.caption(direction)

# 5. One combined historical and forecast chart
months = {"Last 12 months": 12, "Last 24 months": 24, "Last 60 months": 60}
visible_history = history.tail(months[period]) if period in months else history
with st.container(border=True):
    st.markdown("### Historical and forecast price trend")
    st.plotly_chart(
        build_price_chart(visible_history, forecast, latest_date, latest_price, unit),
        use_container_width=True,
        config={"displaylogo": False, "scrollZoom": False}
    )
    st.caption("Solid green: historical prices · Dashed amber: forecast · "
               "Diamond markers: interpolated values, when present.")

# 6. Forecast table and model insights, side by side
forecast_col, insight_col = st.columns([1, 1])
with forecast_col:
    with st.container(border=True):
        st.markdown("### Six-month forecast")
        forecast_table = pd.DataFrame({
            "Month": forecast["Forecast Date"].dt.strftime("%B %Y"),
            "Estimated price": forecast["Forecast Price"].map(lambda p: f"₱{p:,.2f}")
        })
        st.dataframe(forecast_table, hide_index=True, use_container_width=True,
                     row_height=28, height=220)

with insight_col:
    with st.container(border=True):
        st.markdown("### Forecast insights")
        st.markdown(f"**{direction} price outlook**")
        st.write(f"By {final_date:%B %Y}, the estimated price is "
                 f"**₱{final_price:,.2f}** ({change:+.2f}% versus {latest_date:%B %Y}).")
        st.caption("Changes within ±5% are relatively stable. This measures net change, not continuous monthly movement.")
        st.markdown(f"**Selected model: {model['Model']}**")
        mae_col, rmse_col = st.columns(2)
        mae_col.metric("MAE", f"{model['MAE']:,.2f}", help="Mean absolute historical prediction error in PHP.")
        rmse_col.metric("RMSE", f"{model['RMSE']:,.2f}", help="Historical error metric that emphasizes larger errors.")
        with st.expander("Compare models and understand metrics"):
            st.dataframe(evaluations[["Model", "MAE", "RMSE"]].round(2),
                         hide_index=True, use_container_width=True)
            st.caption("Lowest MAE wins; RMSE breaks ties. Lower errors are better. "
                       "Chronological 80/20 split with six-month backtesting windows. "
                       "Historical errors do not guarantee future accuracy.")

# 7. Visible warning; detailed limitations are available on demand.
st.caption("Forecasts are estimates for decision support only, not guaranteed prices or selling recommendations.")
with st.expander("Data source and forecast limitations"):
    st.write("Source: Philippine Statistics Authority — [PSA OpenSTAT](https://openstat.psa.gov.ph/). "
             "National farmgate prices may differ from local prices. Weather, production, imports "
             "and other external factors are not included. Use forecasts alongside local market prices, "
             "storage conditions and marketing costs.")
    st.caption("AgriTrend · Elective 4 · Pangasinan State University, Urdaneta City Campus")
