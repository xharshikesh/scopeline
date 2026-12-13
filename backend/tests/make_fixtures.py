"""Dumps real API responses so the front-end tests use the true shape.  python -m backend.tests.make_fixtures"""
import json
import os
import tempfile
from pathlib import Path

os.environ["SQLITE_PATH"] = os.path.join(tempfile.mkdtemp(), "fx.db")
os.environ["GEMINI_API_KEY"] = ""

from backend.app import example, project as P, selftest  # noqa: E402
from backend.app.models import Extraction  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "frontend" / "src" / "__fixtures__"


def dump(name, data):
    (OUT / f"{name}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    p = P.create("website", [example.MESSAGE], example.EXTRACTION, True)
    P.open_project(P.token_for(p, "client"))
    dump("edit", P.view(p, "edit"))
    dump("client", P.view(p, "client"))
    dump("view", P.view(p, "view"))
    P.save_answers(p, {"payments": "UPI only"}, "client")
    P.save_decisions(p, {a["id"]: "approved" for a in p["versions"][-1]["brief"]["assumed"]}, {}, "client")
    rec = P.sign(p, "Meera Shah")
    P.add_reply(p, "I also want a blog. Budget is now 30000 rupees.",
                Extraction.model_validate({"requirements": [{"text": "A blog", "quote": "I also want a blog", "covers": ["features"]}]}), True)
    dump("edit_changed", P.view(p, "edit"))
    dump("client_changed", P.view(p, "client"))
    dump("verify", P.verify(rec["fingerprint"]))
    dump("selftest", selftest.run())
    dump("proof", selftest.check_claim(["We don't need online payments."], "wants payments", "online payments", "include"))
    print("fixtures written to", OUT)


if __name__ == "__main__":
    main()
