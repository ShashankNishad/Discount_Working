# qty1.py
import streamlit as st
import pandas as pd

def run_qty1():
    # -------------------------------
    # PAGE CONFIG
    # -------------------------------
    st.set_page_config("Offer Validation Tool", layout="wide")
    st.title("🧾 Offer Validation Tool – Audit Friendly")

    # -------------------------------
    # SESSION STATE
    # -------------------------------
    if "rules" not in st.session_state:
        st.session_state.rules = []

    # -------------------------------
    # FILE UPLOAD
    # -------------------------------
    st.header("📂 Upload Billing Excel")
    file = st.file_uploader("Upload Excel File", type=["xlsx"], key="qt1_file")

    # -------------------------------
    # ADD RULE
    # -------------------------------
    st.header("➕ Add Offer Rule")
    c1, c2, c3 = st.columns(3)

    with c1:
        buy_val = st.number_input("Buy ≥ Value", min_value=0, step=500, key="qt1_buy")
    with c2:
        disc_val = st.number_input("Max Discount Allowed", min_value=0, step=100, key="qt1_disc")
    with c3:
        gc_vals = st.multiselect("Applicable GC", ["WT", "WB", "MT", "MB"], key="qt1_gc")

    if st.button("✅ Add Rule", key="qt1_add_rule"):
        st.session_state.rules.append({
            "Buy": buy_val,
            "Disc": disc_val,
            "GC": gc_vals
        })
        st.success("Rule Added")

    # -------------------------------
    # SHOW RULES
    # -------------------------------
    st.header("📜 Active Rules")
    for i, r in enumerate(st.session_state.rules):
        a, b, c, d = st.columns([2, 2, 3, 1])
        a.write(f"Buy ≥ {r['Buy']}")
        b.write(f"Max Disc {r['Disc']}")
        c.write(", ".join(r["GC"]) if r["GC"] else "ALL GC")
        if d.button("❌", key=f"qt1_del_{i}"):
            st.session_state.rules.pop(i)
            st.experimental_rerun()

    # -------------------------------
    # PROCESS DATA
    # -------------------------------
    if file and st.session_state.rules:
        df = pd.read_excel(file)

        # Ignore Promo Brick
        df.loc[df["Brick"].astype(str).str.upper() == "PROMO", ["Qty", "RealisedValue"]] = 0

        # Numeric safety
        for col in ["Qty", "MRp", "RealisedValue"]:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

        df["New MRP"] = df["Qty"] * df["MRp"]
        df["Discount_Given"] = df["New MRP"] - df["RealisedValue"]

        # -------------------------------
        # BILL LEVEL SUMMARY
        # -------------------------------
        bill = df.groupby("Bill no.").agg(
            Net_Qty=("Qty", "sum"),
            Total_Realised=("RealisedValue", "sum"),
            Discount_Given=("Discount_Given", "sum"),
            GC_List=("GC", lambda x: list(set(x)))
        ).reset_index()

        # -------------------------------
        # EXPECTED DISCOUNT FUNCTION
        # -------------------------------
        def expected_discount(total, gc_list):
            applicable = [
                r for r in st.session_state.rules
                if total >= r["Buy"] and (not r["GC"] or any(gc in gc_list for gc in r["GC"]))
            ]
            if not applicable:
                return 0
            return max(applicable, key=lambda x: x["Buy"])["Disc"]

        bill["Expected_Discount"] = bill.apply(
            lambda x: expected_discount(x["Total_Realised"], x["GC_List"]),
            axis=1
        )

        # -------------------------------
        # STATUS + REMARK FUNCTION
        # -------------------------------
        def get_status_and_remark(row):
            diff = row["Discount_Given"] - row["Expected_Discount"]
            if -5 <= diff <= 10:
                status = "OK"
            elif diff > 10:
                status = "EXTRA DISCOUNT"
            else:
                status = "OK"

            remark = (
                f"Net Qty {int(row['Net_Qty'])}, "
                f"Total ₹{int(row['Total_Realised'])}, "
                f"Discount ₹{int(row['Discount_Given'])} given "
                f"(Allowed ₹{int(row['Expected_Discount'])}), "
                f"Difference ₹{int(diff)}"
            )
            return pd.Series([status, remark])

        bill[["STATUS", "REMARK"]] = bill.apply(get_status_and_remark, axis=1)

        # -------------------------------
        # MERGE BACK WITH ORIGINAL DATA
        # -------------------------------
        final_df = df.merge(bill, on="Bill no.", how="left")

        # -------------------------------
        # OUTPUT
        # -------------------------------
        st.header("📊 Final Validation Report (Full Data)")
        st.dataframe(final_df, use_container_width=True)

        output_file = "offer_validation_full_report.xlsx"
        final_df.to_excel(output_file, index=False)

        with open(output_file, "rb") as f:
            st.download_button(
                "⬇️ Download Full Excel Report",
                f,
                file_name=output_file
            )
