import streamlit as st
import time

if "page" not in st.session_state:
    st.session_state.page = 1

st.title(f"Page {st.session_state.page}")

for i in range(50):
    st.write(f"Line {i}")

if st.button("Next Page"):
    st.session_state.page += 1
    st.rerun()

st.components.v1.html(
    f"""
    <script>
    const scrollUp = () => {{
        var parent = window.parent;
        var stApp = parent.document.querySelector('.stApp');
        if (stApp) stApp.scrollTo(0, 0);
        var mainContainer = parent.document.querySelector('.stMainBlockContainer');
        if (mainContainer) mainContainer.scrollIntoView();
        parent.scrollTo(0,0);
        console.log('Scroll script run for page {st.session_state.page}');
    }};
    scrollUp();
    setTimeout(scrollUp, 100);
    setTimeout(scrollUp, 500);
    </script>
    """,
    height=0
)
