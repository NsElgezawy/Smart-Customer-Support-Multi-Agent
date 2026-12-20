"""Small terminal demo for Phase 4. Run from the repository root."""
import argparse
import sys

from src.pipeline import process_complaint

parser = argparse.ArgumentParser(description="Run one support complaint (draft only).")
parser.add_argument("complaint", nargs="?", default="How many days do I have to return an item?")
parser.add_argument("--order", default=None)
parser.add_argument("--customer", default=None)
parser.add_argument("--keyword", action="store_true",
                    help="Use the lightweight keyword retriever for a local demo, not FAISS.")
args = parser.parse_args()
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

agents = None
if args.keyword:
    from src.agents import build_agents
    from src.agents.keyword_retriever import KeywordRetriever
    agents = build_agents(retriever=KeywordRetriever())

result = process_complaint(args.complaint, args.order, args.customer, agents=agents)
print("Status:", result["status"])
print("Completed:", ", ".join(result["completed_agents"]) or "None")
print("Action:", result["action"])
if result["error"]:
    print("Error:", result["error"])
if result["routing_reason"]:
    print("Reason:", result["routing_reason"])
if "evidence" in result:
    print("Retriever:", result["evidence"]["retriever"])
    print("Evidence:", result["evidence"]["status"])
if result["final_response"]:
    print("\nDraft (human approval required):\n" + result["final_response"])
