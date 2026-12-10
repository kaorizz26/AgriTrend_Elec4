"""AgriTrend: display saved national farmgate prices and six-month forecasts."""
from math import isclose
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st


# 1. Dashboard configuration
st.set_page_config(page_title="AgriTrend | Farmgate Price Outlook", page_icon="🌱",
                   layout="wide")
DATA_DIR = Path(__file__).resolve().parent / "data" / "processed"
STABLE_THRESHOLD = 5.0
GREEN = "#216B48"
GOLD = "#B66C13"
HISTORY_PERIODS = {
    "Last 12 months": 12,
    "Last 24 months": 24,
    "Last 60 months": 60,
    "All available history": None,
}
PSA_TABLES = {
    "Cereals": "01",
    "Rootcrops": "02",
    "Beans and Legumes": "03",
    "Condiments": "04",
    "Fruit Vegetables": "05",
    "Leafy Vegetables": "06",
    "Fruits": "07",
}
# All 58 series use the unmarked entries in their PSA tables (pesos per kg).
PRICE_UNIT = "₱/kg"
MODEL_DESCRIPTIONS = {
    "Seasonal Naive": "Uses prices from the same months of the previous year.",
    "Holt-Winters": "Looks at past price changes and seasonal patterns.",
    "AutoARIMA": "Looks at patterns in recent prices and how they change over time.",
}
OUTLOOK_SUMMARIES = {
    "Increasing": "The sixth-month estimate is higher than the latest recorded price.",
    "Relatively stable": "The sixth-month estimate is close to the latest recorded price.",
    "Decreasing": "The sixth-month estimate is lower than the latest recorded price.",
}


# Keep the Streamlit layout compact and clear of its fixed top bar.
st.markdown("""
<style>
    [data-testid="stMainBlockContainer"] {
        padding: 3.4rem 1.5rem 1.5rem;
        max-width: 1500px;
    }
    [data-testid="stMain"] [data-testid="stVerticalBlock"] {gap: 0.65rem;}
    [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap: 0.8rem;}
    [data-testid="stMain"] h1 {font-size: 1.95rem; padding: 0;}
    [data-testid="stMain"] h2 {font-size: 1.3rem; padding: 0; overflow-wrap: anywhere;}
    [data-testid="stMain"] h3 {font-size: 1.08rem; padding: 0; line-height: 1.4;}
    [data-testid="stMain"] [data-testid="stMetricValue"] {
        font-size: 1.6rem; line-height: 1.25; color: #216B48;
    }
    [data-testid="stMain"] [data-testid="stCaptionContainer"],
    [data-testid="stMain"] [data-testid="stCaptionContainer"] p {color: #42584B;}
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"],
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {color: #DDEBDD;}
    [data-testid="stSidebar"] a {color: #C4E6C8;}
    [data-testid="stVerticalBlock"][class*="st-key-card-"] {
        background: #FFFFFF;
        border-radius: 0.6rem;
    }
    [data-testid="stVerticalBlock"][class*="st-key-card-kpi-"] {gap: 0.25rem;}
    [data-testid="stSidebar"] [data-testid="stSidebarContent"] {padding-top: 0;}
    [role="option"] {white-space: normal;}
    @media (max-width: 700px) {
        [data-testid="stMainBlockContainer"] {padding-inline: 0.85rem;}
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
    # Keep exact 5% changes stable even when decimal arithmetic adds a tiny error.
    if isclose(abs(change), STABLE_THRESHOLD, rel_tol=0, abs_tol=1e-10):
        change = STABLE_THRESHOLD if change > 0 else -STABLE_THRESHOLD
    if change > STABLE_THRESHOLD:
        direction = "Increasing"
    elif change < -STABLE_THRESHOLD:
        direction = "Decreasing"
    else:
        direction = "Relatively stable"
    return direction, change


def build_price_chart(history, forecast):
    """Show recorded prices, estimates that fill gaps, and future estimates."""
    fig = go.Figure()
    price_hover = "%{x|%b %Y}<br>₱%{y:,.2f}/kg"
    estimated = history["Was_Interpolated"]
    fig.add_trace(go.Scatter(
        x=history["Date"], y=history["Price"].mask(estimated), mode="lines+markers",
        name="Recorded prices", line=dict(color=GREEN, width=2.5),
        marker=dict(size=4),
        hovertemplate=price_hover + "<extra>Recorded price</extra>"))

    if estimated.any():
        # Keep the green line broken wherever the source price was missing.
        interpolated = history.loc[estimated]
        fig.add_trace(go.Scatter(
            x=interpolated["Date"], y=interpolated["Price"], mode="markers",
            name="Estimated past prices",
            marker=dict(color="#51617A", size=9, symbol="diamond-open"),
            hovertemplate=price_hover + "<extra>Estimated past price</extra>"))

    # Join the two lines visually without adding a month to the forecast trace.
    fig.add_trace(go.Scatter(
        x=[history["Date"].iloc[-1], forecast["Forecast Date"].iloc[0]],
        y=[history["Price"].iloc[-1], forecast["Forecast Price"].iloc[0]],
        mode="lines", line=dict(color=GOLD, width=2.5, dash="dash"),
        showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(
        x=forecast["Forecast Date"], y=forecast["Forecast Price"],
        mode="lines+markers", name="Forecast estimates",
        line=dict(color=GOLD, width=2.5, dash="dash"), marker=dict(size=7),
        hovertemplate=price_hover + "<extra>Forecast estimate</extra>"))
    fig.add_vrect(x0=forecast["Forecast Date"].iloc[0] - pd.Timedelta(days=15),
                  x1=forecast["Forecast Date"].iloc[-1] + pd.Timedelta(days=15),
                  fillcolor="#FBF0DB", opacity=0.7, line_width=0, layer="below")
    fig.update_layout(
        height=275, margin=dict(l=12, r=14, t=46, b=10),
        yaxis_title=f"Farmgate price ({PRICE_UNIT})",
        hovermode="closest",
        legend=dict(orientation="h", y=1.035, yanchor="bottom", x=0, font=dict(size=12)),
        xaxis=dict(showgrid=False, tickformat="%b %Y", nticks=8, automargin=True),
        yaxis=dict(gridcolor="#E6ECE7", automargin=True),
        plot_bgcolor="white", paper_bgcolor="white", font=dict(color="#22362B", size=12))
    return fig


def format_price(price):
    return f"₱{price:,.2f}/kg"


def describe_extreme(forecast, price):
    """List every tied month at the highest or lowest saved price."""
    months = forecast.loc[forecast["Forecast Price"] == price, "Forecast Date"]
    return f"{format_price(price)} in {', '.join(months.dt.strftime('%b %Y'))}"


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
    if len(commodity) > 30:
        st.caption(commodity)
    period = st.selectbox("Historical period", list(HISTORY_PERIODS), index=1,
                          help="Choose how many months of past prices you want to view.")
    st.markdown("**Data coverage**")
    st.caption(f"Philippine national farmgate prices\n\n"
               f"{len(commodity_options)} commodities across {len(categories)} categories")
    source_url = ("https://openstat.psa.gov.ph/PXWeb/pxweb/en/DB/DB__2M__NFG/"
                  f"0032M4AFN{PSA_TABLES[category]}.px/")
    st.markdown(f"[PSA OpenSTAT]({source_url})")


history = select_commodity(history_data, category, commodity).sort_values("Date")
forecast = select_commodity(forecast_data, category, commodity).sort_values("Forecast Date")
selected_model = select_commodity(best_model_data, category, commodity)
evaluations = select_commodity(evaluation_data, category, commodity).sort_values(["MAE", "RMSE"])

recorded_history = history.loc[~history["Was_Interpolated"]]
if (recorded_history.empty or len(forecast) != 6 or len(selected_model) != 1
        or len(evaluations) != 3 or set(evaluations["Model"]) != set(MODEL_DESCRIPTIONS)):
    st.error("The saved results for this commodity are incomplete. Please check the processed CSV files.")
    st.stop()

latest_date = recorded_history["Date"].iloc[-1]
latest_price = recorded_history["Price"].iloc[-1]
first_date = forecast["Forecast Date"].iloc[0]
final_date = forecast["Forecast Date"].iloc[-1]
final_price = forecast["Forecast Price"].iloc[-1]
model = selected_model.iloc[0]
top_result = evaluations.iloc[0]
expected_dates = pd.date_range(latest_date + pd.offsets.MonthBegin(1), periods=6, freq="MS")
if (not latest_price > 0 or history["Date"].iloc[-1] != latest_date
        or not pd.DatetimeIndex(forecast["Forecast Date"]).equals(expected_dates)
        or forecast["Forecast Price"].isna().any()
        or not forecast["Last Observed Date"].eq(latest_date).all()
        or not forecast["Last Observed Price"].sub(latest_price).abs().lt(1e-8).all()
        or not forecast["Model"].eq(model["Model"]).all()
        or model["Model"] != top_result["Model"]
        or not model[["MAE", "RMSE"]].equals(top_result[["MAE", "RMSE"]])):
    st.error("The saved prices and model results disagree for this commodity. "
             "Please check the processed CSV files.")
    st.stop()

direction, change = price_direction(latest_price, final_price)
highest_price = forecast["Forecast Price"].max()
lowest_price = forecast["Forecast Price"].min()
selection_reason = "This method had the smallest average price error (MAE) in past tests."
if evaluations["MAE"].eq(model["MAE"]).sum() > 1:
    selection_reason = ("This method tied for the smallest average price error (MAE). "
                        "It was chosen using RMSE, which gives more weight to big mistakes.")


# 4. Compact header and price cards
st.title("Commodity Price Outlook")
st.subheader(commodity)
st.caption(f"Philippine national farmgate prices · Latest record {latest_date:%B %Y} · "
           f"Forecast {first_date:%b %Y} to {final_date:%b %Y}")

left, middle, right = st.columns(3)
with left:
    with st.container(border=True, key="card-kpi-latest"):
        st.metric("Latest recorded price", format_price(latest_price),
                  help="The most recent farmgate price available in the saved records.")
        st.caption(f"{latest_date:%B %Y}")
with middle:
    with st.container(border=True, key="card-kpi-sixth"):
        st.metric("Sixth-month forecast", format_price(final_price),
                  help="The estimated price six months after the latest recorded month.")
        st.caption(f"{final_date:%B %Y}")
with right:
    with st.container(border=True, key="card-kpi-change"):
        st.metric("Expected change", f"{change:+.2f}%",
                  help="Shows how much higher or lower the sixth-month estimate is "
                       "compared with the latest recorded price.")
        st.caption(direction)

# 5. One combined historical and forecast chart
months = HISTORY_PERIODS[period]
visible_history = history.tail(months) if months else history
with st.container(border=True, key="card-chart"):
    st.subheader("Past prices and six-month forecast", anchor=False)
    st.plotly_chart(
        build_price_chart(visible_history, forecast),
        width="stretch",
        config={"displaylogo": False, "scrollZoom": False}
    )
    if visible_history["Was_Interpolated"].any():
        st.caption("Diamond markers show missing past prices estimated using nearby records.")

# 6. Forecast table and model insights, side by side
forecast_col, insight_col = st.columns([1, 1.35])
with forecast_col:
    with st.container(border=True, key="card-forecast"):
        st.subheader("Six-month forecast", anchor=False)
        forecast_table = pd.DataFrame({
            "Month": forecast["Forecast Date"].dt.strftime("%B %Y"),
            "Estimated price": forecast["Forecast Price"],
        })
        st.dataframe(forecast_table, hide_index=True, width="stretch",
                     row_height=29, height=213, column_config={
                         "Estimated price": st.column_config.NumberColumn(
                             f"Price ({PRICE_UNIT})", format="%.2f"),
                     })

with insight_col:
    with st.container(border=True, key="card-outlook"):
        st.subheader("Price outlook", anchor=False)
        st.write(OUTLOOK_SUMMARIES[direction])
        st.markdown(
            f"**Highest estimated price** · {describe_extreme(forecast, highest_price)}  \n"
            f"**Lowest estimated price** · {describe_extreme(forecast, lowest_price)}"
        )
        st.markdown("**What this means for you**")
        st.write("When planning sales, compare the estimates with prices from local buyers. "
                 "Allow for storage and transport costs and how long your crop stays fresh.")

st.caption("These national price estimates can differ from local buyer prices. "
           "Actual prices may be higher or lower.")

with st.expander("Model performance and comparison"):
    st.markdown(f"**Selected model** · {model['Model']}")
    st.write(MODEL_DESCRIPTIONS[model["Model"]])
    st.caption(selection_reason)
    mae_col, rmse_col = st.columns(2)
    mae_col.metric("MAE", format_price(model["MAE"]),
                   help="Shows how far the estimates were from the known past prices, on average. "
                        "Smaller errors are better.")
    rmse_col.metric("RMSE", format_price(model["RMSE"]),
                    help="Measures prediction mistakes, giving more weight to large mistakes. "
                         "Smaller values are better.")
    st.caption(f"For example, this model's estimates were off by about "
               f"**{format_price(model['MAE'])} on average** in past tests.")
    comparison = evaluations[["Model", "MAE", "RMSE"]].copy()
    comparison["Selected"] = comparison["Model"].eq(model["Model"]).map({True: "Yes", False: ""})
    st.dataframe(comparison, hide_index=True, width="stretch", column_config={
        "MAE": st.column_config.NumberColumn(f"MAE ({PRICE_UNIT})", format="%.2f"),
        "RMSE": st.column_config.NumberColumn(f"RMSE ({PRICE_UNIT})", format="%.2f"),
    })
    st.caption("Smaller errors are better. AgriTrend picks the model with the lowest MAE "
               "and uses the lowest RMSE to break ties. Future estimates can miss by more.")
    st.caption("In testing, the earliest 80% of prices formed the starting training set. "
               "The models were tested in six-month blocks from the latest 20%, "
               "using only data available before each block.")

# 7. Explain the limits of the saved data and what the price labels mean.
with st.expander("Data source and forecast limits"):
    st.write("Farmgate prices are what farmers receive for their crops at the farm. "
             "The latest recorded price is the most recent month in the saved data. "
             "Some missing past prices were estimated using nearby records.")
    st.write("AgriTrend compares the sixth-month estimate with the latest record. "
             "Above +5% is increasing, below −5% is decreasing, and −5% to +5% is "
             "relatively stable. This rule compares two months. Prices can move either way in between.")
    st.write("The estimates use past prices. Weather, crop supply and imports can change actual prices.")
    st.markdown(f"[Philippine Statistics Authority · PSA OpenSTAT]({source_url})")
    st.caption("AgriTrend · Elective 4 · Pangasinan State University, Urdaneta City Campus")
