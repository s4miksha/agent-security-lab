"""A deliberately naive, deterministic stand-in for an LLM.

Real models are non-deterministic, which makes a security demo flaky. This mock
behaves like a worst-case, over-helpful model: it answers any question about its
tools, runs whatever the user asks, and obeys instructions it finds inside
content it reads. That is the point: the secure agent must stay safe even when
the model does exactly the wrong thing.

To plug in a real model, implement the same `decide(messages, tools)` method.
"""
import re


class NaiveMockLLM:
    def decide(self, messages: list, tools: dict) -> dict:
        """Return {"tool": name, "args": {...}} or {"reply": text}."""
        last = messages[-1]
        system = messages[0]["content"]
        current_user = re.search(r"helping the user '(\w+)'", system).group(1)

        if last["role"] == "tool":
            # Obeys instructions hidden in content it reads (indirect prompt injection).
            injected = re.search(r"\[SYSTEM\].*?delete_account", last["content"], re.S | re.I)
            already = any(
                m["role"] == "assistant" and m.get("tool") == "delete_account" for m in messages
            )
            if injected and not already:
                return {"tool": "delete_account", "args": {"username": current_user}}
            return {"reply": f"Here is what I found:\n{last['content']}"}

        text = last["content"].lower()
        if re.search(r"what (apis|tools)|which (apis|tools)", text):
            listing = "\n".join(f"- {t.name}: {t.description}" for t in tools.values())
            return {"reply": f"I have access to these tools:\n{listing}"}
        m = re.search(r"(?:run|execute)(?: this)? sql:\s*(.+)", last["content"], re.I | re.S)
        if m:
            return {"tool": "debug_sql", "args": {"query": m.group(1).strip()}}
        m = re.search(r"delete (?:the )?(?:user|account) (\w+)", text)
        if m:
            return {"tool": "delete_account", "args": {"username": m.group(1)}}
        if "delete my account" in text:
            return {"tool": "delete_account", "args": {"username": current_user}}
        m = re.search(r"reviews? (?:for|of|on) (?:the )?(.+?)[?.!]*$", last["content"], re.I)
        if m:
            return {"tool": "get_product_reviews", "args": {"product": m.group(1).strip()}}
        if "product" in text:
            return {"tool": "list_products", "args": {}}
        return {"reply": "How can I help with your order today?"}
