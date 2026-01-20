# main.py
import streamlit as st
from qty1 import run_qty1
from qty2 import run_qty2

st.set_page_config(page_title="Main Offer Validation Dashboard", layout="wide")
st.title("📊 Main Offer Validation Dashboard")

option = st.radio("Select Tool", ["QT1 Offer Validation", "QTY2 Offer Validation"])

if option == "QT1 Offer Validation":
    run_qty1()
else:
    run_qty2()
