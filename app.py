"""
Retail Transaction Analysis Dashboard
Run:
    pip install -r requirements.txt
    streamlit run app.py

The app can use the two CSV files in the same folder or accept uploads in the sidebar.
"""
from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px

st.set_page_config(
    page_title="Retail Analytics Dashboard",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------- Styling ----------
st.markdown("""
<style>
    .main { background-color: #f7f8fc; }
    [data-testid="stMetric"] {
        background: white; padding: 16px 18px; border-radius: 12px;
        border: 1px solid #e9edf5;
    }
    div[data-testid="stSidebar"] { background: #101827; }
    div[data-testid="stSidebar"] * { color: #f4f6fb; }
    .hero {
        padding: 22px 26px; border-radius: 16px; color: white;
        background: linear-gradient(110deg, #172554, #2563eb);
        margin-bottom: 18px;
    }
    .hero h1 { margin: 0; font-size: 30px; }
    .hero p { margin: 7px 0 0 0; color: #dbeafe; }
    .section-title { font-size: 20px; font-weight: 700; margin: 8px 0 12px; }
</style>
""", unsafe_allow_html=True)


# ---------- Data loading ----------
@st.cache_data(show_spinner=False)
def read_csv_file(file_or_path):
    return pd.read_csv(file_or_path)

def load_data():
    base = Path(__file__).resolve().parent
    tx_upload = st.session_state.get("transactions_upload")
    resp_upload = st.session_state.get("response_upload")

    tx_path = base / "Retail_Data_Transactions.csv"
    resp_path = base / "Retail_Data_Response.csv"

    if tx_upload is not None:
        transactions = read_csv_file(tx_upload)
    elif tx_path.exists():
        transactions = read_csv_file(tx_path)
    else:
        transactions = None

    if resp_upload is not None:
        responses = read_csv_file(resp_upload)
    elif resp_path.exists():
        responses = read_csv_file(resp_path)
    else:
        responses = None

    return transactions, responses


# ---------- Sidebar ----------
st.sidebar.markdown("## 🛍️ Retail Analytics")
st.sidebar.caption("Transaction insights and customer behaviour")
st.sidebar.markdown("---")
st.sidebar.markdown("### Upload data")
st.sidebar.file_uploader(
    "Transactions CSV", type=["csv"], key="transactions_upload",
    help="Expected columns: customer_id, trans_date, tran_amount"
)
st.sidebar.file_uploader(
    "Customer response CSV", type=["csv"], key="response_upload",
    help="Expected columns: customer_id, response"
)

transactions, responses = load_data()

if transactions is None:
    st.title("Retail Transaction Analysis")
    st.info("Upload **Retail_Data_Transactions.csv** from the sidebar, or place it beside app.py.")
    st.stop()

required_tx = {"customer_id", "trans_date", "tran_amount"}
missing_tx = required_tx - set(transactions.columns)
if missing_tx:
    st.error(f"Transactions CSV is missing required columns: {', '.join(sorted(missing_tx))}")
    st.stop()

transactions = transactions.copy()
transactions["trans_date"] = pd.to_datetime(transactions["trans_date"], errors="coerce", dayfirst=True)
transactions["tran_amount"] = pd.to_numeric(transactions["tran_amount"], errors="coerce")
transactions = transactions.dropna(subset=["customer_id", "trans_date", "tran_amount"])

if responses is not None:
    if not {"customer_id", "response"}.issubset(responses.columns):
        st.warning("Response CSV must contain customer_id and response. Response analysis is disabled.")
        responses = None
    else:
        responses = responses[["customer_id", "response"]].drop_duplicates("customer_id")
        df = transactions.merge(responses, on="customer_id", how="left")
else:
    df = transactions.copy()
    df["response"] = pd.NA

if df.empty:
    st.warning("No valid transaction rows were found in the uploaded data.")
    st.stop()

df["month_year"] = df["trans_date"].dt.to_period("M").astype(str)
df["month"] = df["trans_date"].dt.month
df["amount_category"] = df["tran_amount"].apply(lambda x: "High" if x >= 100 else "Low")

# ---------- Header ----------
st.markdown("""
<div class="hero">
  <h1>Retail Transaction Analysis</h1>
  <p>Understand sales trends, customer activity, spending patterns and response behaviour.</p>
</div>
""", unsafe_allow_html=True)

# ---------- Filters ----------
st.sidebar.markdown("---")
st.sidebar.markdown("### Filters")
min_date = df["trans_date"].min().date()
max_date = df["trans_date"].max().date()
date_range = st.sidebar.date_input("Transaction date range", value=(min_date, max_date),
                                   min_value=min_date, max_value=max_date)
if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = min_date, max_date

customer_options = sorted(df["customer_id"].astype(str).unique().tolist())
selected_customers = st.sidebar.multiselect("Customers", customer_options, default=[])
amount_min = float(df["tran_amount"].min())
amount_max = float(df["tran_amount"].max())
amount_range = st.sidebar.slider(
    "Transaction amount", min_value=amount_min, max_value=amount_max,
    value=(amount_min, amount_max)
)

filtered = df[
    (df["trans_date"].dt.date >= start_date) &
    (df["trans_date"].dt.date <= end_date) &
    (df["tran_amount"].between(amount_range[0], amount_range[1]))
].copy()
if selected_customers:
    filtered = filtered[filtered["customer_id"].astype(str).isin(selected_customers)]

if filtered.empty:
    st.warning("No transactions match the selected filters. Adjust the filters in the sidebar.")
    st.stop()

# ---------- KPI row ----------
total_sales = filtered["tran_amount"].sum()
total_transactions = len(filtered)
unique_customers = filtered["customer_id"].nunique()
avg_transaction = filtered["tran_amount"].mean()
k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Sales", f"{total_sales:,.0f}")
k2.metric("Transactions", f"{total_transactions:,}")
k3.metric("Unique Customers", f"{unique_customers:,}")
k4.metric("Average Transaction", f"{avg_transaction:,.2f}")

st.markdown("---")

# ---------- Sales overview ----------
st.markdown('<div class="section-title">Sales Overview</div>', unsafe_allow_html=True)
monthly = (filtered.set_index("trans_date").resample("MS")["tran_amount"]
           .sum().reset_index(name="sales"))
left, right = st.columns([1.65, 1])
with left:
    fig = px.line(monthly, x="trans_date", y="sales", markers=True,
                  title="Monthly Sales Trend", labels={"trans_date": "Month", "sales": "Sales"})
    fig.update_layout(margin=dict(l=10, r=10, t=55, b=10), hovermode="x unified")
    st.plotly_chart(fig, use_container_width=True)
with right:
    month_sales = filtered.groupby(filtered["trans_date"].dt.month)["tran_amount"].sum().sort_values(ascending=False)
    month_sales.index = month_sales.index.map(lambda m: pd.Timestamp(2000, int(m), 1).strftime("%b"))
    fig = px.bar(month_sales.reset_index(name="sales"), x="trans_date", y="sales",
                 title="Sales by Month", labels={"trans_date": "Month", "sales": "Sales"})
    fig.update_layout(margin=dict(l=10, r=10, t=55, b=10))
    st.plotly_chart(fig, use_container_width=True)

# ---------- Customer insights ----------
st.markdown('<div class="section-title">Customer Insights</div>', unsafe_allow_html=True)
cust = (filtered.groupby("customer_id")
        .agg(transactions=("tran_amount", "size"),
             total_spend=("tran_amount", "sum"),
             avg_spend=("tran_amount", "mean"),
             last_purchase=("trans_date", "max"))
        .reset_index())
top_spenders = cust.nlargest(10, "total_spend").sort_values("total_spend")
most_active = cust.nlargest(10, "transactions").sort_values("transactions")
c1, c2 = st.columns(2)
with c1:
    fig = px.bar(top_spenders, x="total_spend", y="customer_id", orientation="h",
                 title="Top 10 Customers by Spend",
                 labels={"total_spend": "Total Spend", "customer_id": "Customer"})
    fig.update_layout(margin=dict(l=10, r=10, t=55, b=10))
    st.plotly_chart(fig, use_container_width=True)
with c2:
    fig = px.bar(most_active, x="transactions", y="customer_id", orientation="h",
                 title="Top 10 Customers by Transaction Count",
                 labels={"transactions": "Transactions", "customer_id": "Customer"})
    fig.update_layout(margin=dict(l=10, r=10, t=55, b=10))
    st.plotly_chart(fig, use_container_width=True)

# ---------- Spending distribution ----------
st.markdown('<div class="section-title">Transaction Analysis</div>', unsafe_allow_html=True)
d1, d2 = st.columns(2)
with d1:
    fig = px.histogram(filtered, x="tran_amount", nbins=35,
                       title="Transaction Amount Distribution",
                       labels={"tran_amount": "Transaction Amount"})
    fig.update_layout(margin=dict(l=10, r=10, t=55, b=10))
    st.plotly_chart(fig, use_container_width=True)
with d2:
    category_counts = filtered["amount_category"].value_counts().rename_axis("category").reset_index(name="transactions")
    fig = px.pie(category_counts, names="category", values="transactions",
                 title="High vs Low Transactions", hole=0.45)
    fig.update_layout(margin=dict(l=10, r=10, t=55, b=10))
    st.plotly_chart(fig, use_container_width=True)

# ---------- Response / churn-style analysis ----------
st.markdown('<div class="section-title">Customer Response Analysis</div>', unsafe_allow_html=True)
if filtered["response"].notna().any():
    response_data = filtered.dropna(subset=["response"]).copy()
    response_data["response"] = response_data["response"].astype(str)
    response_counts = response_data["response"].value_counts().rename_axis("response").reset_index(name="customers")
    r1, r2 = st.columns([1, 1.4])
    with r1:
        fig = px.pie(response_counts, names="response", values="customers",
                     title="Response Distribution", hole=0.45)
        fig.update_layout(margin=dict(l=10, r=10, t=55, b=10))
        st.plotly_chart(fig, use_container_width=True)
    with r2:
        response_summary = (response_data.groupby("response")
                            .agg(customers=("customer_id", "nunique"),
                                 transactions=("tran_amount", "size"),
                                 sales=("tran_amount", "sum"))
                            .reset_index())
        fig = px.bar(response_summary, x="response", y="customers",
                     title="Customers by Response",
                     labels={"response": "Response", "customers": "Unique Customers"})
        fig.update_layout(margin=dict(l=10, r=10, t=55, b=10))
        st.plotly_chart(fig, use_container_width=True)
    st.caption("The response field is shown as supplied in the dataset (for example, 0 and 1); it is not automatically interpreted as churn.")
else:
    st.info("Response data is unavailable. Upload Retail_Data_Response.csv to enable this section.")

# ---------- RFM-style customer segmentation ----------
st.markdown('<div class="section-title">Customer Value Segmentation (RFM)</div>', unsafe_allow_html=True)
reference_date = filtered["trans_date"].max() + pd.Timedelta(days=1)
rfm = (filtered.groupby("customer_id")
       .agg(Recency=("trans_date", lambda x: (reference_date - x.max()).days),
            Frequency=("tran_amount", "count"),
            Monetary=("tran_amount", "sum"))
       .reset_index())
if len(rfm) >= 3:
    # Rank-based scores adapt to the selected data range and avoid fixed date assumptions.
    rfm["R_score"] = pd.qcut(rfm["Recency"].rank(method="first"), 3, labels=[3, 2, 1]).astype(int)
    rfm["F_score"] = pd.qcut(rfm["Frequency"].rank(method="first"), 3, labels=[1, 2, 3]).astype(int)
    rfm["M_score"] = pd.qcut(rfm["Monetary"].rank(method="first"), 3, labels=[1, 2, 3]).astype(int)
    rfm["RFM_score"] = rfm[["R_score", "F_score", "M_score"]].sum(axis=1)
    rfm["Segment"] = pd.cut(rfm["RFM_score"], bins=[2, 4, 6, 9],
                            labels=["Needs Attention", "Regular", "High Value"], include_lowest=True)
    seg = rfm["Segment"].value_counts().rename_axis("segment").reset_index(name="customers")
    fig = px.bar(seg, x="segment", y="customers", title="Customers by RFM Segment",
                 labels={"segment": "Segment", "customers": "Customers"})
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(rfm.sort_values(["RFM_score", "Monetary"], ascending=False),
                 use_container_width=True, hide_index=True)
else:
    st.info("At least three customers are needed to calculate RFM segments.")

# ---------- Data table and download ----------
st.markdown('<div class="section-title">Transaction Records</div>', unsafe_allow_html=True)
st.dataframe(filtered.sort_values("trans_date", ascending=False), use_container_width=True, hide_index=True)
csv_data = filtered.to_csv(index=False).encode("utf-8")
st.download_button("⬇️ Download filtered data", data=csv_data,
                   file_name="retail_transactions_filtered.csv", mime="text/csv")

st.caption("Retail Transaction Analysis • Built with Python, Pandas, Streamlit and Plotly")
