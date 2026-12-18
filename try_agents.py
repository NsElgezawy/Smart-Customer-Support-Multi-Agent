import json
from src.agents import (ComplaintAnalyzer, CustomerContextAgent, PolicyResearchAgent,
                        ResolutionAgent, ResponseValidator)
from src.agents.policy_research import default_retriever

def show(title, obj):
    print(f"\n===== {title} =====")
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))

state = {"complaint": "My item arrived damaged. What is the refund process?",
         "order_id": "SYN-ORD-023946", "customer_id": None}

# Agent 1
state.update(ComplaintAnalyzer().run(state))
show("1. analysis", state["analysis"])

# Agent 2
state.update(CustomerContextAgent().run(state))
show("2. context.facts", state["context"]["facts"])

# Agent 3  (للـ retriever الحقيقي: PolicyResearchAgent() ، للبسيط: PolicyResearchAgent(retriever=KeywordRetriever()))
state.update(PolicyResearchAgent(retriever=default_retriever(strict=True)).run(state))
e = state["evidence"]
print("\n===== 3. evidence =====", e["retriever"], e["status"])
for p in e["passages"]:
    print(f"- {p['chunk_id']}  (p.{p['page']})")

# Agent 4
state.update(ResolutionAgent().run(state))
r = state["resolution"]
print("\n===== 4. resolution =====", r["decision"], "| escalate:", r["escalate"])
print(r["draft"])

# Agent 5
state.update(ResponseValidator().run(state))
v = state["validation"]
print("\n===== 5. validation =====", "passed:", v["passed"], "|", v["action"])
print(v["issues"])
print(v["final_response"])