"""
M-Pesa Wrapped: drop a statement, get your Wrapped.

Run it:
    pip install -r requirements.txt
    streamlit run app.py

Keep app.py, mpesa_wrapped.py and wrapped_template.html in the same folder.
"""

import streamlit as st
import streamlit.components.v1 as components

import mpesa_wrapped as mw

st.set_page_config(page_title="M-Pesa Wrapped", layout="centered")

st.markdown(
    """
    <style>
      .block-container { max-width: 720px; padding-top: 2.5rem; }
      h1 { letter-spacing: -0.03em; }
      .lede { font-size: 1.1rem; opacity: .8; margin-top: -0.6rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("M-Pesa Wrapped")
st.markdown('<p class="lede">Drop your M-Pesa statement and see your year in spending, '
            'Spotify Wrapped style.</p>', unsafe_allow_html=True)


# ---------------------------------------------------------------- upload ---
# No "Generate" button: as soon as there's a statement (and its password, if it
# has one), we read it and the Wrapped opens full screen.
if "statement" not in st.session_state:
    pdf = st.file_uploader("Drop your M-Pesa statement (PDF)", type="pdf")
    password = st.text_input(
        "Statement password",
        type="password",
        help="Safaricom sends it by SMS together with the statement. It's usually your ID number.",
        placeholder="Type it, then press Enter",
    )

    st.caption("Your statement is read in memory to build your Wrapped and isn't saved.")

    with st.expander("How do I get my statement?"):
        st.markdown(
            "1. In the **M-Pesa app**, go to your statements and request a **full statement** "
            "for the year, or dial **\\*334#** and look under My Account.\n"
            "2. Safaricom emails you the PDF and sends the password by SMS.\n"
            "3. Download the PDF from the email and drop it above."
        )

    if pdf is not None:
        with st.spinner("Reading your statement..."):
            try:
                df, header = mw.read_statement(pdf.getvalue(), password or None)
            except mw.WrappedError as e:
                if not password and "password-protected" in str(e):
                    st.info("Got it. Now type the statement password and press Enter.")
                else:
                    st.error(str(e))
                st.stop()
            except Exception:
                st.error("Couldn't read that PDF. Make sure it's the full M-Pesa statement Safaricom emailed you.")
                st.stop()
        st.session_state.statement = (df, header)
        st.session_state.autoplay = True  # open full screen the first time only
        st.rerun()


# ---------------------------------------------------------------- result ---
else:
    df, header = st.session_state.statement
    year_counts = df["time"].dt.year.value_counts()
    years = sorted((int(y) for y in year_counts.index), reverse=True)
    default_year = int(year_counts.idxmax())

    c1, c2 = st.columns(2)
    year = c1.selectbox("Year", years, index=years.index(default_year))
    hide = c2.toggle("Hide people's names", help="Shows the people you sent money to as initials. "
                                                 "Turn on before you share.")

    try:
        stats, tagged = mw.build_stats(df, header, year, hide)
    except mw.WrappedError as e:
        st.error(str(e))
        st.stop()

    # full screen straight after upload; not again when the year or names setting changes
    autoplay = st.session_state.pop("autoplay", False)
    html = mw.build_html({**stats, "autoplay": autoplay})
    components.html(html, height=820)
    st.caption("Tap the right side to go forward, the left side to go back, and hold to pause. "
               "Use the Full screen button on the story to watch it again.")

    st.download_button(
        "Download my Wrapped",
        data=mw.build_html(stats),
        file_name=f"mpesa_wrapped_{year}.html",
        mime="text/html",
        type="primary",
    )

    with st.expander("Check the categories"):
        cats = (tagged[tagged["category"] != ""]
                .groupby("category")["withdrawn"].agg(["sum", "count"])
                .sort_values("sum", ascending=False)
                .rename(columns={"sum": "KSh", "count": "Payments"}))
        cats["KSh"] = cats["KSh"].round().astype(int)
        st.dataframe(cats)

        other = tagged[tagged["category"] == "Other payments"]["party"].value_counts().head(15)
        if len(other):
            st.markdown("**Most frequent payments without a category.** Add these to `MERCHANTS` "
                        "in `mpesa_wrapped.py` to sort them properly.")
            st.dataframe(other.rename("Payments"))

        st.download_button(
            "Download all transactions (CSV)",
            data=tagged.to_csv(index=False),
            file_name=f"mpesa_transactions_{year}.csv",
            mime="text/csv",
        )

    if st.button("Use a different statement"):
        del st.session_state["statement"]
        st.rerun()
