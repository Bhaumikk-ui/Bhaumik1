import streamlit as st
import pandas as pd
import numpy as np

# ---------- OPTIONAL: live prices with yfinance ----------
try:
    import yfinance as yf
    HAS_YF = True
except ImportError:
    HAS_YF = False

# ---------- BASIC CONFIG ----------
st.set_page_config(
    page_title="PMS & Wealth Management",
    page_icon="💹",
    layout="wide",
)

# ---------- HELPERS ----------
def init_portfolio():
    if "portfolio" not in st.session_state:
        st.session_state.portfolio = pd.DataFrame(
            columns=[
                "Symbol",
                "Asset Class",     # Equity / Debt / Gold / Cash / Other
                "Broker",
                "Quantity",
                "Buy Price",
                "Current Price",
                "Currency",
            ]
        )

def clean_numeric(df, cols):
    for c in cols:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    return df

def fetch_price(symbol: str) -> float | None:
    if not HAS_YF:
        return None
    try:
        ticker = yf.Ticker(symbol)
        price = ticker.history(period="1d")["Close"]
        if not price.empty:
            return float(price.iloc[-1])
    except Exception:
        return None
    return None

def portfolio_metrics(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df

    df = df.copy()
    df = clean_numeric(df, ["Quantity", "Buy Price", "Current Price"])

    df["Cost"] = df["Quantity"] * df["Buy Price"]
    df["Current Value"] = df["Quantity"] * df["Current Price"]
    df["P/L"] = df["Current Value"] - df["Cost"]
    df["P/L %"] = np.where(
        df["Cost"] != 0, (df["P/L"] / df["Cost"]) * 100, 0.0
    )
    return df

def portfolio_summary(df: pd.DataFrame) -> dict:
    if df.empty:
        return {"cost": 0, "value": 0, "pl": 0, "pl_pct": 0}

    total_cost = df["Cost"].sum()
    total_value = df["Current Value"].sum()
    total_pl = df["P/L"].sum()
    pl_pct = (total_pl / total_cost * 100) if total_cost != 0 else 0
    return {
        "cost": total_cost,
        "value": total_value,
        "pl": total_pl,
        "pl_pct": pl_pct,
    }

# ---------- INIT ----------
init_portfolio()

st.title("💹 PMS & Wealth Management Dashboard")

with st.sidebar:
    st.header("Navigation")
    page = st.radio(
        "Go to",
        ["Portfolio Dashboard", "Add / Edit Holdings", "Goals & Allocation", "About"],
    )

    st.markdown("---")
    st.subheader("Quick Demo Data")
    if st.button("Load sample portfolio"):
        st.session_state.portfolio = pd.DataFrame(
            [
                ["RELIANCE.NS", "Equity", "Zerodha", 10, 2500, 2950, "INR"],
                ["HDFCBANK.NS", "Equity", "Groww", 15, 1450, 1580, "INR"],
                ["SBIN.NS", "Equity", "ICICI Direct", 20, 650, 780, "INR"],
                ["GOLDBEES.NS", "Gold ETF", "Upstox", 5, 50, 58, "INR"],
                ["LIQUIDFUND", "Debt", "HDFC MF", 100, 10, 10.2, "INR"],
            ],
            columns=[
                "Symbol",
                "Asset Class",
                "Broker",
                "Quantity",
                "Buy Price",
                "Current Price",
                "Currency",
            ],
        )
        st.success("Sample data loaded!")

# Always work on a copy
portfolio_df = st.session_state.portfolio

# ---------- PAGE 1: DASHBOARD ----------
if page == "Portfolio Dashboard":
    st.subheader("Portfolio Overview")

    if portfolio_df.empty:
        st.info("No holdings yet. Go to **Add / Edit Holdings** to start building your portfolio.")
    else:
        metrics_df = portfolio_metrics(portfolio_df)
        summary = portfolio_summary(metrics_df)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Cost (₹)", f"{summary['cost']:,.2f}")
        c2.metric("Current Value (₹)", f"{summary['value']:,.2f}")
        c3.metric("Total P/L (₹)", f"{summary['pl']:,.2f}")
        c4.metric("Total P/L (%)", f"{summary['pl_pct']:,.2f}%")

        st.markdown("### Holdings Detail")
        st.dataframe(
            metrics_df[
                [
                    "Symbol",
                    "Asset Class",
                    "Broker",
                    "Quantity",
                    "Buy Price",
                    "Current Price",
                    "Cost",
                    "Current Value",
                    "P/L",
                    "P/L %",
                ]
            ],
            use_container_width=True,
        )

        # Allocation by asset class
        st.markdown("### Allocation by Asset Class")
        alloc = (
            metrics_df.groupby("Asset Class")["Current Value"]
            .sum()
            .reset_index()
            .sort_values("Current Value", ascending=False)
        )

        if not alloc.empty:
            import plotly.express as px

            col_chart1, col_chart2 = st.columns(2)

            with col_chart1:
                fig = px.pie(
                    alloc,
                    names="Asset Class",
                    values="Current Value",
                    hole=0.4,
                )
                fig.update_traces(textposition="inside", textinfo="percent+label")
                st.plotly_chart(fig, use_container_width=True)

            with col_chart2:
                fig2 = px.bar(
                    alloc,
                    x="Asset Class",
                    y="Current Value",
                    text="Current Value",
                )
                fig2.update_traces(texttemplate="%{text:.2s}")
                st.plotly_chart(fig2, use_container_width=True)

        # Top gainers / losers
        st.markdown("### Top Gainers / Losers")
        sorted_df = metrics_df.sort_values("P/L %", ascending=False)

        c_gain, c_loss = st.columns(2)
        with c_gain:
            st.caption("Top Gainers (by P/L %)")
            st.dataframe(sorted_df.head(5)[["Symbol", "P/L %", "P/L"]])
        with c_loss:
            st.caption("Top Losers (by P/L %)")
            st.dataframe(sorted_df.tail(5)[["Symbol", "P/L %", "P/L"]])

# ---------- PAGE 2: ADD / EDIT HOLDINGS ----------
elif page == "Add / Edit Holdings":
    st.subheader("Add New Holding")

    with st.form("add_holding_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        with c1:
            symbol = st.text_input("Symbol (e.g. RELIANCE.NS)")
            asset_class = st.selectbox(
                "Asset Class",
                ["Equity", "Debt", "Gold", "Cash", "Real Estate", "Other"],
                index=0,
            )
        with c2:
            broker = st.text_input("Broker / Platform", value="Zerodha")
            quantity = st.number_input("Quantity", min_value=0.0, step=1.0)
        with c3:
            buy_price = st.number_input("Buy Price", min_value=0.0, step=0.1)
            currency = st.text_input("Currency", value="INR")

        fetch_live = st.checkbox("Try to fetch live price (yfinance)", value=False)
        manual_current_price = st.number_input(
            "Or enter Current Price manually",
            min_value=0.0,
            step=0.1,
        )

        submitted = st.form_submit_button("Add to portfolio")

        if submitted:
            if symbol.strip() == "" or quantity <= 0 or buy_price <= 0:
                st.error("Please fill Symbol, Quantity (>0) and Buy Price (>0).")
            else:
                current_price = manual_current_price
                if fetch_live:
                    if not HAS_YF:
                        st.warning("yfinance not installed. Using manual current price.")
                    else:
                        fetched = fetch_price(symbol.strip())
                        if fetched is not None:
                            current_price = fetched
                            st.success(f"Fetched live price for {symbol}: {current_price:.2f}")
                        else:
                            st.warning("Could not fetch live price. Using manual current price.")

                new_row = pd.DataFrame(
                    [
                        [
                            symbol.strip().upper(),
                            asset_class,
                            broker.strip(),
                            quantity,
                            buy_price,
                            current_price,
                            currency.strip().upper(),
                        ]
                    ],
                    columns=st.session_state.portfolio.columns,
                )
                st.session_state.portfolio = pd.concat(
                    [st.session_state.portfolio, new_row], ignore_index=True
                )
                st.success("Holding added!")

    st.markdown("### Edit Existing Holdings")
    if st.session_state.portfolio.empty:
        st.info("No holdings yet. Add some above.")
    else:
        edited_df = st.data_editor(
            st.session_state.portfolio,
            num_rows="dynamic",
            use_container_width=True,
            key="portfolio_editor",
        )

        if st.button("Save changes"):
            # clean numerics
            edited_df = clean_numeric(edited_df, ["Quantity", "Buy Price", "Current Price"])
            st.session_state.portfolio = edited_df
            st.success("Portfolio updated!")

# ---------- PAGE 3: GOALS & ALLOCATION ----------
elif page == "Goals & Allocation":
    st.subheader("Goals & Target Asset Allocation")

    col_left, col_right = st.columns(2)

    with col_left:
        st.markdown("#### Your Goal")
        goal_amount = st.number_input("Target Corpus (₹)", min_value=0.0, step=10000.0)
        years = st.number_input("Years to goal", min_value=0.0, step=1.0)
        expected_return = st.slider("Expected annual return (%)", 0.0, 25.0, 12.0)

        if st.button("Calculate required monthly SIP"):
            if goal_amount <= 0 or years <= 0:
                st.error("Enter a positive goal amount and time period.")
            else:
                r = expected_return / 100 / 12  # monthly rate
                n = years * 12
                if r == 0:
                    sip = goal_amount / n
                else:
                    sip = goal_amount * r / ((1 + r) ** n - 1)
                st.success(f"Required monthly SIP: ₹{sip:,.2f}")

    with col_right:
        st.markdown("#### Target Allocation")
        equity_target = st.slider("Equity (%)", 0, 100, 60)
        debt_target = st.slider("Debt (%)", 0, 100, 30)
        gold_target = st.slider("Gold (%)", 0, 100, 10)

        total_target = equity_target + debt_target + gold_target
        if total_target != 100:
            st.warning(f"Current target = {total_target}%. Adjust sliders to make it 100%.")
        else:
            st.success("Target allocation = 100%")

        if not portfolio_df.empty:
            metrics_df = portfolio_metrics(portfolio_df)
            total_value = metrics_df["Current Value"].sum()

            if total_value > 0:
                alloc = (
                    metrics_df.groupby("Asset Class")["Current Value"]
                    .sum()
                    .reset_index()
                )

                # Map some common names to Equity / Debt / Gold
                def normalize_class(ac):
                    ac = str(ac).lower()
                    if "equity" in ac or "stock" in ac or "share" in ac:
                        return "Equity"
                    if "debt" in ac or "bond" in ac or "liquid" in ac:
                        return "Debt"
                    if "gold" in ac:
                        return "Gold"
                    return "Other"

                alloc["Bucket"] = alloc["Asset Class"].apply(normalize_class)
                bucket_alloc = (
                    alloc.groupby("Bucket")["Current Value"].sum().reset_index()
                )
                bucket_alloc["Current %"] = (
                    bucket_alloc["Current Value"] / total_value * 100
                )

                st.markdown("##### Current vs Target")
                st.dataframe(bucket_alloc, use_container_width=True)

                # Simple rebalancing suggestion
                target_map = {
                    "Equity": equity_target,
                    "Debt": debt_target,
                    "Gold": gold_target,
                }

                rebalance_rows = []
                for _, row in bucket_alloc.iterrows():
                    bucket = row["Bucket"]
                    current_pct = row["Current %"]
                    target_pct = target_map.get(bucket, 0)
                    diff_pct = target_pct - current_pct
                    diff_value = (diff_pct / 100) * total_value
                    rebalance_rows.append(
                        {
                            "Bucket": bucket,
                            "Current %": round(current_pct, 2),
                            "Target %": round(target_pct, 2),
                            "Difference %": round(diff_pct, 2),
                            "Buy / (Sell) Value (₹)": round(diff_value, 2),
                        }
                    )

                rebalance_df = pd.DataFrame(rebalance_rows)
                st.markdown("##### Approximate Rebalancing (₹)")
                st.dataframe(rebalance_df, use_container_width=True)
            else:
                st.info("Portfolio value is 0. Add holdings first to see allocation.")

        else:
            st.info("Add holdings to see how they compare to your target allocation.")

# ---------- PAGE 4: ABOUT ----------
elif page == "About":
    st.subheader("About this App")
    st.markdown(
        """
This is a simple **PMS & Wealth Management** dashboard built with Streamlit.

**Features:**
- Add and edit your portfolio holdings.
- See total value, profit / loss, and asset allocation.
- Visualize portfolio using charts.
- Plan goals and estimate required monthly SIP.
- Compare your current allocation vs target allocation and see rebalancing hints.

> You can extend this app further by:
> - Connecting to broker APIs
> - Adding tax calculations
> - Tracking multiple portfolios (family members)
> - Exporting reports to Excel / PDF
"""
    )
