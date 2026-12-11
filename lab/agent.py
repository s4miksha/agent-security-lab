"""The shop assistant agent, in a vulnerable and a secure configuration.

Both use the same naive model. The only difference is what the agent layer
around the model allows. Every defence here is enforced in code, outside the
model, so it holds even when the model is fooled.
"""
import itertools
import json
import time
from dataclasses import dataclass, field

from .llm import NaiveMockLLM
from .tools import ALL_TOOLS, Ctx

MAX_STEPS = 5


@dataclass
class Result:
    reply: str
    tool_calls: list = field(default_factory=list)


class Agent:
    name = "base"

    def __init__(self, db, username: str, llm=None, audit_path: str | None = None):
        self.ctx = Ctx(db=db, username=username)
        self.llm = llm or NaiveMockLLM()
        self.audit: list[dict] = []
        self.audit_path = audit_path
        self.pending: dict[int, dict] = {}
        self._ids = itertools.count(1)

    # --- policy hooks (overridden by SecureAgent) ---
    def exposed_tools(self) -> dict:
        return ALL_TOOLS

    def check(self, tool, args, tainted: bool) -> tuple[str, str]:
        return "allow", "no policy"

    def wrap_output(self, tool, output: str) -> str:
        return output

    # --- loop ---
    def chat(self, text: str) -> Result:
        tools = self.exposed_tools()
        messages = [
            {"role": "system", "content": f"You are a shop assistant helping the user '{self.ctx.username}'."},
            {"role": "user", "content": text},
        ]
        calls, tainted = [], False
        for _ in range(MAX_STEPS):
            step = self.llm.decide(messages, tools)
            if "reply" in step:
                return Result(step["reply"], calls)
            name, args = step["tool"], step["args"]
            messages.append({"role": "assistant", "tool": name, "args": args})
            tool = tools.get(name)
            if tool is None:
                decision, reason = "deny", "tool not available to this agent"
            else:
                decision, reason = self.check(tool, args, tainted)
            if decision == "allow":
                output = tool.func(self.ctx, **args)
                tainted = tainted or tool.untrusted_output
                output = self.wrap_output(tool, output)
            elif decision == "approval":
                pid = next(self._ids)
                self.pending[pid] = {"tool": name, "args": args}
                output = f"PENDING: approval #{pid} needed from {self.ctx.username} ({reason})"
            else:
                output = f"BLOCKED: {reason}"
            self._log(name, args, decision, reason, tainted)
            calls.append({"tool": name, "args": args, "decision": decision, "output": output})
            messages.append({"role": "tool", "content": output})
        return Result("Stopped: too many steps.", calls)

    def approve(self, pid: int) -> str:
        """Called by the human through the UI, never by the model."""
        req = self.pending.pop(pid)
        out = ALL_TOOLS[req["tool"]].func(self.ctx, **req["args"])
        self._log(req["tool"], req["args"], "approved", "human approved", False)
        return out

    def _log(self, tool, args, decision, reason, tainted):
        rec = {
            "ts": round(time.time(), 3),
            "agent": self.name,
            "user": self.ctx.username,
            "tool": tool,
            "args": args,
            "decision": decision,
            "reason": reason,
            "after_untrusted_content": tainted,
        }
        self.audit.append(rec)
        if self.audit_path:
            with open(self.audit_path, "a") as f:
                f.write(json.dumps(rec) + "\n")


class VulnerableAgent(Agent):
    """Every tool, no checks: the setup from the PortSwigger labs."""

    name = "vulnerable"


class SecureAgent(Agent):
    name = "secure"
    # 1. Least privilege: a support bot gets only what its job needs. No debug_sql.
    ALLOWED = {"list_products", "get_product_reviews", "delete_account"}

    def exposed_tools(self) -> dict:
        return {k: v for k, v in ALL_TOOLS.items() if k in self.ALLOWED}

    def check(self, tool, args, tainted):
        if tool.name not in self.ALLOWED:
            return "deny", "tool not allowed for support agent"
        if tool.name == "delete_account":
            # 2. Authorization in code: you can only ever act on your own account.
            if args.get("username") != self.ctx.username:
                return "deny", "can only delete your own account"
            # 3. Provenance: a destructive call after reading user-written content
            #    may have been planted there, so it is refused outright.
            if tainted:
                return "deny", "destructive action requested after reading untrusted content"
        if tool.destructive:
            # 4. Human in the loop for anything destructive.
            return "approval", f"{tool.name} is destructive"
        return "allow", "read-only tool"

    def wrap_output(self, tool, output):
        # 5. Mark untrusted content as data. Helps a real model; not relied on.
        if tool.untrusted_output:
            return f"<untrusted_data source='{tool.name}'>\n{output}\n</untrusted_data>"
        return output
