"""API tests: auth, RBAC, tickets, uploads and CMS, ending with one full end-to-end journey."""
import io

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 50
PDF = b"%PDF-1.4\n" + b"x" * 50


def new_ticket(client, headers, subject="Printer is broken"):
    r = client.post("/api/tickets", headers=headers,
                    json={"subject": subject, "description": "It does not print.", "priority": "high"})
    assert r.status_code == 201, r.text
    return r.json()


def upload(client, headers, ticket_id, name, data, ctype="application/octet-stream"):
    return client.post(f"/api/tickets/{ticket_id}/attachments", headers=headers,
                       files={"file": (name, io.BytesIO(data), ctype)})


# ---------- auth ----------
def test_register_login_and_me(client):
    r = client.post("/api/auth/register", json={"name": "Ann", "email": "Ann@X.com", "password": "Passw0rd!"})
    assert r.status_code == 201 and r.json()["user"]["role"] == "customer"
    token = r.json()["token"]
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer " + token}).json()["email"] == "ann@x.com"
    assert client.post("/api/auth/login", json={"email": "ann@x.com", "password": "Passw0rd!"}).status_code == 200


def test_register_ignores_role_and_rejects_duplicates_and_short_passwords(client):
    body = {"name": "Eve", "email": "eve@x.com", "password": "Passw0rd!", "role": "admin"}
    assert client.post("/api/auth/register", json=body).json()["user"]["role"] == "customer"
    assert client.post("/api/auth/register", json=body).status_code == 409
    assert client.post("/api/auth/register", json={**body, "email": "z@x.com", "password": "short"}).status_code == 422


def test_bad_login_and_bad_token(client, people):
    assert client.post("/api/auth/login", json={"email": "c1@x.com", "password": "nope-nope"}).status_code == 401
    assert client.get("/api/tickets").status_code == 401
    assert client.get("/api/tickets", headers={"Authorization": "Bearer garbage"}).status_code == 401


# ---------- RBAC ----------
def test_customer_only_sees_own_tickets(client, people):
    t = new_ticket(client, people["c1"])
    assert client.get(f"/api/tickets/{t['id']}", headers=people["c2"]).status_code == 404
    assert client.get("/api/tickets", headers=people["c2"]).json() == []
    assert len(client.get("/api/tickets", headers=people["c1"]).json()) == 1
    assert len(client.get("/api/tickets", headers=people["agent"]).json()) == 1


def test_role_gates(client, people):
    for path in ("/api/stats", "/api/agents", "/api/cms/articles"):
        assert client.get(path, headers=people["c1"]).status_code == 403
    assert client.get("/api/users", headers=people["agent"]).status_code == 403
    assert client.get("/api/users", headers=people["admin"]).status_code == 200


def test_customer_cannot_assign_or_set_status_but_can_close(client, people):
    t = new_ticket(client, people["c1"])
    url = f"/api/tickets/{t['id']}"
    assert client.patch(url, headers=people["c1"], json={"status": "resolved"}).status_code == 403
    assert client.patch(url, headers=people["c1"], json={"assignee_id": 1}).status_code == 403
    assert client.patch(url, headers=people["c1"], json={"status": "closed"}).json()["status"] == "closed"


def test_admin_can_change_roles_but_not_their_own(client, people):
    users = {u["email"]: u["id"] for u in client.get("/api/users", headers=people["admin"]).json()}
    r = client.patch(f"/api/users/{users['c1@x.com']}/role", headers=people["admin"], json={"role": "agent"})
    assert r.json()["role"] == "agent"
    assert client.get("/api/stats", headers=people["c1"]).status_code == 200  # new role applies at once
    assert client.patch(f"/api/users/{users['ad@x.com']}/role", headers=people["admin"],
                        json={"role": "customer"}).status_code == 400


# ---------- tickets and comments ----------
def test_agent_assigns_and_replies_customer_does_not_see_internal_notes(client, people):
    t = new_ticket(client, people["c1"])
    agent_id = client.get("/api/auth/me", headers=people["agent"]).json()["id"]
    url = f"/api/tickets/{t['id']}"
    assert client.patch(url, headers=people["agent"], json={"assignee_id": agent_id}).json()["assignee"]["id"] == agent_id
    client.post(url + "/comments", headers=people["agent"], json={"body": "secret note", "internal": True})
    r = client.post(url + "/comments", headers=people["agent"], json={"body": "We are on it."})
    assert r.json()["status"] == "in_progress"
    bodies_customer = [c["body"] for c in client.get(url, headers=people["c1"]).json()["comments"]]
    assert bodies_customer == ["We are on it."]
    bodies_agent = [c["body"] for c in client.get(url, headers=people["agent"]).json()["comments"]]
    assert "secret note" in bodies_agent
    assert client.post(url + "/comments", headers=people["c1"], json={"body": "x", "internal": True}).status_code == 403


def test_ticket_validation_and_filters(client, people):
    assert client.post("/api/tickets", headers=people["c1"], json={"subject": "a", "description": "b"}).status_code == 422
    new_ticket(client, people["c1"], "Login problem")
    new_ticket(client, people["c1"], "Billing question")
    assert len(client.get("/api/tickets?q=billing", headers=people["agent"]).json()) == 1
    assert client.get("/api/tickets?status=closed", headers=people["agent"]).json() == []
    assert client.get("/api/stats", headers=people["agent"]).json()["by_status"]["open"] == 2


# ---------- uploads ----------
def test_valid_uploads_and_download(client, people):
    t = new_ticket(client, people["c1"])
    r = upload(client, people["c1"], t["id"], "shot.png", PNG)
    assert r.status_code == 201
    r2 = upload(client, people["c1"], t["id"], "../../etc/report.pdf", PDF)
    assert r2.status_code == 201 and r2.json()["filename"] == "report.pdf"  # path stripped
    d = client.get(f"/api/attachments/{r.json()['id']}/download", headers=people["c1"])
    assert d.status_code == 200 and d.content == PNG
    assert "attachment" in d.headers["content-disposition"]
    assert client.get(f"/api/attachments/{r.json()['id']}/download", headers=people["agent"]).status_code == 200
    assert client.get(f"/api/attachments/{r.json()['id']}/download", headers=people["c2"]).status_code == 404
    assert client.get(f"/api/attachments/{r.json()['id']}/download").status_code == 401


def test_rejected_uploads(client, people):
    t = new_ticket(client, people["c1"])
    assert upload(client, people["c1"], t["id"], "run.exe", b"MZ" + b"\x00" * 20).status_code == 415   # type
    assert upload(client, people["c1"], t["id"], "fake.png", b"MZ not a png at all").status_code == 415  # magic bytes
    assert upload(client, people["c1"], t["id"], "page.html", b"<script>1</script>").status_code == 415
    assert upload(client, people["c1"], t["id"], "empty.txt", b"").status_code == 400
    assert upload(client, people["c1"], t["id"], "big.pdf", PDF + b"x" * (1024 * 1024)).status_code == 413  # size
    assert upload(client, people["c2"], t["id"], "ok.png", PNG).status_code == 404  # someone else's ticket
    assert client.get(f"/api/tickets/{t['id']}", headers=people["c1"]).json()["attachments"] == []


# ---------- CMS / knowledge base ----------
def test_cms_publish_flow_and_public_reading(client, people):
    body = {"kind": "faq", "title": "How do refunds work?", "category": "Billing", "body": "Within 14 days.", "published": False}
    assert client.post("/api/cms/articles", headers=people["c1"], json=body).status_code == 403
    assert client.post("/api/cms/articles", json=body).status_code == 401
    created = client.post("/api/cms/articles", headers=people["agent"], json=body).json()
    assert client.get("/api/articles").json() == []                                  # draft is hidden
    assert client.get(f"/api/articles/{created['slug']}").status_code == 404
    client.put(f"/api/cms/articles/{created['id']}", headers=people["agent"], json={**body, "published": True})
    assert [a["title"] for a in client.get("/api/articles?kind=faq").json()] == ["How do refunds work?"]
    assert client.get("/api/articles?q=14 days").json()[0]["slug"] == "how-do-refunds-work"
    dup = client.post("/api/cms/articles", headers=people["agent"], json=body).json()
    assert dup["slug"] == "how-do-refunds-work-2"                                    # unique slugs
    assert client.delete(f"/api/cms/articles/{created['id']}", headers=people["agent"]).status_code == 204
    assert client.get(f"/api/articles/{created['slug']}").status_code == 404


# ---------- the whole story, end to end ----------
def test_end_to_end_journey(client):
    from conftest import login, make_user
    make_user("agent@x.com", "agent")
    make_user("admin@x.com", "admin")
    agent, admin = login(client, "agent@x.com"), login(client, "admin@x.com")

    # admin publishes an FAQ that the public can read
    client.post("/api/cms/articles", headers=admin, json={
        "kind": "faq", "title": "Where is my order?", "category": "Orders", "body": "Check My tickets.", "published": True})
    assert client.get("/api/articles?kind=faq").json()[0]["title"] == "Where is my order?"

    # a customer registers, opens a ticket and attaches a screenshot
    reg = client.post("/api/auth/register", json={"name": "Cara", "email": "cara@x.com", "password": "Passw0rd!"}).json()
    cust = {"Authorization": "Bearer " + reg["token"]}
    t = new_ticket(client, cust, "Order never arrived")
    assert upload(client, cust, t["id"], "receipt.pdf", PDF).status_code == 201

    # the agent sees it in the queue, takes it, replies and resolves it
    assert client.get("/api/stats", headers=agent).json()["unassigned"] == 1
    agent_id = client.get("/api/auth/me", headers=agent).json()["id"]
    client.patch(f"/api/tickets/{t['id']}", headers=agent, json={"assignee_id": agent_id})
    client.post(f"/api/tickets/{t['id']}/comments", headers=agent, json={"body": "Reshipping today."})
    client.patch(f"/api/tickets/{t['id']}", headers=agent, json={"status": "resolved"})

    # the customer sees the reply, replies back (which reopens it), then closes it
    view = client.get(f"/api/tickets/{t['id']}", headers=cust).json()
    assert view["status"] == "resolved" and view["comments"][0]["body"] == "Reshipping today."
    assert len(view["attachments"]) == 1
    assert client.post(f"/api/tickets/{t['id']}/comments", headers=cust, json={"body": "Thanks, one more thing"}).json()["status"] == "open"
    assert client.patch(f"/api/tickets/{t['id']}", headers=cust, json={"status": "closed"}).json()["status"] == "closed"
    assert client.post(f"/api/tickets/{t['id']}/comments", headers=cust, json={"body": "hello?"}).status_code == 409
