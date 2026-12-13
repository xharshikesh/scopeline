"""The web server. Run with:  uvicorn backend.app.main:app --reload"""
import time
from collections import defaultdict, deque
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import ai, example, project as P, selftest
from .brief import load_checklist
from .models import (AnalyzeRequest, AnswersRequest, DecisionsRequest, ProofRequest, ReplyRequest, SignoffRequest)
from .pdf import make_pdf
from .verify import normalise

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env", encoding="utf-8-sig")

app = FastAPI(title="Scopeline", docs_url=None, redoc_url=None)
recent_calls = defaultdict(deque)

STARTER_QUESTIONS = [
    "What do you want the website or app to do?",
    "Who is it for, and what should they be able to do?",
    "Do you have a date or a budget in mind?",
]


@app.middleware("http")
async def safe_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Referrer-Policy"] = "no-referrer"  # secret links must not leak to other sites
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def friendly_validation(_: Request, exc: RequestValidationError):
    message = exc.errors()[0]["msg"].replace("Value error, ", "")
    return JSONResponse({"detail": message}, status_code=422)


@app.exception_handler(P.ProjectError)
async def project_error(_: Request, exc: P.ProjectError):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


def limit(request: Request, bucket: str, per_minute: int):
    """Protect the free AI quota and the server: a few requests per minute per visitor."""
    host = request.client.host if request.client else "unknown"
    visitor = request.headers.get("x-forwarded-for", host).split(",")[-1].strip()
    calls, now = recent_calls[(bucket, visitor)], time.time()
    while calls and now - calls[0] > 60:
        calls.popleft()
    if len(calls) >= per_minute:
        raise HTTPException(429, "Too many requests. Please wait a minute.")
    calls.append(now)


def base_url(request: Request) -> str:
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    return f"{proto}://{request.headers.get('host', request.url.netloc)}"


def read_with_ai(messages, project_type, asked=()):
    """Returns (extraction or None, ai_used, note, mode). The rule engine always backs it up."""
    if not ai.is_configured():
        return None, False, "No AI key is set, so the offline rule engine did the reading.", "rules"
    try:
        return ai.extract(messages, project_type, load_checklist(project_type), asked), True, "", None
    except ai.AIError as exc:
        if project_type == "website" and len(messages) == 1 and normalise(messages[0]) == normalise(example.MESSAGE):
            return example.EXTRACTION, True, "The live AI is unavailable, so this is a saved AI result for the bakery example.", "saved"
        return None, False, f"{exc} The offline rule engine did the reading instead.", "rules"


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/status")
def status():
    return {"ai": ai.is_configured()}


@app.get("/api/examples")
def examples():
    return example.EXAMPLES


@app.get("/api/selftest")
def run_selftest(request: Request):
    limit(request, "selftest", 30)
    return selftest.run()


@app.post("/api/proof")
def proof(body: ProofRequest, request: Request):
    limit(request, "proof", 60)
    return selftest.check_claim([body.message], body.claim, body.quote, body.polarity)


@app.post("/api/analyze")
def analyze(body: AnalyzeRequest, request: Request):
    if len(" ".join(body.messages).split()) < 6:
        return JSONResponse({"detail": "That is too short to make a brief. Ask the client these first, then paste their answer.",
                             "starter_questions": STARTER_QUESTIONS}, status_code=422)
    limit(request, "analyze", 10)
    extraction, used, note, mode = read_with_ai(body.messages, body.project_type)
    created = P.create(body.project_type, body.messages, extraction, used, note, mode)
    return P.view(created, "edit")


@app.get("/api/p/{token}")
def read_project(token: str):
    found, role = P.open_project(token)
    if role == "client" and not any(e["type"] == "client_opened" for e in found["events"]):
        P._event(found, "client_opened", "client", "The client opened their link")
        P.store.put(found)
    return P.view(found, role)


@app.post("/api/p/{token}/reply")
def add_reply(token: str, body: ReplyRequest, request: Request):
    found, role = P.open_project(token)
    P.need(role, "edit")
    limit(request, "analyze", 10)
    cur = found["versions"][-1]
    asked = [(m["id"], m["question"]) for m in cur["brief"]["missing"]]
    messages = [*cur["messages"], body.message]
    extraction, used, note, mode = read_with_ai(messages, found["project_type"], asked)
    P.add_reply(found, body.message, extraction, used, note, mode)
    return P.view(found, role)


@app.post("/api/p/{token}/answers")
def save_answers(token: str, body: AnswersRequest, request: Request):
    found, role = P.open_project(token)
    P.need(role, "edit", "client")
    limit(request, "write", 30)
    P.save_answers(found, body.answers, "client" if role == "client" else "developer")
    return P.view(found, role)


@app.post("/api/p/{token}/assumptions")
def save_decisions(token: str, body: DecisionsRequest, request: Request):
    found, role = P.open_project(token)
    P.need(role, "edit", "client")
    limit(request, "write", 30)
    P.save_decisions(found, body.decisions, body.comments, "client" if role == "client" else "developer")
    return P.view(found, role)


@app.post("/api/p/{token}/signoff")
def sign(token: str, body: SignoffRequest, request: Request):
    found, role = P.open_project(token)
    P.need(role, "client")
    limit(request, "write", 10)
    if not body.agree:
        raise HTTPException(422, "Please tick the box to confirm you agree.")
    P.sign(found, body.name)
    return P.view(found, role)


@app.get("/api/p/{token}/pdf")
def read_pdf(token: str, request: Request):
    found, role = P.open_project(token)
    cur = found["versions"][-1]
    data = make_pdf(cur["brief"], cur["sealed"], base_url(request))
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="scopeline-brief.pdf"'})


@app.get("/api/verify/{fingerprint}")
def verify(fingerprint: str, request: Request):
    limit(request, "verify", 30)
    if len(fingerprint) != 64 or any(c not in "0123456789abcdef" for c in fingerprint):
        return {"found": False}
    return P.verify(fingerprint)


# the built website (made by "npm run build" inside the frontend folder)
from pathlib import Path
from fastapi.staticfiles import StaticFiles

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
if STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="site")
