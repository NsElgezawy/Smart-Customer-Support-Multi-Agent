"""Try the five agents from the command line.

    python -m src.agents.demo "My package is late" --order SYN-ORD-023040
    python -m src.agents.demo "عندي كام يوم أرجّع المنتج؟"
    python -m src.agents.demo "..." --keyword      # skip bge-m3, use the lightweight retriever
    python -m src.agents.demo "..." --debug        # also print each agent's output
"""
import argparse
import json
import sys

from . import build_agents, make_llm_from_env
from .keyword_retriever import KeywordRetriever


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles + Arabic
    ap = argparse.ArgumentParser()
    ap.add_argument("complaint")
    ap.add_argument("--order", default=None)
    ap.add_argument("--customer", default=None)
    ap.add_argument("--keyword", action="store_true", help="use the keyword retriever instead of bge-m3/FAISS")
    ap.add_argument("--debug", action="store_true")
    args = ap.parse_args()

    agents = build_agents(retriever=KeywordRetriever() if args.keyword else None, llm=make_llm_from_env())
    state = {"complaint": args.complaint, "order_id": args.order, "customer_id": args.customer}
    for agent in agents:
        update = agent(state)
        state.update(update)
        if args.debug:
            print(f"\n--- {agent.name} ---")
            print(json.dumps(update, ensure_ascii=False, indent=2, default=str)[:2500])
    v = state["validation"]
    print(f"\nretriever: {state['evidence']['retriever']} | evidence: {state['evidence']['status']}")
    print(f"\n[{v['action']}] passed={v['passed']} needs_human={v['needs_human']} "
          f"issues={[i['code'] for i in v['issues']]}\n")
    print(v["final_response"])


if __name__ == "__main__":
    main()
