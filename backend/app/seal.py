"""A tamper-evident fingerprint for an agreed brief.

When the client signs, we compute SHA-256 over a canonical text of exactly what was agreed.
Change one word afterwards and the fingerprint no longer matches. Each fingerprint also
includes the previous one, so a project's agreements form a chain (original brief, then
change orders). This is a receipt anyone can re-check with any SHA-256 tool. It is NOT a
legally binding e-signature, and the README says so.
"""
import hashlib
import json


def approved(item):
    return bool(item.get("decision") and item["decision"]["state"] == "approved")


def canonical(brief: dict, project_id: str) -> dict:
    in_scope = [{"text": i["text"], "quote": i["quote"]} for i in brief["confirmed"]]
    in_scope += [{"text": a["text"], "quote": ""} for a in brief["assumed"] if approved(a)]
    return {
        "project_id": project_id,  # so two projects with identical text never share a fingerprint
        "project_type": brief["project_type"],
        "messages": brief["messages"],
        "in_scope": in_scope,
        "out_of_scope": [{"text": i["text"], "quote": i["quote"]} for i in brief["excluded"]],
        "not_agreed": {
            "open_questions": [m["label"] for m in brief["missing"]],
            "unapproved_assumptions": [a["text"] for a in brief["assumed"] if not approved(a)],
        },
        "definition_of_done": [d["text"] for d in brief["done"]],
    }


def canonical_text(canon: dict) -> str:
    return json.dumps(canon, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def fingerprint(canon: dict, previous: str = "") -> str:
    return hashlib.sha256((previous + "\n" + canonical_text(canon)).encode("utf-8")).hexdigest()
