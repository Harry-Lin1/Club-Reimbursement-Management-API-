from decimal import Decimal
from app.auth import create_access_token

def create_claim(client, headers, budget_id, amount="25.00"):
    response = client.post(
        "/claims",
        headers=headers,
        json={
            "budget_id": budget_id,
            "amount": amount,
            "description": "Test expense",
            "receipt_url": "https://example.test/receipt",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def set_status(client, headers, claim_id, new_status):
    return client.patch(
        f"/claims/{claim_id}/status",
        headers=headers,
        json={"status": new_status},
    )


def test_signup_does_not_allow_role_escalation(client):
    elevated = client.post(
        "/auth/signup",
        json={
            "name": "New user",
            "email": "new@example.test",
            "password": "test-password",
            "role": "treasurer",
        },
    )
    assert elevated.status_code == 422

    ordinary = client.post(
        "/auth/signup",
        json={
            "name": "New user",
            "email": "new@example.test",
            "password": "test-password",
        },
    )
    assert ordinary.status_code == 200
    assert ordinary.json()["role"] == "member"


def test_claim_api_rejects_missing_invalid_and_cookie_only_auth(client):
    url = "/claims"
    assert client.get(url).status_code == 401
    assert client.get(url, headers={"Authorization": "Bearer invalid"}).status_code == 401
    assert client.get(url, cookies={"access_token": "not-a-bearer-token"}).status_code == 401


def test_member_can_only_view_and_mutate_own_eligible_claims(
    client, users, auth_headers, budget
):
    member = auth_headers("member")
    own = create_claim(client, member, budget)
    other = create_claim(
        client,
        {"Authorization": f"Bearer {__import__('app.auth', fromlist=['create_access_token']).create_access_token(users['exec'], 'exec')}"},
        budget,
    )

    listed = client.get("/claims", headers=member)
    assert listed.status_code == 200
    assert [claim["id"] for claim in listed.json()] == [own["id"]]

    assert client.get(f"/claims/{other['id']}", headers=member).status_code == 403
    assert client.get(f"/claims/{other['id']}/audit", headers=member).status_code == 403

    edit = {
        "budget_id": budget,
        "amount": "30.00",
        "description": "Updated expense",
        "receipt_url": "https://example.test/updated",
    }
    assert client.put(f"/claims/{other['id']}", headers=member, json=edit).status_code == 403
    assert client.post(f"/claims/{other['id']}/withdraw", headers=member).status_code == 403

    updated = client.put(f"/claims/{own['id']}", headers=member, json=edit)
    assert updated.status_code == 200
    assert updated.json()["amount"] == "30.00"

    withdrawn = client.post(f"/claims/{own['id']}/withdraw", headers=member)
    assert withdrawn.status_code == 200
    assert withdrawn.json()["status"] == "withdrawn"
    assert client.put(f"/claims/{own['id']}", headers=member, json=edit).status_code == 409


def test_exec_and_treasurer_can_view_all_claims_and_budget_summary(
    client, auth_headers, budget
):
    member_headers = auth_headers("member")
    first = create_claim(client, member_headers, budget)
    second = create_claim(client, member_headers, budget)

    for role in ("exec", "treasurer"):
        headers = auth_headers(role)
        claims = client.get("/claims", headers=headers)
        assert claims.status_code == 200
        assert {claim["id"] for claim in claims.json()} == {first["id"], second["id"]}

        summary = client.get("/budgets/summary?period=2026-27", headers=headers)
        assert summary.status_code == 200
        assert len(summary.json()) == 1


def test_only_treasurer_can_record_outcomes_and_transitions_are_enforced(
    client, auth_headers, budget
):
    claim = create_claim(client, auth_headers("member"), budget)

    assert set_status(client, auth_headers("member"), claim["id"], "approved").status_code == 403
    assert set_status(client, auth_headers("exec"), claim["id"], "approved").status_code == 403

    rejected = set_status(client, auth_headers("treasurer"), claim["id"], "rejected")
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    assert set_status(client, auth_headers("treasurer"), claim["id"], "paid").status_code == 409
    assert set_status(client, auth_headers("treasurer"), claim["id"], "approved").status_code == 409

    another = create_claim(client, auth_headers("member"), budget)
    assert client.post(
        f"/claims/{another['id']}/withdraw",
        headers=auth_headers("member"),
    ).status_code == 200
    assert client.post(
        f"/claims/{another['id']}/withdraw",
        headers=auth_headers("member"),
    ).status_code == 409


def test_approved_to_paid_transition_writes_audit_trail(
    client, users, auth_headers, budget
):
    claim = create_claim(client, auth_headers("member"), budget)

    approved = set_status(client, auth_headers("treasurer"), claim["id"], "approved")
    assert approved.status_code == 200
    paid = set_status(client, auth_headers("treasurer"), claim["id"], "paid")
    assert paid.status_code == 200
    assert paid.json()["status"] == "paid"

    audit = client.get(
        f"/claims/{claim['id']}/audit",
        headers=auth_headers("member"),
    )
    assert audit.status_code == 200
    entries = audit.json()
    assert [(entry["previous_status"], entry["new_status"]) for entry in entries] == [
        ("submitted", "approved"),
        ("approved", "paid"),
    ]
    assert all(entry["actor_user_id"] == users["treasurer"] for entry in entries)
    assert all(entry["changed_at"] for entry in entries)


def test_budget_summary_handles_empty_periods_and_counts_only_approved_or_paid(
    client, auth_headers, budget
):
    treasurer = auth_headers("treasurer")
    member = auth_headers("member")

    assert client.get(
        "/budgets/summary?period=2099-00",
        headers=auth_headers("exec"),
    ).json() == []

    empty = client.get("/budgets/summary?period=2026-27", headers=treasurer)
    assert empty.status_code == 200
    assert Decimal(str(empty.json()[0]["realisation"])) == Decimal("0")
    assert Decimal(str(empty.json()[0]["remaining"])) == Decimal("1000.00")

    approved = create_claim(client, member, budget, "100.00")
    paid = create_claim(client, member, budget, "50.00")
    rejected = create_claim(client, member, budget, "200.00")
    create_claim(client, member, budget, "300.00")  # Still submitted.

    assert set_status(client, treasurer, approved["id"], "approved").status_code == 200
    assert set_status(client, treasurer, paid["id"], "approved").status_code == 200
    assert set_status(client, treasurer, paid["id"], "paid").status_code == 200
    assert set_status(client, treasurer, rejected["id"], "rejected").status_code == 200

    summary = client.get("/budgets/summary?period=2026-27", headers=treasurer)
    assert summary.status_code == 200
    row = summary.json()[0]
    assert Decimal(str(row["realisation"])) == Decimal("150.00")
    assert Decimal(str(row["remaining"])) == Decimal("850.00")