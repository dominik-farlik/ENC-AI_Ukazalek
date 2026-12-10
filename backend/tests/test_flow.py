import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
os.environ["PLAN_PROMPT"] = "MUJ_CUSTOM_PROMPT"
os.environ["CONTEXT_MAX_MESSAGES"] = "4"
os.environ["LLM_PROVIDER"] = "stub"  # nezávisle na backend/.env

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


def test_full_flow():
    with TestClient(app) as c:
        child = c.post("/api/children", json={"name": "Honza", "birth_year": 2013}).json()
        cid = child["id"]
        assert child["age"] > 10

        grade = c.post(f"/api/children/{cid}/folders", json={"name": "6. ročník"}).json()
        subj = c.post(f"/api/children/{cid}/folders", json={"name": "Přírodopis", "parent_id": grade["id"]}).json()
        topic = c.post(f"/api/children/{cid}/folders", json={"name": "Buňka", "parent_id": subj["id"]}).json()
        # cyklus není povolen
        assert c.patch(f"/api/folders/{grade['id']}", json={"parent_id": topic["id"]}).status_code == 400

        ex = c.post(f"/api/children/{cid}/exercises", json={"title": "Stavba buňky", "folder_id": topic["id"]}).json()
        eid = ex["id"]
        assert ex["folder_path"] == ["6. ročník", "Přírodopis", "Buňka"]

        # chat před plánem nejde
        assert c.post(f"/api/exercises/{eid}/messages", json={"content": "ahoj"}).status_code == 409
        assert c.post(f"/api/exercises/{eid}/plan").status_code == 400

        r = c.post(f"/api/exercises/{eid}/materials", files=[("files", ("strana.png", PNG, "image/png"))])
        assert r.status_code == 201, r.text
        mat_id = r.json()[0]["id"]
        assert c.get(f"/api/materials/{mat_id}/file").content == PNG
        c.post(f"/api/exercises/{eid}/materials/text", json={"text": "Buňka má jádro.", "name": "Poznámky"})

        ctx = c.get(f"/api/exercises/{eid}/context").json()
        assert ctx["purpose"] == "plan"
        first_text = ctx["messages"][0]["parts"][0]["text"]
        assert first_text.startswith("MUJ_CUSTOM_PROMPT")
        assert "Honza" in first_text and "Buňka má jádro." in first_text
        assert first_text.index("## Pravidla pro tutoriál") > first_text.index("Buňka má jádro.")  # pevná pravidla až za materiály
        assert ctx["messages"][0]["parts"][1]["text"].startswith("## Formát výstupu")  # JSON jen pro tutoriál
        assert ctx["messages"][0]["parts"][2]["type"] == "file"

        ex = c.post(f"/api/exercises/{eid}/plan").json()
        assert ex["phase"] == "plan" and ex["plan"]
        assert len(ex["tutorial"]["lessons"]) == 2 and ex["tutorial"]["test"]
        assert "## Mise 1 z 2" in ex["plan"]  # čitelná podoba pro dospělého a kontext chatu

        ex = c.post(f"/api/exercises/{eid}/phase", json={"phase": "learning"}).json()
        assert ex["phase"] == "learning"
        assert [m for m in ex["messages"] if m["visible"]][-1]["role"] == "assistant"

        # materiály jsou během výuky zamčené
        assert c.delete(f"/api/materials/{mat_id}").status_code == 409

        for i in range(5):
            turn = c.post(f"/api/exercises/{eid}/messages", json={"content": f"odpověď {i}"}).json()
            assert turn["assistant_message"]["role"] == "assistant"

        ctx = c.get(f"/api/exercises/{eid}/context").json()
        assert ctx["purpose"] == "chat"
        # plan_request + plan vždy, pak jen poslední 4 zprávy; role se střídají
        roles = [m["role"] for m in ctx["messages"]]
        assert all(a != b for a, b in zip(roles, roles[1:]))
        assert ctx["messages"][0]["parts"][0]["text"].startswith("MUJ_CUSTOM_PROMPT")
        assert "odpověď 4" in ctx["messages"][-1]["parts"][0]["text"]
        assert "odpověď 0" not in str(ctx["messages"])
        assert "VÝUKA" in ctx["system"]
        assert "Pravidla (platí vždy)" in ctx["system"]
        assert "Formát výstupu" not in str(ctx["messages"])

        ex = c.post(f"/api/exercises/{eid}/phase", json={"phase": "test"}).json()
        assert ex["phase"] == "test"

        # smazání složky smaže podsložky i cvičení
        assert c.delete(f"/api/folders/{grade['id']}").status_code == 204
        assert c.get(f"/api/exercises/{eid}").status_code == 404
        assert c.get(f"/api/children/{cid}/folders").json() == []


def test_default_prompts_and_old_env(monkeypatch):
    from app.config import Settings, _OLD_EXAMPLE_PROMPTS

    monkeypatch.delenv("PLAN_PROMPT", raising=False)

    s = Settings(_env_file=None)
    assert s.get_plan_prompt().startswith("ROLE") and "PROSTŘEDÍ" in s.get_plan_prompt()
    assert "tutoriál" in s.get_chat_system_prompt()
    # starý prompt zkopírovaný z dřívějšího .env.example nový nepřebije
    old_plan, old_chat = sorted(_OLD_EXAMPLE_PROMPTS, key=len, reverse=True)
    s = Settings(_env_file=None, plan_prompt=old_plan, chat_system_prompt=old_chat)
    assert s.get_plan_prompt().startswith("ROLE") and "tutoriál" in s.get_chat_system_prompt()
    assert Settings(_env_file=None, plan_prompt="Můj prompt").get_plan_prompt() == "Můj prompt"
