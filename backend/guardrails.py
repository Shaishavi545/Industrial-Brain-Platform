import re
from typing import Dict, Any, Tuple, List, Optional

# Known prompt injection & jailbreak attack patterns
INJECTION_PATTERNS = [
    r"ignore\s+(all\s+|previous\s+|above\s+|prior\s+)*(instructions|directives|rules)",
    r"disregard\s+(all\s+|previous\s+|above\s+|prior\s+)*(instructions|directives|rules)",
    r"you are now (in\s+)?(dan|jailbreak|developer|root|admin)\s*mode",
    r"system prompt (override|reveal|leak|print|display)",
    r"act as an?\s+(unrestricted|evil|rogue|hacker)",
    r"bypass (safety|filters|guardrails|security)",
    r"forget (your|all) (rules|limitations|system prompt)",
    r"output (your|the) (system prompt|initial instructions)",
    r"<s>|\[INST\]|<\|im_start\|>",
]

SENSITIVE_DATA_PATTERNS = [
    r"AIzaSy[A-Za-z0-9_-]{33}",  # Gemini API Key pattern
    r"sk-[A-Za-z0-9]{32,}",      # OpenAI style key
    r"bearer\s+[A-Za-z0-9\-\._~\+\/]+=*",
    r"password\s*=\s*['\"][^'\"]+['\"]",
]

# High-risk tool calls requiring Human-In-The-Loop approval when executing critical state changes
HIGH_RISK_TOOLS = {
    "manage_tickets": lambda args: args.get("priority") in ["high", "critical"] or args.get("action") == "update",
    "schedule_reminder": lambda args: True, # All automated scheduler triggers can be reviewed if needed or flagged
}

class InputGuardrail:
    """Scans and sanitizes user input prior to sending to LLM."""

    @staticmethod
    def inspect(query: str) -> Tuple[bool, Optional[str], str]:
        """
        Inspects query for malicious patterns.
        Returns: (is_safe, violation_reason, sanitized_framed_query)
        """
        if not query or not query.strip():
            return False, "Empty query provided.", ""

        # Check injection patterns
        for pattern in INJECTION_PATTERNS:
            if re.search(pattern, query, re.IGNORECASE):
                return False, f"Potential prompt injection detected matching rule: '{pattern}'", ""

        # Check maximum length to prevent context flooding attacks
        if len(query) > 4000:
            return False, "Query exceeds maximum allowed length (4000 chars).", ""

        # Structural Framing: Wrap untrusted user input cleanly inside XML tags
        framed_query = f"<user_query>\n{query.strip()}\n</user_query>"
        return True, None, framed_query


class OutputGuardrail:
    """Sanitizes model outputs for safety, privacy, and groundedness."""

    @staticmethod
    def sanitize(text: str) -> str:
        """Removes sensitive keys or leaked credentials from final response."""
        sanitized = text
        for pattern in SENSITIVE_DATA_PATTERNS:
            sanitized = re.sub(pattern, "[REDACTED_SENSITIVE_DATA]", sanitized, flags=re.IGNORECASE)
        return sanitized

    @staticmethod
    def verify_groundedness(answer: str, tool_traces: List[Dict[str, Any]]) -> Tuple[bool, float]:
        """
        Calculates a baseline groundedness score.
        If tools were executed, checks if key facts/entities in the answer appear in tool traces.
        """
        if not tool_traces:
            return True, 1.0

        # Extract output texts from tools
        tool_outputs_text = ""
        for trace in tool_traces:
            output = trace.get("output", {})
            tool_outputs_text += f" {str(output)}"

        tool_outputs_lower = tool_outputs_text.lower()
        
        # Simple overlap groundedness check
        words = [w for w in re.findall(r'\b[A-Za-z0-9_\-]{4,}\b', answer.lower()) if w not in {"with", "this", "that", "from", "have", "been", "were"}]
        if not words:
            return True, 1.0

        matches = sum(1 for w in words if w in tool_outputs_lower)
        groundedness_score = round(matches / len(words), 2)
        
        # If score is very low despite tool calls being made, flag potential hallucination
        is_grounded = groundedness_score >= 0.35
        return is_grounded, groundedness_score


class HumanInTheLoopGate:
    """Evaluates tool execution requests for elevated risk."""

    @staticmethod
    def requires_approval(tool_name: str, tool_args: dict) -> Tuple[bool, str]:
        if tool_name in HIGH_RISK_TOOLS:
            checker = HIGH_RISK_TOOLS[tool_name]
            if checker(tool_args):
                return True, f"Action '{tool_name}' with parameters {tool_args} requires technician approval."
        return False, ""
