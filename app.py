"""Full Streamlit interface for the Medical Knowledge Graph Assistant.

Run locally with ``streamlit run app.py``. This interface reuses the same RDF
knowledge base and reasoning services as the FastAPI application.
"""

from __future__ import annotations

import json
from typing import Any

import streamlit as st

from backend import config
from backend.dependencies import Services, build_services


st.set_page_config(
    page_title="Medical Knowledge Graph Assistant",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .block-container {max-width: 1500px; padding-top: 1.5rem; padding-bottom: 3rem;}
      .hero {padding: 1.55rem 1.8rem; border-radius: 18px; margin-bottom: 1rem;
             background: linear-gradient(120deg, #0b4f57 0%, #176b68 55%, #203b50 100%);}
      .hero h1 {color: white; margin: 0 0 .35rem 0; font-size: 2.15rem;}
      .hero p {color: #e6f5f3; margin: 0; font-size: 1.05rem;}
      .disclaimer {padding: .85rem 1rem; border-left: 5px solid #e3a62f;
                   background: rgba(227,166,47,.12); border-radius: 7px; margin: .8rem 0 1.1rem;}
      .result-title {font-size: 1.22rem; font-weight: 700; margin-bottom: .15rem;}
      div[data-testid="stMetric"] {background: rgba(11,79,87,.06); padding: .8rem 1rem;
                                     border-radius: 12px;}
      .small-note {color: #526b74; font-size: .92rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource(show_spinner="Loading the medical knowledge graph...")
def get_services() -> Services:
    """Cache the read-only knowledge base and services for the Streamlit process."""
    return build_services()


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
sources = services.query.sources()
rules = services.query.rules_list()
safety_rules = services.query.safety_rules()


def _load_demo(case_id: str) -> None:
    case = next((item for item in demo_cases if item["id"] == case_id), None)
    if case:
        st.session_state["symptom_picker"] = [symptom_names.get(value, value) for value in case["symptoms"]]
        st.session_state["risk_picker"] = [risk_names.get(value, value) for value in case.get("risk_factors", [])]
        st.session_state["analysis_result"] = None


def _load_question() -> None:
    st.session_state["nlq_question"] = st.session_state.get("nlq_suggestion", "")


def _triples_table(triples: list[dict[str, Any]], limit: int = 100) -> None:
    if not triples:
        st.caption("No relationship triples to show for this selection.")
        return
    st.dataframe(
        [
            {"Subject": row.get("subject", ""), "Relationship": row.get("predicate", ""), "Object": row.get("object", "")}
            for row in triples[:limit]
        ],
        hide_index=True,
        use_container_width=True,
    )
    if len(triples) > limit:
        st.caption(f"Showing {limit} of {len(triples)} triples.")


def _source_links(source_items: list[dict[str, Any]]) -> None:
    if not source_items:
        st.caption("No source is recorded for this item.")
        return
    for source in source_items:
        st.markdown(
            f'- [{source.get("publisher", "Source")}: {source.get("name", "Open source")}]'
            f'({source.get("url", "")})  '
            f'\n  {source.get("supports", "")} · Accessed {source.get("accessed", "date not recorded")}'
        )


def _render_result(result: dict[str, Any]) -> None:
    with st.container(border=True):
        title_col, score_col = st.columns([4, 1])
        with title_col:
            st.markdown(f'<div class="result-title">{result["rank"]}. {result["condition"]}</div>', unsafe_allow_html=True)
            st.caption(result["match_level"])
        with score_col:
            st.metric("Overlap score", f'{result["match_percent"]}%')

        st.write(result["explanation"])
        matched = [item["name"] for item in result.get("matched_symptoms", [])]
        st.markdown("**Matching selected symptoms:** " + (", ".join(matched) if matched else "None"))
        if result.get("rule"):
            st.info(f'**Rule {result["rule"]["id"]}:** {result["rule"]["statement"]}')

        with st.expander("Supporting facts, score details, care information, and sources"):
            st.markdown("**Facts from the knowledge graph**")
            _triples_table(result.get("supporting_facts", []))

            breakdown = result.get("score_breakdown", [])
            if breakdown:
                st.markdown("**Score breakdown**")
                st.dataframe(
                    [
                        {"Part": row["label"], "Weight": f'{row["weight"]}%',
                         "Value": f'{row["value_percent"]}%', "Details": row["detail"]}
                        for row in breakdown
                    ],
                    hide_index=True,
                    use_container_width=True,
                )

            unreported = [item["name"] for item in result.get("unreported_symptoms", [])]
            if unreported:
                st.markdown("**Other symptoms recorded for this condition:** " + ", ".join(unreported))
            for heading, key in (("About this condition", "definition"), ("Additional note", "note"), ("When to seek care", "when_to_seek_care")):
                if result.get(key):
                    st.markdown(f"**{heading}**")
                    st.write(result[key])
            consultations = result.get("consultations", [])
            if consultations:
                st.markdown("**Usual consultation route**")
                for route in consultations:
                    st.write(f'• {route["name"]}: {route.get("note", "")}'.rstrip())
            if result.get("sources"):
                st.markdown("**Sources**")
                _source_links(result["sources"])


def _safe_json(value: Any) -> str:
    """Serialize authored graph data safely for the local Cytoscape view."""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _cytoscape_html(graph: dict[str, Any], detail_by_id: dict[str, dict[str, Any]], initial_focus: str | None) -> str | None:
    library = config.FRONTEND_DIR / "vendor" / "cytoscape.min.js"
    if not library.exists():
        return None
    cy_source = library.read_text(encoding="utf-8")
    payload = _safe_json({"graph": graph, "details": detail_by_id, "focus": initial_focus})
    template = r'''<!doctype html>
<html><head><meta charset="utf-8"><style>
*{box-sizing:border-box}body{margin:0;font:14px Arial,sans-serif;color:#304b53;background:#fff}
.toolbar{height:44px;display:flex;align-items:center;justify-content:space-between;gap:8px;padding:4px 8px}
.toolbar button{border:1px solid #bfd4d5;background:#fff;color:#174f56;border-radius:8px;padding:7px 12px;cursor:pointer;font-weight:600}
.scope{color:#526b74;font-size:12px}.layout{height:650px;display:grid;grid-template-columns:minmax(0,1fr) 250px;border:1px solid #d7e5e4;border-radius:14px;overflow:hidden}
#cy{min-width:0;height:650px;background-color:#fbfdfd;background-image:radial-gradient(#dbe8e8 1px,transparent 1px);background-size:18px 18px}
.detail{overflow:auto;padding:16px;border-left:1px solid #d7e5e4}.detail h3{font-size:17px;margin:3px 0 8px;color:#164e55}.detail h4{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:#60777d;margin:18px 0 6px}.detail p{line-height:1.5;margin:6px 0}.detail ul{padding-left:18px;margin:6px 0}.detail li{margin:5px 0;line-height:1.35}.kind{font-size:11px;text-transform:uppercase;color:#087d7f;font-weight:700;letter-spacing:.08em}.legend{display:flex;gap:16px;flex-wrap:wrap;padding:10px 4px;color:#506970;font-size:12px}.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:5px}.disease{background:#087d7f}.symptom{background:#f7a640}.risk{background:#7953b5}.specialist{background:#2b7eb7}
@media(max-width:700px){.layout{grid-template-columns:1fr;height:690px}#cy{height:500px}.detail{display:none}}
</style><script>__CYTOSCAPE__</script></head>
<body><div class="toolbar"><span class="scope" id="scope"></span><span><button id="fit">Fit</button> <button id="reset">Reset</button></span></div>
<div class="layout"><div id="cy" role="application" aria-label="Interactive medical knowledge graph"></div><aside class="detail" id="detail"><p>Select a node to see its details. Double-click a node to centre the graph on it.</p></aside></div>
<div class="legend"><span><i class="dot disease"></i>Condition</span><span><i class="dot symptom"></i>Symptom</span><span><i class="dot risk"></i>Risk factor</span><span><i class="dot specialist"></i>Specialist</span></div>
<script>
const payload=__PAYLOAD__;
const esc=(v)=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]));
const details=payload.details||{};
function listSection(label,items){if(!items||!items.length)return "";return `<h4>${esc(label)} (${items.length})</h4><ul>${items.map(x=>`<li>${esc(typeof x==="string"?x:(x.name||x.label||""))}</li>`).join("")}</ul>`}
function showDetails(id){const d=details[id];const panel=document.getElementById("detail");if(!d){panel.innerHTML="<p>Details are available in the entity list.</p>";return}
 let html=`<span class="kind">${esc(d.type||"entity")}</span><h3>${esc(d.name)}</h3><p>${esc(d.definition||d.supports||"")}</p>`;
 html+=listSection("Symptoms",d.symptoms)+listSection("Risk factors",d.risk_factors)+listSection("Usual consultation route",d.consultations)+listSection("Related conditions",d.diseases);
 if(d.url)html+=`<h4>Source</h4><p><a href="${esc(d.url)}" target="_blank" rel="noopener">${esc(d.publisher||"")} · Open source ↗</a></p>`;
 if(d.sources&&d.sources.length)html+=`<h4>Sources (${d.sources.length})</h4><ul>${d.sources.map(s=>`<li><a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.publisher)} · ${esc(s.name)} ↗</a></li>`).join("")}</ul>`;
 if(d.triples&&d.triples.length)html+=`<h4>Relationships (${d.triples.length})</h4><ul>${d.triples.slice(0,14).map(t=>`<li>${esc(t.subject)} → ${esc(t.predicate)} → ${esc(t.object)}</li>`).join("")}</ul>`;
 panel.innerHTML=html;
}
document.getElementById("scope").textContent=`${payload.graph.nodes.length} nodes · ${payload.graph.edges.length} edges · click a node for details`;
const cy=cytoscape({container:document.getElementById("cy"),elements:[...payload.graph.nodes,...payload.graph.edges],style:[
 {selector:"node",style:{"label":"data(label)","font-size":10,"text-wrap":"wrap","text-max-width":100,"text-valign":"bottom","text-margin-y":5,"color":"#28464d","background-color":"#087d7f","width":34,"height":34,"border-width":2,"border-color":"#fff"}},
 {selector:"node.disease",style:{"background-color":"#087d7f","width":48,"height":48,"font-weight":700,"font-size":11}},
 {selector:"node.symptom",style:{"background-color":"#fff7e9","border-color":"#b96300","color":"#3b4c50","shape":"ellipse"}},
 {selector:"node.riskFactor",style:{"background-color":"#f3edff","border-color":"#7652b5","color":"#3b4c50","shape":"ellipse"}},
 {selector:"node.specialist",style:{"background-color":"#e9f4ff","border-color":"#2873aa","color":"#3b4c50","shape":"round-rectangle"}},
 {selector:"node.focus",style:{"border-width":5,"border-color":"#e47a16","width":58,"height":58}},
 {selector:"edge",style:{"width":1,"line-color":"#b8cbca","target-arrow-color":"#b8cbca","target-arrow-shape":"triangle","curve-style":"bezier","label":"data(label)","font-size":7,"color":"#809392","text-rotation":"autorotate","text-background-color":"#fff","text-background-opacity":.8,"text-background-padding":1}}
 ],layout:{name:"cose",animate:false,fit:true,padding:35,nodeRepulsion:4200,idealEdgeLength:90,gravity:0.35}});
function selectNode(n){cy.nodes().unselect();n.select();showDetails(n.id())}
cy.on("tap","node",e=>selectNode(e.target));cy.on("dbltap","node",e=>{selectNode(e.target);cy.animate({center:{eles:e.target},zoom:1.25,duration:300})});
document.getElementById("fit").onclick=()=>cy.fit(undefined,35);
document.getElementById("reset").onclick=()=>{cy.layout({name:"cose",animate:false,fit:true,padding:35,nodeRepulsion:4200,idealEdgeLength:90,gravity:0.35}).run();if(payload.focus&&cy.getElementById(payload.focus).length)showDetails(payload.focus)};
if(payload.focus&&details[payload.focus])showDetails(payload.focus);
</script></body></html>'''
    return template.replace("__CYTOSCAPE__", cy_source).replace("__PAYLOAD__", payload)


def _render_nlq_answer(response: dict[str, Any]) -> None:
    interpretation = response["interpretation"]
    answer = response["answer"]
    st.subheader(answer.get("headline", "Answer"))
    st.write(answer.get("text", ""))
    summary = [f'Intent: {interpretation.get("intent_label", interpretation.get("intent", ""))}']
    if interpretation.get("disease"):
        summary.append(f'Condition: {interpretation["disease"]["name"]}')
    if interpretation.get("symptoms"):
        summary.append("Symptoms: " + ", ".join(item["name"] for item in interpretation["symptoms"]))
    if interpretation.get("risk_factors"):
        summary.append("Risk factors: " + ", ".join(item["name"] for item in interpretation["risk_factors"]))
    if interpretation.get("remaining_text"):
        summary.append(f'Unmatched words: {interpretation["remaining_text"]}')
    st.caption(" · ".join(summary))
    st.caption("Parser: deterministic keyword rules and entity matching; no language model.")

    if answer.get("type") == "analysis" and answer.get("results"):
        st.dataframe(
            [{"Condition": row["condition"], "Overlap": f'{row["match_percent"]}%', "Match level": row["match_level"], "Rule": row.get("rule") or "—"}
             for row in answer["results"]],
            hide_index=True,
            use_container_width=True,
        )
    elif answer.get("type") == "search" and answer.get("items"):
        st.dataframe(answer["items"], hide_index=True, use_container_width=True)
    elif answer.get("type") == "sources":
        _source_links(answer.get("items", []))
    if answer.get("safety_alerts"):
        for alert in answer["safety_alerts"]:
            st.warning(f'{alert["name"]}: {alert["message"]}')
    if answer.get("triples"):
        _triples_table(answer["triples"])
    if answer.get("detail_note"):
        st.caption(answer["detail_note"])


# App shell and persistent project context.
st.markdown(
    '<div class="hero"><h1>Medical Knowledge Graph &amp; Symptom-Based Reasoning Assistant</h1>'
    '<p>Explore medical facts, graph relationships, transparent rules, and explained symptom matches.</p></div>',
    unsafe_allow_html=True,
)
st.markdown(
    f'<div class="disclaimer"><strong>{config.DISCLAIMER_TITLE}</strong><br>{config.DISCLAIMER_TEXT}</div>',
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Project overview")
    st.write("An educational KRR prototype: medical facts are represented as an RDF knowledge graph and examined with explicit rules.")
    st.metric("RDF triples", f'{stats["triples"]:,}')
    st.caption(f'{stats["diseases"]} conditions · {stats["symptoms"]} symptoms · {stats["sources"]} sources')
    st.divider()
    st.markdown("**Project flow**")
    st.caption("Public sources → RDF graph → queries and rules → explained results")
    st.divider()
    st.caption("No name or contact details are requested. The app does not store selections in a permanent database.")

home_tab, analysis_tab, explorer_tab, query_tab, rules_tab, sources_tab, about_tab = st.tabs(
    ["Home", "Symptom Analysis", "Graph Explorer", "Knowledge Queries", "Reasoning Rules", "Sources", "Safety & About"]
)


with home_tab:
    st.subheader("Project dashboard")
    metric_rows = [
        ("Conditions", stats["diseases"]), ("Symptoms", stats["symptoms"]),
        ("Risk factors", stats["risk_factors"]), ("Specialists", stats["specialists"]),
        ("Public sources", stats["sources"]), ("Rules", len(rules)),
        ("Medical relationships", stats["relationship_triples"]), ("All RDF triples", stats["triples"]),
    ]
    for start in range(0, len(metric_rows), 4):
        cols = st.columns(4)
        for col, (label, value) in zip(cols, metric_rows[start:start + 4]):
            col.metric(label, f"{value:,}")

    st.markdown("### From source-backed facts to an explanation")
    flow = st.columns(5)
    for col, number, title, body in zip(
        flow,
        ("1", "2", "3", "4", "5"),
        ("Public sources", "Authored data", "RDF graph", "Rules + matching", "Explained result"),
        ("NHS, WHO, MedlinePlus", "Medical facts in JSON", "RDF/Turtle triples", "Transparent IF/THEN logic", "Facts, rule, score, links"),
    ):
        with col.container(border=True):
            st.caption(f"STEP {number}")
            st.markdown(f"**{title}**")
            st.caption(body)

    st.markdown("### Prepared examples")
    st.write("Load a case into Symptom Analysis, then run it to see the result and its explanation.")
    for start in range(0, len(demo_cases), 3):
        cols = st.columns(3)
        for col, case in zip(cols, demo_cases[start:start + 3]):
            with col.container(border=True):
                st.markdown(f'**{case["name"]}**')
                st.caption(case["description"])
                st.caption("Symptoms: " + ", ".join(symptom_names.get(value, value) for value in case["symptoms"]))
                st.button("Load this example", key=f'home_demo_{case["id"]}', on_click=_load_demo,
                          args=(case["id"],), use_container_width=True)

    st.info("This project demonstrates Knowledge Representation and Reasoning (KRR): facts are stored as RDF triples, and rules reason over those facts. The match score is overlap with this knowledge base, not a probability.")


with analysis_tab:
    st.subheader("Select symptoms")
    st.write("Choose symptoms represented in the knowledge base. Optional risk factors can add a small score bonus; they are not symptoms.")
    with st.form("analysis_form"):
        selected_symptoms = st.multiselect(
            "Symptoms", options=symptom_options, max_selections=config.MAX_SYMPTOMS_PER_REQUEST,
            placeholder="Search and select symptoms...", key="symptom_picker",
        )
        selected_risks = st.multiselect(
            "Optional risk factors", options=risk_options, max_selections=config.MAX_RISK_FACTORS_PER_REQUEST,
            placeholder="Search and select risk factors...", key="risk_picker",
            help="A risk factor is not a symptom and does not establish a condition.",
        )
        submitted = st.form_submit_button("Analyze selected symptoms", type="primary", use_container_width=True)

    if submitted:
        if not selected_symptoms:
            st.session_state["analysis_result"] = None
            st.warning("Select at least one symptom to run an analysis.")
        else:
            with st.spinner("Comparing the selection with the knowledge graph and rules..."):
                st.session_state["analysis_result"] = services.engine.analyze(selected_symptoms, selected_risks)

    analysis = st.session_state.get("analysis_result")
    if analysis:
        st.divider()
        st.subheader("Results")
        st.info(analysis["summary_text"])
        for alert in analysis.get("safety_alerts", []):
            message = f'**{alert["name"]}** — {alert["message"]}'
            if alert["level"] == "emergency":
                st.error(message)
            else:
                st.warning(message)
            if alert.get("sources"):
                _source_links(alert["sources"])
        if analysis.get("emergency_symptoms"):
            st.error(config.EMERGENCY_TEXT)

        metric_cols = st.columns(4)
        metric_cols[0].metric("Symptoms selected", analysis["match_summary"]["reported_symptom_count"])
        metric_cols[1].metric("Conditions matched", analysis["match_summary"]["conditions_matched"])
        metric_cols[2].metric("Rules applied", analysis["match_summary"]["rules_fired"])
        metric_cols[3].metric("Weak overlaps", analysis["match_summary"]["weak_single_symptom"])

        if analysis.get("results"):
            for result in analysis["results"]:
                _render_result(result)
        else:
            st.info("No condition matched two or more selected symptoms in this knowledge base. That does not mean the symptoms are unimportant or that no condition is present.")
        if analysis.get("weak_matches"):
            with st.expander(f'Single-symptom overlaps ({len(analysis["weak_matches"])})'):
                st.caption("These are weak matches and are listed separately from the stronger overlaps.")
                for result in analysis["weak_matches"]:
                    st.write(f'{result["condition"]} — {result["match_percent"]}% overlap')
        if analysis.get("unknown_symptoms"):
            st.warning("Not represented in this knowledge base: " + ", ".join(analysis["unknown_symptoms"]))
        method = analysis.get("matching_method", {})
        with st.expander("How the matching score works"):
            st.write(method.get("formula", ""))
            st.write(method.get("score_meaning", ""))
            st.write(method.get("rule_note", ""))
        st.caption(config.SYMPTOM_CAUSE_TEXT + " " + config.SEEK_CARE_TEXT)


with explorer_tab:
    st.subheader("Search the knowledge base and explore relationships")
    st.caption("Search or filter entities on the left. Select one to focus the interactive graph and inspect its details.")
    left, graph_col = st.columns([1, 2.7], gap="medium")

    all_entity_lists: dict[str, list[dict[str, Any]]] = {
        "Conditions": services.query.diseases(),
        "Symptoms": services.query.symptoms(),
        "Risks": services.query.risk_factors(),
        "Specialists": services.query.specialists(),
        "Sources": sources,
    }
    with left:
        category = st.radio("Filter entities", ["All", *all_entity_lists.keys()], horizontal=False, key="entity_category")
        search_text = st.text_input("Search the knowledge base", placeholder="Condition, symptom, risk factor...")
        if search_text.strip():
            matched_entities = services.kb.search(search_text.strip(), limit=80)
            if category != "All":
                accepted = {"Conditions": "disease", "Symptoms": "symptom", "Risks": "riskFactor", "Specialists": "specialist", "Sources": "source"}[category]
                matched_entities = [item for item in matched_entities if item["type"] == accepted]
        else:
            if category == "All":
                matched_entities = [item for group in all_entity_lists.values() for item in group]
                type_map = {"Conditions": "disease", "Symptoms": "symptom", "Risks": "riskFactor", "Specialists": "specialist", "Sources": "source"}
                # Assign a type to all list responses so the labels and details stay explicit.
                for label, entity_type in type_map.items():
                    for item in all_entity_lists[label]:
                        item.setdefault("type", entity_type)
            else:
                matched_entities = all_entity_lists[category]
                accepted = {"Conditions": "disease", "Symptoms": "symptom", "Risks": "riskFactor", "Specialists": "specialist", "Sources": "source"}[category]
                for item in matched_entities:
                    item.setdefault("type", accepted)
        matched_entities = matched_entities[:80]
        if matched_entities:
            def entity_label(item: dict[str, Any]) -> str:
                type_labels = {"disease": "Condition", "symptom": "Symptom", "riskFactor": "Risk", "specialist": "Specialist", "source": "Source"}
                return f'{item["name"]} · {type_labels.get(item.get("type", ""), item.get("type", "Entity"))}'

            options = {entity_label(item): item for item in matched_entities}
            current_id = st.session_state.get("explorer_entity_id", "malaria")
            initial_label = next((label for label, item in options.items() if item["id"] == current_id), next(iter(options)))
            selected_label = st.selectbox("Choose an entity", list(options), index=list(options).index(initial_label), key="explorer_entity_label")
            selected_entity = options[selected_label]
            st.session_state["explorer_entity_id"] = selected_entity["id"]
            st.caption(f'{len(matched_entities)} matching entities shown (maximum 80).')
        else:
            selected_entity = None
            st.info("No matching entity. Try another search or filter.")

    with graph_col:
        toolbar_left, toolbar_right = st.columns([2, 1])
        with toolbar_left:
            graph_scope = st.selectbox("Graph scope", ["Conditions & symptoms", "Full graph"], key="graph_scope")
        with toolbar_right:
            graph_depth = st.select_slider("Focus depth", options=[1, 2], value=1, key="graph_depth")
        selected_id = selected_entity["id"] if selected_entity else None
        is_source = selected_entity and selected_entity.get("type") == "source"
        graph_focus = None if is_source else selected_id
        graph_view = "full" if graph_scope == "Full graph" else "overview"
        graph = services.query.graph(focus=graph_focus, depth=graph_depth, view=graph_view)
        detail_by_id = {}
        for node in graph.get("nodes", []):
            entity_id = node["data"]["id"]
            detail_by_id[entity_id] = services.kb.entity_detail(entity_id) or {}
        if selected_entity and selected_entity.get("type") == "source":
            detail_by_id[selected_entity["id"]] = services.kb.entity_detail(selected_entity["id"]) or {}
        visual = _cytoscape_html(graph, detail_by_id, graph_focus)
        if visual:
            st.iframe(visual, height=760, scrolling=False)
        else:
            st.warning("The local Cytoscape graph library is unavailable. Showing graph relationships as a table instead.")
            _triples_table(services.kb.all_triples())

        if selected_entity:
            detail = services.kb.entity_detail(selected_entity["id"])
            if detail:
                with st.expander(f'Complete details: {detail["name"]}', expanded=False):
                    st.markdown(f'**Type:** {detail.get("type", "entity")}')
                    if detail.get("definition"):
                        st.write(detail["definition"])
                    for key, label in (("symptoms", "Symptoms"), ("risk_factors", "Risk factors"), ("consultations", "Usual consultation route"), ("diseases", "Related conditions")):
                        values = detail.get(key, [])
                        if values:
                            st.markdown(f'**{label}:** ' + ", ".join(item["name"] for item in values))
                    if detail.get("triples"):
                        _triples_table(detail["triples"])
                    if detail.get("sources"):
                        _source_links(detail["sources"])
                    elif detail.get("url"):
                        _source_links([detail])


with query_tab:
    st.subheader("Triple-pattern query")
    st.write("Find graph facts by subject, relationship, and object. Leave a field blank or enter `?` to mean any value. Names and IDs are accepted.")
    with st.form("triple_query_form"):
        subject = st.text_input("Subject", placeholder="e.g. Influenza or ?")
        predicate = st.selectbox("Relationship", ["Any", "hasSymptom", "mayIndicate", "hasRiskFactor", "increasesRiskOf", "recommendedConsultation", "commonlyEvaluates", "hasSource"])
        obj = st.text_input("Object", placeholder="e.g. Fever or ?")
        triple_submitted = st.form_submit_button("Run triple query", type="primary")
    if triple_submitted:
        wildcards = {"", "?", "any", "*"}
        filters = [subject.strip(), obj.strip()]
        predicate_value = None if predicate == "Any" else predicate
        if all(value.lower() in wildcards for value in filters) and predicate_value is None:
            st.warning("Enter at least one query field.")
        else:
            try:
                response = services.query.triples(
                    subject=None if subject.strip().lower() in wildcards else subject.strip(),
                    predicate=predicate_value,
                    obj=None if obj.strip().lower() in wildcards else obj.strip(),
                )
                st.write(f'{response["count"]} triple(s) matched.')
                if response["count"]:
                    _triples_table(response["triples"])
                else:
                    st.info("No triple matched. Check entity names or try another relationship.")
            except ValueError as exc:
                st.error(str(exc))

    st.divider()
    st.subheader("Ask a question")
    st.write("A deterministic keyword parser maps a question to the knowledge base. It uses no generative language model.")
    question_examples = [
        "Which conditions are associated with fever and cough?",
        "What symptoms are associated with influenza?",
        "Who usually evaluates asthma?",
        "What are the risk factors for dengue?",
        "Tell me about migraine",
        "What is the source for diabetes?",
    ]
    st.selectbox("Suggested questions", question_examples, key="nlq_suggestion")
    st.button("Use suggested question", on_click=_load_question)
    with st.form("nlq_form"):
        question = st.text_input("Your question", max_chars=config.MAX_TEXT_LENGTH, key="nlq_question", placeholder="Which conditions are associated with fever and cough?")
        nlq_submitted = st.form_submit_button("Ask", type="primary")
    if nlq_submitted:
        if not question.strip():
            st.warning("Enter a question first.")
        else:
            try:
                _render_nlq_answer(services.nlp.ask(question.strip()))
            except Exception as exc:
                st.error(f"The question could not be answered: {str(exc).splitlines()[0]}")

    st.divider()
    st.subheader("Advanced: read-only SPARQL")
    st.write("Run SELECT or ASK against the RDF graph. The `med:`, `rdfs:`, `rdf:`, and `owl:` prefixes are added automatically. Writes are rejected.")
    sparql_default = """SELECT ?disease ?symptom
WHERE {
  ?disease a med:Disease ;
           med:hasSymptom ?symptom .
}
ORDER BY ?disease
LIMIT 20"""
    with st.form("sparql_form"):
        sparql_text = st.text_area("SPARQL query", value=sparql_default, height=190, max_chars=2000)
        sparql_submitted = st.form_submit_button("Run SPARQL", type="primary")
    if sparql_submitted:
        try:
            response = services.query.sparql(sparql_text)
            if response["query_type"] == "ASK":
                st.metric("ASK result", "True" if response["boolean"] else "False")
            elif response["rows"]:
                st.caption(f'{response["row_count"]} row(s) returned (limit {response["limit"]}).')
                st.dataframe(response["rows"], hide_index=True, use_container_width=True)
            else:
                st.info("The query returned no rows.")
        except Exception as exc:
            st.error(f"SPARQL query error: {str(exc).splitlines()[0]}")


with rules_tab:
    st.subheader("Transparent reasoning rules")
    st.write("Rules are stored separately in `data/rules.json`. They recognize reported symptom patterns; no rule confirms a diagnosis.")
    strengths = ["All strengths", "High", "Moderate", "Low / teaching"]
    chosen_strength = st.radio("Filter rules", strengths, horizontal=True, key="rule_strength")
    strength_key = {"High": "high", "Moderate": "moderate", "Low / teaching": "low"}.get(chosen_strength)
    visible_rules = [rule for rule in rules if strength_key is None or rule["strength"] == strength_key]
    st.caption(f'{len(visible_rules)} of {len(rules)} reasoning rules')
    for rule in visible_rules:
        with st.expander(f'{rule["id"]} · {rule["name"]} · {rule["strength"].title()}'):
            st.markdown(f'**IF / THEN:** {rule["statement"]}')
            st.markdown("**Pattern:** " + ", ".join(item["name"] for item in rule["conditions"]))
            st.write(rule["rationale"])
            if rule.get("caution"):
                st.warning(rule["caution"])
            st.caption(f'Rule strength: {rule["strength"]} · score bonus: {rule["bonus"]:.0%}')

    st.divider()
    st.subheader("Emergency and urgency advisories")
    st.caption("These safety rules show general advice when red-flag symptom patterns are selected. They are not a diagnosis or a substitute for emergency services.")
    for rule in safety_rules:
        with st.container(border=True):
            st.markdown(f'**{rule["id"]} · {rule["name"]}** — {rule["level"].title()}')
            st.write(rule["message"])
            triggered_by = [item["name"] for item in (*rule["if_all"], *rule["if_any"])]
            if triggered_by:
                st.caption("Triggered by: " + ", ".join(triggered_by))
            if rule.get("sources"):
                _source_links(rule["sources"])


with sources_tab:
    st.subheader("Public medical sources")
    publishers = sorted({source["publisher"] for source in sources})
    source_filters = st.columns([2, 1])
    with source_filters[0]:
        source_search = st.text_input("Search sources", placeholder="Condition, publisher, or supported fact")
    with source_filters[1]:
        publisher_filter = st.selectbox("Publisher", ["All publishers", *publishers])
    filtered_sources = sources
    if publisher_filter != "All publishers":
        filtered_sources = [source for source in filtered_sources if source["publisher"] == publisher_filter]
    if source_search.strip():
        term = source_search.casefold()
        filtered_sources = [source for source in filtered_sources if term in " ".join(str(source.get(k, "")) for k in ("name", "publisher", "supports", "url")).casefold()]
    st.caption(f'{len(filtered_sources)} of {len(sources)} sources · publishers include NHS, WHO, and MedlinePlus.')
    for start in range(0, len(filtered_sources), 3):
        columns = st.columns(3)
        for col, source in zip(columns, filtered_sources[start:start + 3]):
            with col.container(border=True):
                st.caption(source["publisher"])
                st.markdown(f'**{source["name"]}**')
                st.write(source["supports"])
                st.link_button("Open source ↗", source["url"], use_container_width=True)
                st.caption(f'Accessed {source["accessed"]}')


with about_tab:
    st.subheader("Safety, privacy, and project information")
    st.warning(config.DISCLAIMER_TEXT)
    st.markdown("### What this prototype does")
    st.write("It compares user-selected symptoms with a small, source-backed knowledge graph and displays the facts, explicit rules, score components, and public references used in each result.")
    st.markdown("### What the score means")
    st.write("The score measures overlap between selected symptoms and the symptoms represented in this knowledge base. It is not the probability of a disease and has not been clinically validated.")
    st.markdown("### Privacy")
    st.write(config.PRIVACY_TEXT)
    st.markdown("### How answers are produced")
    st.write(config.NO_AI_CLAIM_TEXT)
    st.markdown("### Emergency care")
    st.error(config.EMERGENCY_TEXT)
    st.markdown("### Technology")
    st.dataframe(
        [
            {"Part": "Web interface", "Technology": "Streamlit (this deployment) and the original HTML/CSS/JavaScript frontend"},
            {"Part": "Backend", "Technology": "Python and FastAPI"},
            {"Part": "Knowledge representation", "Technology": "RDF/Turtle and RDFLib"},
            {"Part": "Reasoning", "Technology": "Named IF/THEN rules and weighted symptom overlap"},
            {"Part": "Graph visualization", "Technology": "Cytoscape.js, vendored locally"},
        ],
        hide_index=True,
        use_container_width=True,
    )
    st.markdown("### Project limits")
    st.write("This educational prototype covers a limited set of conditions and symptoms. It does not use examination findings, laboratory tests, a complete medical history, or clinical validation. Consult a qualified healthcare professional for personal medical concerns.")


st.divider()
st.caption("Educational prototype only · Not a diagnosis · Not a medical device · Not clinically validated")
