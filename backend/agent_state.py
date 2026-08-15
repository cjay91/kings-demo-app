"""CallState: the per-call AgentSession userdata shared between agent.py and
tools.py. Split into its own module (rather than defined in agent.py) purely
to avoid a circular import -- agent.py imports the tools list from tools.py,
and tools.py's function_tools need the CallState type for their
RunContext[CallState] annotation.
"""

from dataclasses import dataclass


@dataclass
class CallState:
    call_id: str
    language: str  # "en" | "si" | "ta"
    outcome: str | None = None  # set by whichever tool/gate fires; see db.OUTCOMES
    routed_to: str | None = None
