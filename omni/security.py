"""Security gates: safe actions auto-run; risky actions need approval."""
from enum import Enum
class Risk(Enum):
    SAFE="safe"; APPROVAL="approval"; BLOCKED="blocked"
APPROVAL_ACTIONS={"delete","send","send_email","spend","trade","purchase","buy","sell","transfer","shutdown","restart"}
SAFE_ACTIONS={"time","system_info","open_app","note","reminder","web_search"}
BLOCKED_ACTIONS={"evade_anti_cheat","bypass_security","steal_credentials"}
def classify(action:str)->Risk:
    a=action.strip().lower()
    if a in BLOCKED_ACTIONS: return Risk.BLOCKED
    if a in APPROVAL_ACTIONS: return Risk.APPROVAL
    if a in SAFE_ACTIONS: return Risk.SAFE
    return Risk.BLOCKED
def gate(action:str, approve=None)->bool:
    """Return True if allowed. approve: callable(action)->bool for approval actions."""
    r=classify(action)
    if r is Risk.BLOCKED: return False
    if r is Risk.APPROVAL: return bool(approve and approve(action))
    return True
