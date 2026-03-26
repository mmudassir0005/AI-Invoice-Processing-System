import os

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(page_title="Invoice Processing System", layout="wide")
st.title("AI Invoice Processing System")
st.caption("Upload invoice image -> extract vendor, amount, date -> store in MongoDB")

uploaded_file = st.file_uploader("Upload Invoice Image", type=["png", "jpg", "jpeg"])

if st.button("Process Invoice", type="primary"):
    if not uploaded_file:
        st.warning("Please upload an invoice image first.")
    else:
        with st.spinner("Processing..."):
            files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
            response = requests.post(f"{API_URL}/extract", files=files, timeout=120)

        if response.ok:
            data = response.json().get("invoice", {})
            st.success("Invoice processed and saved.")
            st.write("### Extracted Data")
            st.json(
                {
                    "vendor_name": data.get("vendor_name"),
                    "amount": data.get("amount"),
                    "date": data.get("date"),
                    "source_filename": data.get("source_filename"),
                }
            )
        else:
            st.error(f"Failed: {response.text}")

st.write("---")
st.write("### Recent Invoices")

if st.button("Refresh Invoices"):
    try:
        list_response = requests.get(f"{API_URL}/invoices?limit=20", timeout=30)
        list_response.raise_for_status()
        invoices = list_response.json()
        if not invoices:
            st.info("No invoices found yet.")
        else:
            st.dataframe(invoices, use_container_width=True)
    except Exception as exc:
        st.error(f"Could not load invoices: {exc}")
