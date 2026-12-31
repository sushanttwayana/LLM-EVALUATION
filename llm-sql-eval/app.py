"""
app.py - ask questions about IPL 2021-2024 in plain English.

  question -> gpt-oss-120b writes SQL -> SQL runs read-only -> show the answer and the SQL

It uses the same prompt, schema and SQL runner as the evaluation (main.py).
If the SQL fails, the model gets one more try.

Run:  streamlit run app.py
"""
import streamlit as st

from bedrock_models import CATALOG, SpendLimitReached, ask, make_client
from main import SCHEMA_PATH, build_messages, clean_sql, open_db, run_sql

MODEL_ID = "openai.gpt-oss-120b"  # chosen in requirement-gathering/model_selection.md
MAX_ROWS = 1000
MAX_TRIES = 2  # first answer + one retry
EXAMPLES = [
    "Who scored the most runs in 2024?",
    "Which team won the most matches in 2023?",
    "How many sixes were hit in each season?",
]


@st.cache_resource
def get_client():
    return make_client(MODEL_ID)


def answer(question):
    """Returns dict(df, sql, error, cost, tries). df is None when no query worked."""
    messages = build_messages(SCHEMA_PATH.read_text(encoding="utf-8").strip(), question)
    out = dict(df=None, sql="", error="", cost=0.0, tries=0)
    conn = open_db()
    try:
        for _ in range(MAX_TRIES):
            reply = ask(get_client(), MODEL_ID, messages)
            out["tries"] += 1
            out["cost"] += reply["cost_usd"]
            out["sql"] = clean_sql(reply["text"])
            if reply["finish_reason"] == "length":
                out["error"] = "the answer was cut off before the query was complete"
            elif not out["sql"]:
                out["error"] = "no SQL query was returned"
            else:
                # One extra row tells us whether the result was longer than MAX_ROWS.
                out["df"], out["error"] = run_sql(conn, out["sql"], max_rows=MAX_ROWS + 1)
                if out["df"] is not None:
                    break
                if "interrupted" in out["error"]:
                    out["error"] = "the query was too slow and was stopped"
            messages += [
                {"role": "assistant", "content": reply["text"] or "(empty)"},
                {"role": "user", "content": f"That did not work: {out['error']}\n"
                                            "Return one corrected SQLite query only."},
            ]
    finally:
        conn.close()
    return out


def unique_columns(names):
    """Streamlit cannot show two columns with the same name, so number the repeats."""
    result = []
    for name in map(str, names):
        new, n = name, 2
        while new in result:
            new, n = f"{name} ({n})", n + 1
        result.append(new)
    return result


def show(question, out):
    st.subheader("Answer")
    st.text(question)
    df = out["df"]
    if df is None:
        st.error("I could not get an answer. Try asking in a different way.")
        st.text(f"Reason: {out['error']}")
    elif df.empty or df.isna().all(axis=None):
        st.warning("The query ran but found nothing. Check the names and the season, "
                   "and look at the SQL below.")
    else:
        if len(df) > MAX_ROWS:
            df = df.head(MAX_ROWS)
            st.caption(f"Showing the first {MAX_ROWS} rows.")
        if df.shape == (1, 1):
            st.metric(str(df.columns[0]), str(df.iat[0, 0]))
        else:
            st.dataframe(df.set_axis(unique_columns(df.columns), axis=1), hide_index=True)

    if out["sql"]:
        st.subheader("SQL used")
        st.code(out["sql"], language="sql")
    retried = ", needed a second try" if out["tries"] > 1 else ""
    st.caption(f"{CATALOG[MODEL_ID][0]}, estimated cost {out['cost']:.5f} USD{retried}")
    st.caption("AI wrote this query and it can be wrong. Check the SQL before relying on the answer.")


def main():
    st.set_page_config(page_title="Ask the IPL data")
    st.title("Ask the IPL data")
    st.write("Ask about IPL matches from **2021 to 2024**. Player names are stored like "
             "*V Kohli* or *RG Sharma*.")

    with st.expander("Example questions"):
        for example in EXAMPLES:
            st.markdown(f"- {example}")

    with st.form("ask"):
        question = st.text_input("Your question", max_chars=500, placeholder=EXAMPLES[0]).strip()
        submitted = st.form_submit_button("Ask")

    if submitted:
        st.session_state.pop("last", None)
        if not question:
            st.warning("Type a question first.")
        else:
            try:
                with st.spinner("Writing and running the query..."):
                    st.session_state["last"] = (question, answer(question))
            except SpendLimitReached as e:
                st.error("The monthly spending limit is reached, so the question could not be answered.")
                st.text(str(e))
            except Exception as e:
                # Details go to the terminal, not to the page.
                print(f"Question failed: {type(e).__name__}: {e}")
                st.error("Something went wrong. Check the terminal for details.")

    if "last" in st.session_state:
        show(*st.session_state["last"])


if __name__ == "__main__":
    main()
