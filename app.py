from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st


DATA_PATH = Path(__file__).with_name("supermarket_sales.csv")
REQUIRED_COLUMNS = {
    "Invoice ID",
    "Branch",
    "City",
    "Customer type",
    "Product line",
    "Quantity",
    "Total",
    "Date",
    "Time",
    "Payment",
    "gross income",
    "Rating",
}
COLORS = {
    "navy": "#17324D",
    "teal": "#14A89A",
    "blue": "#4C78A8",
    "orange": "#F28E2B",
    "muted": "#718096",
}


st.set_page_config(
    page_title="Supermarket Sales | Business Pulse",
    page_icon="🛒",
    layout="wide",
)

st.markdown(
    """
    <style>
    .stApp { background: #f4f7fb; }
    .block-container { max-width: 1440px; padding-top: 2rem; padding-bottom: 3rem; }
    [data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #e6ebf2;
        border-radius: 14px;
        padding: 16px 18px;
        box-shadow: 0 3px 12px rgba(23, 50, 77, 0.04);
    }
    [data-testid="stMetricLabel"] { color: #718096; }
    h1, h2, h3 { color: #17324d; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def load_data() -> pd.DataFrame:
    if not DATA_PATH.is_file():
        raise FileNotFoundError(
            f"Could not find {DATA_PATH.name}. Keep it in the same folder as app.py."
        )

    data = pd.read_csv(DATA_PATH)
    missing_columns = sorted(REQUIRED_COLUMNS.difference(data.columns))
    if missing_columns:
        raise ValueError(
            "The CSV is missing required columns: " + ", ".join(missing_columns)
        )
    if data.empty:
        raise ValueError("The CSV contains no transactions.")

    data["Date"] = pd.to_datetime(data["Date"], format="%m/%d/%Y", errors="coerce")
    if data["Date"].isna().any():
        raise ValueError("Some transaction dates are missing or not in M/D/YYYY format.")

    for column in ["Total", "gross income", "Rating", "Quantity"]:
        data[column] = pd.to_numeric(data[column], errors="coerce")
        if data[column].isna().any():
            raise ValueError(f"Some values in '{column}' are missing or not numeric.")

    data["Hour"] = pd.to_datetime(data["Time"], format="%H:%M", errors="coerce").dt.hour
    return data


try:
    sales = load_data()
except (FileNotFoundError, ValueError) as error:
    st.error(str(error))
    st.stop()

minimum_date = sales["Date"].min().date()
maximum_date = sales["Date"].max().date()

st.sidebar.title("Dashboard filters")
st.sidebar.caption("Narrow the view to the transactions you want to explore.")
date_selection = st.sidebar.date_input(
    "Transaction dates",
    value=(minimum_date, maximum_date),
    min_value=minimum_date,
    max_value=maximum_date,
)
if isinstance(date_selection, tuple):
    if len(date_selection) == 2:
        start_date, end_date = date_selection
    elif len(date_selection) == 1:
        start_date = end_date = date_selection[0]
    else:
        st.info("Select at least one transaction date to view the dashboard.")
        st.stop()
else:
    start_date = end_date = date_selection

branches = st.sidebar.multiselect(
    "Branch",
    options=sorted(sales["Branch"].dropna().unique()),
    default=sorted(sales["Branch"].dropna().unique()),
)
products = st.sidebar.multiselect(
    "Product line",
    options=sorted(sales["Product line"].dropna().unique()),
    default=sorted(sales["Product line"].dropna().unique()),
)
customer_types = st.sidebar.multiselect(
    "Customer type",
    options=sorted(sales["Customer type"].dropna().unique()),
    default=sorted(sales["Customer type"].dropna().unique()),
)
payments = st.sidebar.multiselect(
    "Payment method",
    options=sorted(sales["Payment"].dropna().unique()),
    default=sorted(sales["Payment"].dropna().unique()),
)

start_timestamp = pd.Timestamp(start_date)
end_timestamp = pd.Timestamp(end_date) + pd.Timedelta(days=1)
filtered = sales.loc[
    sales["Date"].ge(start_timestamp)
    & sales["Date"].lt(end_timestamp)
    & sales["Branch"].isin(branches)
    & sales["Product line"].isin(products)
    & sales["Customer type"].isin(customer_types)
    & sales["Payment"].isin(payments)
].copy()

st.title("🛒 Supermarket Sales")
st.caption(
    f"Business pulse · {minimum_date:%b %d, %Y} – {maximum_date:%b %d, %Y} · "
    "Sales are shown in the dataset's units (currency not specified)."
)

if filtered.empty:
    st.info("No transactions match these filters. Expand the date range or selections.")
    st.stop()

total_sales = filtered["Total"].sum()
gross_income = filtered["gross income"].sum()
transactions = len(filtered)
average_rating = filtered["Rating"].mean()

metric_columns = st.columns(4)
metric_columns[0].metric("Total sales", f"{total_sales:,.2f}")
metric_columns[1].metric("Gross income", f"{gross_income:,.2f}")
metric_columns[2].metric("Transactions", f"{transactions:,}")
metric_columns[3].metric("Average rating", f"{average_rating:.2f} / 10")
st.caption(
    f"Average transaction: {total_sales / transactions:,.2f} · "
    f"Units sold: {int(filtered['Quantity'].sum()):,}"
)

product_sales = (
    filtered.groupby("Product line", as_index=False)
    .agg(Sales=("Total", "sum"), Transactions=("Invoice ID", "count"))
    .sort_values("Sales", ascending=False)
)
branch_sales = (
    filtered.groupby(["Branch", "City"], as_index=False)
    .agg(
        Sales=("Total", "sum"),
        Gross_income=("gross income", "sum"),
        Transactions=("Invoice ID", "count"),
        Rating=("Rating", "mean"),
    )
    .sort_values("Sales", ascending=False)
)
rating_by_product = (
    filtered.groupby("Product line", as_index=False)
    .agg(Rating=("Rating", "mean"))
    .sort_values("Rating", ascending=False)
)
payment_mix = (
    filtered.groupby("Payment", as_index=False)
    .agg(Transactions=("Invoice ID", "count"), Sales=("Total", "sum"))
)

insight_columns = st.columns([1.2, 1, 1])
with insight_columns[0]:
    st.subheader("Quick read")
    top_product = product_sales.iloc[0]
    top_branch = branch_sales.iloc[0]
    busiest_payment = payment_mix.sort_values("Transactions", ascending=False).iloc[0]
    top_rated_product = rating_by_product.iloc[0]
    st.markdown(
        f"""
        - **Leading product line:** {top_product['Product line']} brings in
          {top_product['Sales']:,.2f} ({top_product['Sales'] / total_sales:.1%} of sales).
        - **Leading branch:** {top_branch['Branch']} · {top_branch['City']} at
          {top_branch['Sales']:,.2f} in sales.
        - **Most-used payment:** {busiest_payment['Payment']} accounts for
          {int(busiest_payment['Transactions']):,} transactions.
        - **Highest-rated product line:** {top_rated_product['Product line']} at
          {top_rated_product['Rating']:.2f} / 10.
        """
    )
with insight_columns[1]:
    st.subheader("At a glance")
    st.metric("Gross income rate", f"{gross_income / total_sales:.2%}")
    st.metric(
        "Member share",
        f"{filtered['Customer type'].eq('Member').mean():.1%}",
        help="Share of filtered transactions made by members.",
    )
with insight_columns[2]:
    st.subheader("Dataset note")
    st.write(
        "This is a historical snapshot covering the first quarter of 2019, "
        "not a live sales feed. Use the sidebar to compare branches, products, "
        "customer types, payment methods, and dates."
    )

st.divider()
st.subheader("Sales trend")
daily = (
    filtered.groupby(filtered["Date"].dt.normalize())["Total"]
    .sum()
    .rename("Sales")
    .reindex(
        pd.date_range(start=start_timestamp, end=pd.Timestamp(end_date), freq="D"),
        fill_value=0,
    )
    .rename_axis("Date")
    .reset_index()
)
daily["7-day average"] = daily["Sales"].rolling(7, min_periods=1).mean()
trend_base = alt.Chart(daily).encode(
    x=alt.X("Date:T", title=None, axis=alt.Axis(format="%b %d", labelAngle=0)),
    tooltip=[
        alt.Tooltip("Date:T", title="Date", format="%b %d, %Y"),
        alt.Tooltip("Sales:Q", title="Sales", format=",.2f"),
        alt.Tooltip("7-day average:Q", title="7-day average", format=",.2f"),
    ],
)
trend_chart = (
    trend_base.mark_area(color=COLORS["teal"], opacity=0.12).encode(
        y=alt.Y("Sales:Q", title="Sales", axis=alt.Axis(format=",.0f"))
    )
    + trend_base.mark_line(color=COLORS["teal"], strokeWidth=2.5).encode(
        y=alt.Y("Sales:Q", title="Sales")
    )
    + trend_base.mark_line(color=COLORS["orange"], strokeDash=[6, 4]).encode(
        y=alt.Y("7-day average:Q", title="Sales")
    )
)
st.altair_chart(trend_chart.properties(height=280), width="stretch")

left_chart, right_chart = st.columns(2)
with left_chart:
    st.subheader("Sales by product line")
    product_chart = (
        alt.Chart(product_sales)
        .mark_bar(cornerRadiusEnd=5)
        .encode(
            x=alt.X("Sales:Q", title="Sales", axis=alt.Axis(format=",.0f")),
            y=alt.Y("Product line:N", sort="-x", title=None),
            color=alt.Color(
                "Product line:N",
                scale=alt.Scale(scheme="tableau10"),
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("Product line:N", title="Product line"),
                alt.Tooltip("Sales:Q", title="Sales", format=",.2f"),
                alt.Tooltip("Transactions:Q", title="Transactions"),
            ],
        )
        .properties(height=245)
    )
    st.altair_chart(product_chart, width="stretch")
with right_chart:
    st.subheader("Branch performance")
    branch_chart = (
        alt.Chart(branch_sales)
        .mark_bar(cornerRadiusEnd=5, color=COLORS["blue"])
        .encode(
            x=alt.X("Sales:Q", title="Sales", axis=alt.Axis(format=",.0f")),
            y=alt.Y("Branch:N", sort="-x", title="Branch"),
            tooltip=[
                alt.Tooltip("Branch:N"),
                alt.Tooltip("City:N"),
                alt.Tooltip("Sales:Q", format=",.2f"),
                alt.Tooltip("Transactions:Q"),
                alt.Tooltip("Rating:Q", format=".2f"),
            ],
        )
        .properties(height=245)
    )
    st.altair_chart(branch_chart, width="stretch")

left_detail, right_detail = st.columns(2)
with left_detail:
    st.subheader("How customers pay")
    payment_chart = (
        alt.Chart(payment_mix)
        .mark_arc(innerRadius=62, outerRadius=108)
        .encode(
            theta=alt.Theta("Transactions:Q"),
            color=alt.Color("Payment:N", scale=alt.Scale(scheme="set2"), title=None),
            tooltip=[
                alt.Tooltip("Payment:N"),
                alt.Tooltip("Transactions:Q"),
                alt.Tooltip("Sales:Q", format=",.2f"),
            ],
        )
        .properties(height=270)
    )
    st.altair_chart(payment_chart, width="stretch")
with right_detail:
    st.subheader("Sales by hour")
    hourly = (
        filtered.dropna(subset=["Hour"])
        .groupby("Hour", as_index=False)
        .agg(Sales=("Total", "sum"), Transactions=("Invoice ID", "count"))
        .sort_values("Hour")
    )
    hour_chart = (
        alt.Chart(hourly)
        .mark_bar(color=COLORS["orange"], cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X("Hour:O", title="Hour of day", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("Sales:Q", title="Sales", axis=alt.Axis(format=",.0f")),
            tooltip=[
                alt.Tooltip("Hour:O", title="Hour"),
                alt.Tooltip("Sales:Q", format=",.2f"),
                alt.Tooltip("Transactions:Q"),
            ],
        )
        .properties(height=270)
    )
    st.altair_chart(hour_chart, width="stretch")

with st.expander("Branch details and filtered transactions"):
    st.dataframe(
        branch_sales.rename(
            columns={
                "Gross_income": "Gross income",
                "Transactions": "Transactions",
                "Rating": "Avg rating",
            }
        ).style.format(
            {
                "Sales": "{:,.2f}",
                "Gross income": "{:,.2f}",
                "Avg rating": "{:.2f}",
            }
        ),
        width="stretch",
        hide_index=True,
    )
    st.download_button(
        "Download filtered transactions (CSV)",
        data=filtered.drop(columns=["Hour"]).to_csv(index=False).encode("utf-8"),
        file_name="filtered_supermarket_sales.csv",
        mime="text/csv",
    )
