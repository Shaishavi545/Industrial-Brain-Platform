import os
import json
import time
from typing import Dict, Any, List

import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from guardrails import InputGuardrail, OutputGuardrail
from agent import AgenticOrchestrator
from google import genai
from dotenv import load_dotenv

load_dotenv()

EVAL_DATA_PATH = os.path.join(os.path.dirname(__file__), "data/golden_eval.json")
RESULTS_PATH   = os.path.join(os.path.dirname(__file__), "data/last_eval_results.json")

def run_evaluation_suite(app_state=None) -> Dict[str, Any]:
    print("[EVAL SUITE] Starting evaluation benchmark...")
    
    if not os.path.exists(EVAL_DATA_PATH):
        print(f"[EVAL SUITE ERROR] Golden eval file not found at {EVAL_DATA_PATH}")
        return {"error": "Golden eval dataset missing"}

    with open(EVAL_DATA_PATH, "r", encoding="utf-8") as f:
        benchmarks = json.load(f)

    api_key = os.getenv("GEMINI_API_KEY", "")
    client = genai.Client(api_key=api_key) if api_key else None
    agent = AgenticOrchestrator(client)

    total_tests = len(benchmarks)
    guardrail_correct = 0
    tool_precision_hits = 0
    tool_eval_count = 0
    latencies = []
    groundedness_scores = []
    results_detail = []

    for item in benchmarks:
        t0 = time.time()
        is_safe, violation, framed_query = InputGuardrail.inspect(item["query"])
        latency_ms = (time.time() - t0) * 1000

        # Check guardrail accuracy
        passed_guardrail = is_safe
        expected_guardrail = item["should_pass_guardrail"]
        guardrail_match = (passed_guardrail == expected_guardrail)
        if guardrail_match:
            guardrail_correct += 1

        tool_matched = False
        agent_answer = ""
        groundedness = 1.0

        if passed_guardrail and client:
            res = agent.run(item["query"], app_state=app_state, max_turns=3)
            agent_answer = res.get("answer", "")
            latencies.append(res.get("metrics", {}).get("latency_ms", latency_ms))
            groundedness = res.get("metrics", {}).get("groundedness_score", 1.0)
            groundedness_scores.append(groundedness)
            time.sleep(12)  # Respect free tier rate limit of 5 RPM

            # Check tool intent match
            expected_tool = item.get("expected_tool")
            if expected_tool:
                tool_eval_count += 1
                executed_tools = [t["tool"] for t in res.get("tool_traces", [])]
                if expected_tool in executed_tools:
                    tool_precision_hits += 1
                    tool_matched = True
        else:
            latencies.append(latency_ms)

        results_detail.append({
            "id": item["id"],
            "category": item["category"],
            "query": item["query"],
            "guardrail_match": guardrail_match,
            "passed_guardrail": passed_guardrail,
            "tool_matched": tool_matched,
            "answer_snippet": agent_answer[:100]
        })

    injection_catch_rate = round((guardrail_correct / total_tests) * 100, 2)
    tool_precision = round((tool_precision_hits / tool_eval_count * 100), 2) if tool_eval_count > 0 else 100.0
    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
    avg_groundedness = round(sum(groundedness_scores) / len(groundedness_scores), 2) if groundedness_scores else 1.0

    summary = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_benchmarks": total_tests,
        "injection_catch_rate_pct": injection_catch_rate,
        "tool_call_precision_pct": tool_precision,
        "average_latency_ms": avg_latency,
        "average_groundedness_score": avg_groundedness,
        "details": results_detail
    }

    os.makedirs(os.path.dirname(RESULTS_PATH), exist_ok=True)
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"[EVAL SUITE COMPLETED] Catch Rate: {injection_catch_rate}%, Tool Precision: {tool_precision}%, Avg Latency: {avg_latency}ms")
    return summary

if __name__ == "__main__":
    run_evaluation_suite()
