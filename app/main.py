from pathlib import Path

import duckdb
import streamlit as st


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
PAGES = ("Scan", "Store", "Causes", "Next step", "Scorecard")


def run_app(
    world_path: Path = FIXTURES / "world_fixture.duckdb",
    run_path: Path = FIXTURES / "run_canned.jsonl",
) -> None:
    st.set_page_config(page_title="Blue Ocean")
    st.warning("SYNTHETIC")
    page = st.sidebar.radio("Page", PAGES)
    st.sidebar.subheader("Trace")
    try:
        st.sidebar.code(run_path.read_text(encoding="utf-8"), language="json")
    except FileNotFoundError:
        st.sidebar.info("The canned run log is unavailable.")
    st.title(page)
    if page == "Scan":
        if not world_path.is_file():
            st.info("The fixture world is unavailable.")
            return
        with duckdb.connect(str(world_path), read_only=True) as connection:
            stores = connection.execute(
                'SELECT name AS "Store", area_type AS "Area type" '
                "FROM syn_stores ORDER BY store_id"
            ).df()
        st.dataframe(stores, hide_index=True)


if __name__ == "__main__":
    run_app()
