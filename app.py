"""Streamlit entry point for the Medical Knowledge Graph Assistant.

Run locally with: streamlit run app.py
"""

from __future__ import annotations

import streamlit as st

from backend import config
from backend.dependencies import Services, build_services


st.set_page_config(
    page_title="Medical Knowledge Graph Assistant",
    page_icon="🧠",
    layout="wide",
)

st.markdown(
    """
    <style>
      .block-container {max-width: 1180px; padding-top: 2rem; padding-bottom: 3rem;}
      .hero {padding: 1.6rem 1.8rem; border-radius: 18px; margin-bottom: 1.25rem;
             background: linear-gradient(120deg, #0b4f57 0%, #176b68 55%, #203b50 100%);}
      .hero h1 {color: white; margin: 0 0 .35rem 0; font-size: 2.15rem;}
      .hero p {color: #e6f5f3; margin: 0; font-size: 1.05rem;}
      .disclaimer {padding: .85rem 1rem; border-left: 5px solid #e3a62f;
                   background: rgba(227,166,47,.12); border-radius: 7px; margin: 1rem 0;}
      .result-title {font-size: 1.25rem; font-weight: 700; margin-bottom: .15rem;}
      div[data-testid="stMetric"] {background: rgba(11,79,87,.06); padding: .8rem 1rem;
                                     border-radius: 12px;}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource(show_spinner="Loading the medical knowledge graph...")
def get_services() -> Services:
    """Load the read-only project services once for this Streamlit process."""
    return build_services()


def load_demo() -> None:
    """Put the chosen built-in example into the symptom form."""
    selected_id = st.session_state.get("demo_choice")
    case = next(
        (item for item in st.session_state.get("demo_cases", []) if item["id"] == selected_id),
        None,
    )
    if case:
        st.session_state["symptom_picker"] = [
            symptom_names.get(symptom_id, symptom_id) for symptom_id in case["symptoms"]
        ]
        st.session_state["risk_picker"] = [
            risk_names.get(risk_id, risk_id) for risk_id in case.get("risk_factors", [])
        ]


def render_result(result: dict) -> None:
    with st.container(border=True):
        left, right = st.columns([4, 1])
        with left:
            st.markdown(f'<div class="result-title">{result["rank"]}. {result["condition"]}</div>', unsafe_allow_html=True)
            st.caption(result["match_level"])
        with right:
            st.metric("Overlap score", f'{result["match_percent"]}%')

        st.write(result["explanation"])
        matched = [item["name"] for item in result.get("matched_symptoms", [])]
        st.markdown("**Matching selected symptoms:** " + (", ".join(matched) if matched else "None"))

        if result.get("rule"):
            st.info(f'**Rule {result["rule"]["id"]}:** {result["rule"]["statement"]}')

        with st.expander("See supporting facts, score details, and sources"):
            facts = result.get("supporting_facts", [])
            if facts:
                st.markdown("**Facts from the knowledge graph**")
                st.table([
                    {"Subject": fact["subject"], "Relationship": fact["predicate"], "Object": fact["object"]}
                    for fact in facts
                ])

            breakdown = result.get("score_breakdown", [])
            if breakdown:
                st.markdown("**How the overlap score is built**")
                st.table([
                    {"Part": row["label"], "Weight": f'{row["weight"]}%', "Value": f'{row["value_percent"]}%', "Details": row["detail"]}
                    for row in breakdown
                ])

            extra_symptoms = [item["name"] for item in result.get("unreported_symptoms", [])]
            if extra_symptoms:
                st.markdown("**Other symptoms listed for this condition:** " + ", ".join(extra_symptoms))
            if result.get("definition"):
                st.markdown("**About this condition**")
                st.write(result["definition"])
            if result.get("when_to_seek_care"):
                st.markdown("**When to seek care**")
                st.write(result["when_to_seek_care"])

            sources = result.get("sources", [])
            if sources:
                st.markdown("**Sources**")
                for source in sources:
                    st.markdown(f'- [{source["publisher"]}: {source["name"]}]({source["url"]})')


try:
    services = get_services()
except Exception:
    st.error("The knowledge base could not be loaded. Check that the project data files are present.")
    st.stop()

stats = services.kb.stats()
symptom_names = {item.id: item.name for item in services.kb.symptoms.values()}
risk_names = {item.id: item.name for item in services.kb.risk_factors.values()}
symptom_options = sorted(symptom_names.values(), key=str.casefold)
risk_options = sorted(risk_names.values(), key=str.casefold)
demo_cases = services.query.demo()
st.session_state["demo_cases"] = demo_cases

with st.sidebar:
    st.header("Project overview")
    st.write("A teaching prototype that stores medical facts in an RDF knowledge graph and applies transparent rules.")
    st.metric("RDF triples", f'{stats["triples"]:,}')
    st.caption(f'{stats["diseases"]} conditions · {stats["symptoms"]} symptoms · {stats["sources"]} sources')
    st.divider()
    st.markdown("**Try a prepared example**")
    st.selectbox(
        "Example case",
        options=[case["id"] for case in demo_cases],
        format_func=lambda case_id: next(case["name"] for case in demo_cases if case["id"] == case_id),
        key="demo_choice",
        label_visibility="collapsed",
    )
    st.button("Load example symptoms", on_click=load_demo, use_container_width=True)
    st.divider()
    st.caption("No name or contact details are requested. This app does not store selections in a permanent database.")

st.markdown(
    '<div class="hero"><h1>Medical Knowledge Graph Assistant</h1>'
    '<p>Explore symptom relationships and see how the system reaches each knowledge-base match.</p></div>',
    unsafe_allow_html=True,
)
st.markdown(
    f'<div class="disclaimer"><strong>{config.DISCLAIMER_TITLE}</strong><br>{config.DISCLAIMER_TEXT}</div>',
    unsafe_allow_html=True,
)

analysis_tab, graph_tab, rules_tab = st.tabs(["Symptom analysis", "Knowledge graph", "Reasoning rules"])

with analysis_tab:
    st.subheader("Select symptoms")
    st.write("Choose symptoms to compare with the project’s knowledge base. You can select up to 25.")
    with st.form("analysis_form"):
        selected_symptoms = st.multiselect(
            "Symptoms",
            options=symptom_options,
            max_selections=config.MAX_SYMPTOMS_PER_REQUEST,
            placeholder="Search and select symptoms...",
            key="symptom_picker",
        )
        selected_risks = st.multiselect(
            "Optional risk factors",
            options=risk_options,
            max_selections=config.MAX_RISK_FACTORS_PER_REQUEST,
            placeholder="Search and select risk factors...",
            key="risk_picker",
            help="Risk factors are not symptoms and do not establish a condition.",
        )
        submitted = st.form_submit_button("Analyze selected symptoms", type="primary", use_container_width=True)

    if submitted:
        if not selected_symptoms:
            st.session_state.pop("analysis_result", None)
            st.warning("Select at least one symptom to run an analysis.")
        else:
            with st.spinner("Comparing your selections with the knowledge graph and rules..."):
                st.session_state["analysis_result"] = services.engine.analyze(selected_symptoms, selected_risks)

    analysis = st.session_state.get("analysis_result")
    if analysis:
        st.divider()
        st.subheader("Analysis results")
        st.info(analysis["summary_text"])

        for alert in analysis.get("safety_alerts", []):
            message = f'**{alert["name"]}** — {alert["message"]}'
            if alert["level"] == "emergency":
                st.error(message)
            else:
                st.warning(message)

        if analysis.get("emergency_symptoms"):
            st.error(config.EMERGENCY_TEXT)

        metrics = st.columns(3)
        metrics[0].metric("Symptoms selected", analysis["match_summary"]["reported_symptom_count"])
        metrics[1].metric("Conditions matched", analysis["match_summary"]["conditions_matched"])
        metrics[2].metric("Rules applied", analysis["match_summary"]["rules_fired"])

        if analysis.get("results"):
            for result in analysis["results"]:
                render_result(result)
        else:
            st.info("No condition matched two or more selected symptoms in this knowledge base.")

        if analysis.get("weak_matches"):
            with st.expander(f'Single-symptom overlaps ({len(analysis["weak_matches"])})'):
                st.caption("These are weak overlaps and are shown for learning only.")
                for result in analysis["weak_matches"]:
                    st.write(f'**{result["condition"]}** — {result["match_percent"]}% overlap')

        st.caption(config.SYMPTOM_CAUSE_TEXT + " " + config.SEEK_CARE_TEXT)

with graph_tab:
    st.subheader("Explore condition facts")
    diseases = sorted(services.kb.diseases.values(), key=lambda item: item.name.casefold())
    chosen_name = st.selectbox("Condition", options=[item.name for item in diseases])
    chosen_disease = next(item for item in diseases if item.name == chosen_name)
    detail = services.kb.disease_detail(chosen_disease.id)
    st.write(detail["definition"])
    st.markdown("**Symptoms in the graph:** " + ", ".join(item["name"] for item in detail["symptoms"]))
    if detail["risk_factors"]:
        st.markdown("**Related risk factors:** " + ", ".join(item["name"] for item in detail["risk_factors"]))
    st.markdown("**Knowledge graph triples**")
    st.table([
        {"Subject": triple["subject"], "Relationship": triple["predicate"], "Object": triple["object"]}
        for triple in detail["triples"]
    ])
    st.markdown("**Sources**")
    for source in detail["sources"]:
        st.markdown(f'- [{source["publisher"]}: {source["name"]}]({source["url"]})')

with rules_tab:
    st.subheader("Transparent IF / THEN rules")
    st.write("Rules recognize symptom patterns in the knowledge base. They do not confirm a diagnosis.")
    for rule in services.query.rules_list():
        with st.expander(f'{rule["id"]} · {rule["name"]}'):
            st.write(rule["statement"])
            st.caption(rule["rationale"])
    st.subheader("Safety rules")
    for rule in services.query.safety_rules():
        with st.expander(f'{rule["id"]} · {rule["name"]} · {rule["level"].title()}'):
            st.write(rule["message"])
            st.caption(rule["rationale"])

st.divider()
st.caption("Educational prototype only. It is not a medical device and has not been clinically validated.")
