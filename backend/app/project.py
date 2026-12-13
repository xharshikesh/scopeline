"""A project = one client conversation, its versions, and who may do what.

Three secret links ("capability links") per project:
    edit    the developer: everything
    client  the client: read, answer questions, approve assumptions, sign
    view    anyone with the link: read only
The server checks the link on every request. Hiding a button is not security.
"""
import copy
import hmac
import secrets
from datetime import datetime, timezone

from . import seal, store
from .brief import build_brief, load_checklist
from .diff import change_message, diff, scope_changes
from .models import Extraction

MAX_VERSIONS = 40
MAX_THREAD_CHARS = 12000


class ProjectError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _event(project, kind, by, detail=""):
    project["events"].append({"at": now(), "type": kind, "by": by, "detail": detail})
    project["events"] = project["events"][-200:]


def _rebuild(project, version):
    extraction = Extraction.model_validate(version["extraction"]) if version["extraction"] else None
    version["brief"] = build_brief(
        extraction, version["messages"], project["project_type"], version["answers"], version["decisions"],
        version["ai_used"], version["ai_note"], version.get("mode"),
    )


def _version(project, n, messages, extraction, ai_used, ai_note, mode, answers, decisions):
    version = {"n": n, "at": now(), "messages": messages, "extraction": extraction.model_dump() if extraction else None,
               "ai_used": ai_used, "ai_note": ai_note, "mode": mode, "answers": answers, "decisions": decisions,
               "sealed": None, "brief": None}
    _rebuild(project, version)
    return version


def create(project_type, messages, extraction, ai_used, ai_note="", mode=None):
    project = {"id": secrets.token_urlsafe(6), "project_type": project_type, "created_at": now(),
               "keys": {role: secrets.token_urlsafe(12) for role in ("edit", "client", "view")},
               "versions": [], "signoffs": [], "events": []}
    project["versions"].append(_version(project, 1, messages, extraction, ai_used, ai_note, mode, {}, {}))
    _event(project, "created", "developer", "Brief created from the client's message")
    store.put(project)
    return project


# ---- who is asking ------------------------------------------------------------------
def token_for(project, role):
    return f"{project['id']}.{project['keys'][role]}"


def open_project(token: str):
    """Return (project, role) or raise a 404. Same message for every failure, so nothing leaks."""
    pid, _, secret = (token or "").partition(".")
    project = store.get(pid) if pid and secret else None
    if project:
        for role, key in project["keys"].items():
            if hmac.compare_digest(secret, key):
                return project, role
    raise ProjectError("This link is not valid. Ask for a new one.", 404)


def need(role, *allowed):
    if role not in allowed:
        raise ProjectError("This link cannot do that.", 403)


# ---- changing a project -----------------------------------------------------------------
def working(project):
    """The version being edited. If the current one is already signed, start a new one first."""
    cur = project["versions"][-1]
    if cur["sealed"]:
        if len(project["versions"]) >= MAX_VERSIONS:
            raise ProjectError("This project has too many versions. Please start a new brief.")
        cur = copy.deepcopy(cur)
        cur.update(n=cur["n"] + 1, at=now(), sealed=None)
        project["versions"].append(cur)
        _event(project, "new_version", "system", f"Started version {cur['n']} because version {cur['n'] - 1} was signed")
    return cur


def add_reply(project, message, extraction, ai_used, ai_note="", mode=None):
    cur = project["versions"][-1]
    messages = [*cur["messages"], message]
    if sum(len(m) for m in messages) > MAX_THREAD_CHARS:
        raise ProjectError("This conversation is too long. Please start a new brief.")
    if len(project["versions"]) >= MAX_VERSIONS:
        raise ProjectError("This project has too many versions. Please start a new brief.")
    version = _version(project, cur["n"] + 1, messages, extraction, ai_used, ai_note, mode,
                       copy.deepcopy(cur["answers"]), copy.deepcopy(cur["decisions"]))
    project["versions"].append(version)
    _event(project, "reply", "developer", f"Client reply added (version {version['n']})")
    store.put(project)
    return version


def save_answers(project, answers, by):
    valid = {c["id"] for c in load_checklist(project["project_type"])}
    cur = working(project)
    saved = 0
    for cid, text in answers.items():
        if cid in valid and text.strip():
            cur["answers"][cid] = {"text": text.strip()[:500], "by": by, "at": now()}
            saved += 1
    if not saved:
        raise ProjectError("Type at least one answer first.")
    _rebuild(project, cur)
    _event(project, "answers", by, f"{saved} answer(s) saved")
    store.put(project)


def save_decisions(project, decisions, comments, by):
    cur = working(project)
    known = {a["id"] for a in cur["brief"]["assumed"]}
    for aid, state in decisions.items():
        if aid not in known:
            continue
        if state == "undecided":
            cur["decisions"].pop(aid, None)
        else:
            cur["decisions"][aid] = {"state": state, "by": by, "at": now(), "comment": comments.get(aid, "")}
    _rebuild(project, cur)
    _event(project, "assumptions", by, "Assumption decisions saved")
    store.put(project)


def sign(project, name):
    cur = project["versions"][-1]
    brief = cur["brief"]
    if cur["sealed"]:
        raise ProjectError("This version is already signed.", 409)
    if not brief["confirmed"]:
        raise ProjectError("There is nothing confirmed to sign yet.", 409)
    if any(a.get("decision") and a["decision"]["state"] == "rejected" for a in brief["assumed"]):
        raise ProjectError("You marked an assumption as wrong. Ask the developer to update the brief first.", 409)
    canon = seal.canonical(brief, project["id"])
    previous = project["signoffs"][-1]["fingerprint"] if project["signoffs"] else ""
    fingerprint = seal.fingerprint(canon, previous)
    record = {"name": name, "at": now(), "version": cur["n"], "fingerprint": fingerprint, "previous": previous,
              "in_scope": len(canon["in_scope"]), "not_agreed": len(canon["not_agreed"]["open_questions"])
              + len(canon["not_agreed"]["unapproved_assumptions"])}
    cur["sealed"] = record
    project["signoffs"].append(record)
    _event(project, "signed", "client", f"{name} approved version {cur['n']}")
    store.put(project)
    store.index_seal(fingerprint, project["id"])
    return record


def verify(fingerprint):
    pid = store.project_for_seal(fingerprint)
    project = store.get(pid) if pid else None
    if not project:
        return {"found": False}
    record = next((r for r in project["signoffs"] if r["fingerprint"] == fingerprint), None)
    version = next((v for v in project["versions"] if v["n"] == record["version"]), None) if record else None
    if not version:
        return {"found": False}
    canon = seal.canonical(version["brief"], project["id"])
    intact = seal.fingerprint(canon, record["previous"]) == fingerprint
    return {"found": True, "intact": intact, "signed_by": record["name"], "signed_at": record["at"],
            "version": record["version"], "previous": record["previous"], "in_scope": record["in_scope"],
            "not_agreed": record["not_agreed"], "changed_since": project["versions"][-1]["n"] > record["version"],
            "canonical_text": seal.canonical_text(canon), "project_type": project["project_type"]}


# ---- what each role gets to see --------------------------------------------------------
def view(project, role):
    versions = project["versions"]
    cur = versions[-1]
    last_sign = project["signoffs"][-1] if project["signoffs"] else None
    brief = copy.deepcopy(cur["brief"])
    out = {"id": project["id"], "role": role, "project_type": project["project_type"], "version": cur["n"],
           "signed_current": bool(cur["sealed"]), "signoff": last_sign, "signoffs": project["signoffs"],
           "answers": cur["answers"]}
    if last_sign and last_sign["version"] < cur["n"]:
        sealed = versions[last_sign["version"] - 1]["brief"]
        changes = scope_changes(sealed, cur["brief"])
        signed_on = last_sign["at"][:10]
        changes["message_en"] = change_message(changes, signed_on, "en")
        changes["message_hi"] = change_message(changes, signed_on, "hi")
        out["scope_changes"] = changes
    if role == "client":
        for hidden in ("audit", "readiness", "coverage"):
            brief.pop(hidden, None)
    out["brief"] = brief
    if role == "edit":
        out["diff"] = diff(versions[-2]["brief"], cur["brief"]) if len(versions) > 1 else None
        out["tokens"] = {r: token_for(project, r) for r in ("edit", "client", "view")}
        out["events"] = project["events"][-60:]
        out["versions"] = [{"n": v["n"], "at": v["at"], "messages": len(v["messages"]),
                            "score": v["brief"]["readiness"]["score"], "label": v["brief"]["readiness"]["label"],
                            "sealed": v["sealed"]["fingerprint"] if v["sealed"] else None} for v in versions]
    if role == "view":
        out["diff"] = None
    return out
