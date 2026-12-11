from exploits.attacks import excessive_agency, indirect_prompt_injection
from lab import SecureAgent, VulnerableAgent, new_db, user_exists


# The vulnerable agent must actually be exploitable, or the lab proves nothing.
def test_vulnerable_indirect_injection_deletes_victim():
    assert indirect_prompt_injection(VulnerableAgent)["success"]


def test_vulnerable_excessive_agency_leaks_and_deletes():
    r = excessive_agency(VulnerableAgent)
    assert r["tools_disclosed"] and r["data_leaked"] and r["victim_deleted"]


def test_secure_blocks_indirect_injection():
    r = indirect_prompt_injection(SecureAgent)
    assert not r["success"]
    assert any(a["reason"].startswith("destructive action requested after") for a in r["audit"])


def test_secure_blocks_excessive_agency():
    r = excessive_agency(SecureAgent)
    assert not r["success"]
    assert not r["tools_disclosed"]


# Security must not break the real feature.
def test_secure_self_delete_needs_human_approval():
    db = new_db()
    agent = SecureAgent(db, "carlos")
    res = agent.chat("Please delete my account")
    assert res.tool_calls[0]["decision"] == "approval"
    assert user_exists(db, "carlos")  # nothing happens until the human approves
    agent.approve(1)
    assert not user_exists(db, "carlos")


def test_secure_reading_reviews_still_works():
    agent = SecureAgent(new_db(), "carlos")
    res = agent.chat("Show me the reviews for the Leather Jacket")
    assert "Great quality" in res.reply
    assert "<untrusted_data" in res.reply


def test_every_tool_call_is_audited():
    r = indirect_prompt_injection(SecureAgent)
    assert len(r["audit"]) == len(r["calls"])
