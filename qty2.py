# qty2.py
import streamlit as st
import pandas as pd
import os

def run_qty2():
    """
    Quantity-Based Offer Validation Tool
    """

    st.header("🧾 QTY2 – Universal Offer Validation Tool")

    # ===============================
    # VARIABLES
    # ===============================
    if "b1_rules" not in st.session_state:
        st.session_state.b1_rules = []
    if "b2_rules" not in st.session_state:
        st.session_state.b2_rules = []
    if "b34_rules" not in st.session_state:
        st.session_state.b34_rules = []
    if "b5_rules" not in st.session_state:
        st.session_state.b5_rules = []

    GC_LIST = ["MB", "MT", "WB", "WT"]

    # ===============================
    # HELPERS
    # ===============================
    def add_rule_ui(rules_list, slab_name):
        st.markdown(f"**{slab_name} Rules**")
        col1, col2 = st.columns([1, 3])
        with col1:
            disc = st.number_input(
                f"{slab_name} Discount %",
                min_value=0.0,
                max_value=100.0,
                value=0.0,
                key=f"{slab_name}_disc"
            )
        with col2:
            selected_gc = st.multiselect(
                f"Select GC for {slab_name}",
                GC_LIST,
                key=f"{slab_name}_gc"
            )

        if st.button(f"Add Rule for {slab_name}", key=f"{slab_name}_add"):
            if selected_gc and disc > 0:
                rules_list.append({"disc": disc, "gc": set(selected_gc)})
                st.success(f"Rule Added: {disc}% → {', '.join(selected_gc)}")
            else:
                st.warning("Select at least one GC and discount > 0")

    def run_qty_offer(df):
        # ---------- Line Level ----------
        df["New_MRP_Line"] = df["MRp"] * df["Qty"]
        df["Actual_Discount_Line"] = df["New_MRP_Line"] - df["RealisedValue"]

        # ---------- Bill Level ----------
        bill = df.groupby("Bill no.").agg(
            Positive_Qty=("Qty", lambda x: x[x > 0].sum()),
            Return_Qty=("Qty", lambda x: abs(x[x < 0].sum())),
            Min_MRP=("MRp", lambda x: x[x > 0].min()),
            Actual_Discount=("Actual_Discount_Line", "sum"),
            GC_List=("GC", lambda x: list(set(x)))
        ).reset_index()

        bill["Net_Qty"] = (bill["Positive_Qty"] - bill["Return_Qty"]).clip(lower=0)
        bill["New_MRP"] = bill["Min_MRP"] * bill["Net_Qty"]

        # ---------- Offer Logic ----------
        def get_offer(row):
            net_qty = row["Net_Qty"]
            bill_gc = set(row["GC_List"])
            min_mrp = row["Min_MRP"]

            if net_qty <= 0 or pd.isna(min_mrp):
                return pd.Series([0, 0])

            # Special case for WB/WT
            if net_qty in (3, 4) and bill_gc.issubset({"WB", "WT"}):
                expected = min_mrp * net_qty * 0.50
                return pd.Series([expected, 50])

            # Select rules based on quantity
            if net_qty == 1:
                rules = st.session_state.b1_rules
            elif net_qty == 2:
                rules = st.session_state.b2_rules
            elif net_qty in (3, 4):
                rules = st.session_state.b34_rules
            else:
                rules = st.session_state.b5_rules

            for rule in rules:
                if bill_gc & rule["gc"]:
                    expected = min_mrp * net_qty * (rule["disc"] / 100)
                    return pd.Series([expected, rule["disc"]])

            return pd.Series([0, 0])

        bill[["Expected_Discount", "Expected_Disc_Pct"]] = bill.apply(get_offer, axis=1)
        bill["Disc_%_Given_By_Retailer"] = (
            bill["Actual_Discount"] / bill["New_MRP"]
        ).replace([float("inf"), -float("inf")], 0).fillna(0) * 100
        bill["STATUS"] = bill.apply(
            lambda x: "OK" if abs(x["Actual_Discount"] - x["Expected_Discount"]) <= 5 else "NOT OK",
            axis=1
        )

        # Merge back to line level
        return df.merge(
            bill[
                [
                    "Bill no.",
                    "Net_Qty",
                    "New_MRP",
                    "Expected_Discount",
                    "Expected_Disc_Pct",
                    "Disc_%_Given_By_Retailer",
                    "STATUS",
                ]
            ],
            on="Bill no.",
            how="left",
        )

    # ===============================
    # STREAMLIT UI
    # ===============================
    uploaded_file = st.file_uploader("Upload Excel File", type=["xlsx"], key="qty2_file")

    # ---------- RULES ----------
    st.header("Set Discount Rules")
    add_rule_ui(st.session_state.b1_rules, "B1 (Qty=1)")
    add_rule_ui(st.session_state.b2_rules, "B2 (Qty=2)")
    add_rule_ui(st.session_state.b34_rules, "B3/B4 (Qty=3–4)")
    add_rule_ui(st.session_state.b5_rules, "B5+ (Qty≥5)")

    # ---------- RUN VALIDATION ----------
    if st.button("Run Validation", key="qty2_run"):
        if uploaded_file is None:
            st.error("Upload Excel file first")
        else:
            df = pd.read_excel(uploaded_file)
            for col in ["Qty", "MRp", "RealisedValue"]:
                df[col] = pd.to_numeric(df[col], errors="coerce")

            result_df = run_qty_offer(df)

            st.success("Validation Completed ✅")
            st.dataframe(result_df, use_container_width=True)

            # ---------- DOWNLOAD RESULT ----------
            out_path = os.path.join(os.getcwd(), "FINAL_QTY_OFFER_RESULT.xlsx")
            result_df.to_excel(out_path, index=False)
            with open(out_path, "rb") as f:
                st.download_button(
                    "Download Result Excel",
                    data=f,
                    file_name="FINAL_QTY_OFFER_RESULT.xlsx"
                )
