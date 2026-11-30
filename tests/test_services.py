from datetime import date

import pytest
from pydantic import ValidationError

from app.jwt import create_access_token, get_current_user
from app.models import LeadAnalysis
from app.services import analyze_lead
from app.user_models import UserDB


# ============================================================
# Funkcje pomocnicze
# ============================================================

def make_headers(username, role, user_id):
    token = create_access_token({
        "sub": username,
        "role": role,
        "user_id": user_id
    })

    return {"Authorization": f"Bearer {token}"}


def create_lead(client, headers, name="Anna", email="anna@example.com",
                message="Potrzebuję strony internetowej"):
    return client.post(
        "/leads",
        headers=headers,
        json={
            "name": name,
            "email": email,
            "message": message
        }
    )


# ============================================================
# Analiza leadĂłw
# ============================================================

def test_analyze_lead_detects_category_and_high_priority():
    result = analyze_lead(
        "Potrzebuję sklepu internetowego pilnie"
    )

    assert result.category == "sklep internetowy"
    assert result.priority == "high"


def test_analyze_lead_adds_score_for_long_message():
    result = analyze_lead(
        "Potrzebuję nowoczesnej strony internetowej dla mojej firmy firmowej"
    )

    assert result.score == 15


def test_analyze_lead_detects_normal_priority():
    result = analyze_lead(
        "Potrzebuję strony internetowej"
    )

    assert result.category == "strona internetowa"
    assert result.priority == "normal"


def test_lead_analysis_rejects_invalid_priority():
    with pytest.raises(ValidationError):
        LeadAnalysis(
            category="inne",
            priority="bardzo pilne"
        )


def test_analyze_lead_calculates_lead_level():
    result = analyze_lead(
        "Potrzebuję pilnie nowoczesnego sklepu internetowego dla mojej firmy"
    )

    assert result.score == 55
    assert result.lead_level == "high"


# ============================================================
# Tworzenie leadĂłw
# ============================================================

def test_create_lead_endpoint(client, auth_headers):
    response = create_lead(
        client,
        auth_headers,
        name="Anna Nowak"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["lead"]["name"] == "Anna Nowak"
    assert data["analysis"]["category"] == "strona internetowa"
    assert data["analysis"]["priority"] == "normal"


def test_create_lead_saves_score_and_lead_level(client, auth_headers):
    response = create_lead(
        client,
        auth_headers,
        message=(
            "Potrzebuję pilnie nowoczesnego sklepu "
            "internetowego dla mojej firmy"
        )
    )

    assert response.status_code == 200

    leads_response = client.get("/leads", headers=auth_headers)

    assert leads_response.status_code == 200

    leads = leads_response.json()

    assert len(leads) == 1
    assert leads[0]["score"] == 55
    assert leads[0]["lead_level"] == "high"


def test_new_lead_is_assigned_to_creating_user(client):
    headers = make_headers("testuser", "user", 2)

    response = create_lead(client, headers)

    assert response.status_code == 200

    leads_response = client.get("/leads", headers=headers)

    assert leads_response.status_code == 200
    assert len(leads_response.json()) == 1


# ============================================================
# Pobieranie i filtrowanie leadĂłw
# ============================================================

def test_get_leads_endpoint(client, auth_headers):
    response = client.get("/leads", headers=auth_headers)

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_get_leads_filters_by_priority(client, auth_headers):
    create_lead(
        client,
        auth_headers,
        name="Jan Kowalski",
        email="jan@example.com",
        message="Potrzebuję sklepu internetowego pilnie"
    )

    response = client.get(
        "/leads?priority=high",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["priority"] == "high"


def test_get_leads_rejects_invalid_priority(client, auth_headers):
    response = client.get(
        "/leads?priority=xyz",
        headers=auth_headers
    )

    assert response.status_code == 422


def test_get_leads_filters_by_priority_and_category(client, auth_headers):
    create_lead(
        client,
        auth_headers,
        name="Jan Kowalski",
        email="jan@example.com",
        message="Potrzebuję sklepu internetowego pilnie"
    )

    create_lead(
        client,
        auth_headers,
        name="Anna Nowak",
        email="anna@example.com",
        message="Potrzebuję strony internetowej"
    )

    response = client.get(
        "/leads?priority=high&category=sklep%20internetowy",
        headers=auth_headers
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["name"] == "Jan Kowalski"
    assert data[0]["priority"] == "high"
    assert data[0]["category"] == "sklep internetowy"


def test_get_leads_supports_pagination(client, auth_headers):
    create_lead(client, auth_headers, "Jan", "jan@example.com",
                "Potrzebuję sklepu internetowego pilnie")
    create_lead(client, auth_headers, "Anna", "anna@example.com",
                "Potrzebuję strony internetowej")
    create_lead(client, auth_headers, "Piotr", "piotr@example.com",
                "Potrzebuję aplikacji mobilnej")

    response = client.get(
        "/leads?limit=2&offset=0",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_get_leads_rejects_invalid_limit(client, auth_headers):
    response = client.get("/leads?limit=0", headers=auth_headers)

    assert response.status_code == 422


def test_get_leads_rejects_invalid_offset(client, auth_headers):
    response = client.get("/leads?offset=-1", headers=auth_headers)

    assert response.status_code == 422


def test_filter_leads_by_search(client, auth_headers):
    create_lead(
        client, auth_headers, "Anna", "anna@example.com",
        "Potrzebuję sklepu internetowego"
    )
    create_lead(
        client, auth_headers, "Piotr", "piotr@example.com",
        "Potrzebuję strony internetowej"
    )

    response = client.get("/leads?search=sklep", headers=auth_headers)

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Anna"


def test_sort_leads_by_newest(client, auth_headers):
    create_lead(client, auth_headers, "Anna", "anna@example.com")
    create_lead(client, auth_headers, "Piotr", "piotr@example.com")

    response = client.get("/leads?sort=newest", headers=auth_headers)

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2
    assert data[0]["name"] == "Piotr"
    assert data[1]["name"] == "Anna"


def test_sort_leads_by_oldest(client, auth_headers):
    create_lead(client, auth_headers, "Anna", "anna@example.com")
    create_lead(client, auth_headers, "Piotr", "piotr@example.com")

    response = client.get("/leads?sort=oldest", headers=auth_headers)

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2
    assert data[0]["name"] == "Anna"
    assert data[1]["name"] == "Piotr"


def test_invalid_category(client, auth_headers):
    response = client.get(
        "/leads?category=nieistniejaca",
        headers=auth_headers
    )

    assert response.status_code == 422


def test_search_too_short(client, auth_headers):
    response = client.get("/leads?search=a", headers=auth_headers)

    assert response.status_code == 422


def test_invalid_sort(client, auth_headers):
    response = client.get("/leads?sort=invalid", headers=auth_headers)

    assert response.status_code == 422


def test_search_lead_by_name(client, auth_headers):
    create_lead(
        client, auth_headers, "Anna Kowalska", "anna@example.com"
    )

    response = client.get("/leads?search=Anna", headers=auth_headers)

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Anna Kowalska"


def test_search_lead_by_email(client, auth_headers):
    create_lead(
        client, auth_headers, "Piotr Nowak", "piotr@example.com",
        "ChcÄ™ aplikacjÄ™ mobilnÄ…"
    )

    response = client.get(
        "/leads?search=piotr@example.com",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["email"] == "piotr@example.com"


def test_search_lead_is_case_insensitive(client, auth_headers):
    create_lead(
        client, auth_headers, "Anna Kowalska", "anna@example.com"
    )

    response = client.get("/leads?search=ANNA", headers=auth_headers)

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Anna Kowalska"


def test_search_with_priority_filter(client, auth_headers):
    create_lead(
        client, auth_headers, "Anna", "anna@example.com",
        "Potrzebuję sklepu internetowego pilnie"
    )
    create_lead(
        client, auth_headers, "Piotr", "piotr@example.com",
        "Potrzebuję sklepu internetowego"
    )

    response = client.get(
        "/leads?search=sklep&priority=high",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Anna"


def test_search_with_category_filter(client, auth_headers):
    create_lead(
        client, auth_headers, "Anna", "anna@example.com",
        "Potrzebuję sklepu internetowego"
    )
    create_lead(
        client, auth_headers, "Piotr", "piotr@example.com",
        "Potrzebuję strony internetowej"
    )

    response = client.get(
        "/leads?search=Potrzebuję&category=sklep%20internetowy",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Anna"


# ============================================================
# Filtrowanie po datach
# ============================================================

def test_filter_leads_by_created_from(client, auth_headers):
    create_lead(client, auth_headers, "Anna", "anna@example.com")
    create_lead(client, auth_headers, "Piotr", "piotr@example.com")

    response = client.get(
        "/leads?created_from=2026-09-24",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_filter_leads_by_created_to(client, auth_headers):
    create_lead(client, auth_headers, "Kasia", "kasia@example.com")
    create_lead(client, auth_headers, "Marek", "marek@example.com")

    today = date.today()

    response = client.get(
        f"/leads?created_to={today}",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_filter_leads_by_created_date_range(client, auth_headers):
    create_lead(client, auth_headers, "Ola", "ola@example.com")
    create_lead(client, auth_headers, "Tomek", "tomek@example.com")

    today = date.today()

    response = client.get(
        f"/leads?created_from={today}&created_to={today}",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_invalid_created_from(client, auth_headers):
    response = client.get(
        "/leads?created_from=abc",
        headers=auth_headers
    )

    assert response.status_code == 422


def test_invalid_created_to(client, auth_headers):
    response = client.get(
        "/leads?created_to=abc",
        headers=auth_headers
    )

    assert response.status_code == 422


def test_invalid_created_date_range(client, auth_headers):
    response = client.get(
        "/leads?created_from=2026-09-25&created_to=2026-09-24",
        headers=auth_headers
    )

    assert response.status_code == 422


# ============================================================
# Pobieranie pojedynczego leada
# ============================================================

def test_get_lead_by_id(client, auth_headers):
    create_lead(
        client, auth_headers, "Jan Kowalski", "jan@example.com",
        "Potrzebuję sklepu internetowego pilnie"
    )

    response = client.get("/leads/1", headers=auth_headers)

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == 1
    assert data["name"] == "Jan Kowalski"
    assert data["category"] == "sklep internetowy"
    assert data["priority"] == "high"


def test_get_lead_by_id_returns_404_for_missing_lead(
    client,
    auth_headers
):
    response = client.get("/leads/999", headers=auth_headers)

    assert response.status_code == 404
    assert response.json()["detail"] == "Lead nie został znaleziony"


# ============================================================
# Izolacja danych uĹĽytkownikĂłw
# ============================================================

def test_user_sees_only_own_leads(client, auth_headers):
    create_lead(
        client, auth_headers, "Lead Eweliny", "ewelina@example.com"
    )

    user_headers = make_headers("testuser", "user", 2)

    create_lead(
        client, user_headers, "Lead uĹĽytkownika", "user@example.com"
    )

    admin_response = client.get("/leads", headers=auth_headers)
    user_response = client.get("/leads", headers=user_headers)

    assert admin_response.status_code == 200
    assert user_response.status_code == 200

    assert len(admin_response.json()) == 2
    assert len(user_response.json()) == 1
    assert user_response.json()[0]["name"] == "Lead uĹĽytkownika"


def test_user_cannot_get_another_users_lead(client, auth_headers):
    create_lead(
        client, auth_headers, "Lead Eweliny", "ewelina@example.com"
    )

    user_headers = make_headers("testuser", "user", 2)

    response = client.get("/leads/1", headers=user_headers)

    assert response.status_code == 404


def test_user_cannot_update_another_users_lead(client, auth_headers):
    create_lead(
        client, auth_headers, "Lead Eweliny", "ewelina@example.com"
    )

    user_headers = make_headers("testuser", "user", 2)

    response = client.put(
        "/leads/1",
        headers=user_headers,
        json={
            "name": "Zmodyfikowany",
            "email": "new@example.com",
            "message": "Nowa strona internetowa"
        }
    )

    assert response.status_code == 404


def test_user_cannot_change_another_users_lead_status(
    client,
    auth_headers
):
    create_lead(
        client, auth_headers, "Lead Eweliny", "ewelina@example.com"
    )

    user_headers = make_headers("testuser", "user", 2)

    response = client.patch(
        "/leads/1/status",
        headers=user_headers,
        json={"status": "contacted"}
    )

    assert response.status_code == 404


def test_admin_can_see_all_users_leads(client, auth_headers):
    create_lead(
        client, auth_headers, "Lead Eweliny", "ewelina@example.com"
    )

    user_headers = make_headers("testuser", "user", 2)

    create_lead(
        client, user_headers, "Lead uĹĽytkownika", "user@example.com"
    )

    response = client.get("/leads", headers=auth_headers)

    assert response.status_code == 200
    assert len(response.json()) == 2


# ============================================================
# Usuwanie leadĂłw
# ============================================================

def test_delete_lead(client, auth_headers):
    create_lead(
        client, auth_headers, "Piotr Testowy", "piotr@example.com"
    )

    response = client.delete("/leads/1", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["message"] == "Lead został usunięty"

    get_response = client.get("/leads/1", headers=auth_headers)

    assert get_response.status_code == 404


def test_delete_lead_returns_404_for_missing_lead(
    client,
    auth_headers
):
    response = client.delete("/leads/999", headers=auth_headers)

    assert response.status_code == 404
    assert response.json()["detail"] == "Lead nie został znaleziony"


def test_user_can_delete_own_lead(client):
    headers = make_headers("new_registration_user", "user", 2)

    create_response = create_lead(client, headers)

    assert create_response.status_code == 200

    lead_id = get_lead_id(client, headers, "anna@example.com")

    response = client.delete(
        f"/leads/{lead_id}",
        headers=headers
    )

    assert response.status_code == 200


def test_sales_can_delete_own_lead(client):
    headers = make_headers("sales", "sales", 3)

    create_response = create_lead(client, headers)

    assert create_response.status_code == 200

    lead_id = get_lead_id(client, headers, "anna@example.com")

    response = client.delete(
        f"/leads/{lead_id}",
        headers=headers
    )

    assert response.status_code == 200


def test_user_cannot_delete_another_users_lead(client, auth_headers):
    create_lead(
        client, auth_headers, "Lead Eweliny", "ewelina@example.com"
    )

    user_headers = make_headers("testuser", "user", 2)

    response = client.delete("/leads/1", headers=user_headers)

    assert response.status_code == 404


# ============================================================
# Edycja leadĂłw
# ============================================================

def test_update_lead(client, auth_headers):
    create_lead(
        client, auth_headers, "Anna Testowa", "anna@example.com"
    )

    response = client.put(
        "/leads/1",
        headers=auth_headers,
        json={
            "name": "Anna Kowalska",
            "email": "anna@example.com",
            "message": "Potrzebuję sklepu internetowego pilnie"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["name"] == "Anna Kowalska"
    assert data["email"] == "anna@example.com"
    assert data["message"] == "Potrzebuję sklepu internetowego pilnie"
    assert data["category"] == "sklep internetowy"
    assert data["priority"] == "high"
    assert data["score"] == 50
    assert data["lead_level"] == "high"


def test_update_lead_returns_404_for_missing_lead(
    client,
    auth_headers
):
    response = client.put(
        "/leads/999",
        headers=auth_headers,
        json={
            "name": "Anna Kowalska",
            "email": "anna@example.com",
            "message": "Potrzebuję sklepu internetowego"
        }
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Lead nie został znaleziony"


# ============================================================
# Statystyki
# ============================================================

def test_get_stats(client, auth_headers):
    create_lead(
        client, auth_headers, "Anna", "anna@example.com",
        "Potrzebuję sklepu internetowego pilnie"
    )
    create_lead(
        client, auth_headers, "Piotr", "piotr@example.com",
        "Potrzebuję strony internetowej"
    )

    response = client.get("/stats", headers=auth_headers)

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2
    assert data["high_priority"] == 1
    assert data["normal_priority"] == 1
    assert data["categories"]["sklep internetowy"] == 1
    assert data["categories"]["strona internetowa"] == 1


def test_get_stats_allows_user_role(client):
    headers = make_headers("testuser", "user", 2)

    create_lead(client, headers)

    response = client.get("/stats", headers=headers)

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_user_stats_include_only_own_leads(client, auth_headers):
    create_lead(client, auth_headers, "Lead Eweliny", "ewelina@example.com")

    user_headers = make_headers("testuser", "user", 2)

    create_lead(client, user_headers, "Aktywny lead", "user@example.com")
    create_lead(
        client, user_headers, "Lead do usuni?cia", "pending@example.com"
    )

    pending_lead_id = get_lead_id(
        client, user_headers, "pending@example.com"
    )

    deletion_response = client.delete(
        f"/leads/{pending_lead_id}",
        headers=user_headers
    )
    assert deletion_response.status_code == 200

    response = client.get("/stats", headers=user_headers)

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_admin_stats_include_all_leads(client, auth_headers):
    create_lead(client, auth_headers, "Lead Eweliny", "ewelina@example.com")

    user_headers = make_headers("testuser", "user", 2)

    create_lead(client, user_headers, "Lead uĹĽytkownika", "user@example.com")

    response = client.get("/stats", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["total"] == 2


# ============================================================
# Statusy leadĂłw
# ============================================================

def test_update_lead_status(client, auth_headers):
    create_lead(client, auth_headers)

    response = client.patch(
        "/leads/1/status",
        json={"status": "contacted"},
        headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json()["status"] == "contacted"


def test_invalid_lead_status(client, auth_headers):
    create_lead(client, auth_headers)

    response = client.patch(
        "/leads/1/status",
        json={"status": "xyz"},
        headers=auth_headers
    )

    assert response.status_code == 422


def test_update_lead_status_rejects_invalid_status(
    client,
    auth_headers
):
    create_lead(client, auth_headers)

    response = client.patch(
        "/leads/1/status",
        json={"status": "invalid"},
        headers=auth_headers
    )

    assert response.status_code == 422


def test_update_status_for_missing_lead(client, auth_headers):
    response = client.patch(
        "/leads/9999/status",
        json={"status": "contacted"},
        headers=auth_headers
    )

    assert response.status_code == 404


# ============================================================
# Rejestracja i logowanie
# ============================================================

def test_register_user(client):
    response = client.post(
        "/register",
        json={
            "username": "new_registration_user",
            "password": "Test1234"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["username"] == "new_registration_user"
    assert data["message"] == "Użytkownik został utworzony"


def test_register_existing_user(client):
    client.post(
        "/register",
        json={
            "username": "duplicate_registration_user",
            "password": "Test1234"
        }
    )

    response = client.post(
    "/register",
    json={
        "username": "duplicate_registration_user",
        "password": "Test1234"
    }
)

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Użytkownik o tej nazwie już istnieje"
    )


def test_register_rejects_short_password(client):
    response = client.post(
        "/register",
        json={
            "username": "testuser",
            "password": "Test12"
        }
    )

    assert response.status_code == 422


def test_register_rejects_short_username(client):
    response = client.post(
        "/register",
        json={
            "username": "ab",
            "password": "Test1234"
        }
    )

    assert response.status_code == 422


def test_login_user(client):
    client.post(
        "/register",
        json={
            "username": "loginuser",
            "password": "Test1234"
        }
    )

    response = client.post(
        "/login",
        json={
            "username": "loginuser",
            "password": "Test1234"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["username"] == "loginuser"
    assert data["message"] == "Logowanie zakończone pomyślnie"
    assert "access_token" in data
    assert isinstance(data["access_token"], str)


def test_login_with_wrong_password(client):
    client.post(
        "/register",
        json={
            "username": "wrongpassworduser",
            "password": "Test1234"
        }
    )

    response = client.post(
        "/login",
        json={
            "username": "wrongpassworduser",
            "password": "ZleHaslo"
        }
    )

    assert response.status_code == 401


def test_login_with_unknown_user(client):
    response = client.post(
        "/login",
        json={
            "username": "nieistniejacy",
            "password": "Test1234"
        }
    )

    assert response.status_code == 401


# ============================================================
# Tokeny JWT
# ============================================================

def test_create_access_token():
    token = create_access_token({"sub": "admin"})

    assert token is not None
    assert isinstance(token, str)


def test_get_current_user():
    token = create_access_token({
        "sub": "ewelina",
        "role": "admin",
        "user_id": 1
    })

    user = get_current_user(token)

    assert user["username"] == "ewelina"
    assert user["role"] == "admin"
    assert user["id"] == 1


# ============================================================
# Notatki do leadĂłw
# ============================================================

def test_sales_can_create_lead_note(client):
    headers = make_headers("sales", "sales", 3)

    create_response = create_lead(client, headers)

    assert create_response.status_code == 200

    lead_id = get_lead_id(client, headers, "anna@example.com")

    note_response = client.post(
        f"/leads/{lead_id}/notes",
        json={
            "content": "Klient zainteresowany. Oddzwonić jutro."
        },
        headers=headers
    )

    assert note_response.status_code == 200

    data = note_response.json()

    assert data["message"] == "Notatka została dodana"
    assert data["note"]["lead_id"] == lead_id
    assert data["note"]["content"] == (
        "Klient zainteresowany. Oddzwonić jutro."
    )


def test_user_can_create_own_lead_note(client):
    headers = make_headers("testuser", "user", 2)

    create_response = create_lead(client, headers)

    lead_id = get_lead_id(client, headers, "anna@example.com")

    response = client.post(
        f"/leads/{lead_id}/notes",
        json={"content": "Moja notatka"},
        headers=headers
    )

    assert response.status_code == 200
    assert response.json()["note"]["content"] == "Moja notatka"


def test_user_cannot_create_note_for_another_users_lead(
    client,
    auth_headers
):
    create_lead(client, auth_headers)

    user_headers = make_headers("testuser", "user", 2)

    response = client.post(
        "/leads/1/notes",
        json={"content": "PrĂłba dodania notatki"},
        headers=user_headers
    )

    assert response.status_code == 404


def test_admin_can_create_lead_note(client, auth_headers):
    create_lead(client, auth_headers)

    response = client.post(
        "/leads/1/notes",
        json={"content": "Admin dodał notatkę do leada."},
        headers=auth_headers
    )

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Notatka została dodana"
    assert data["note"]["lead_id"] == 1
    assert data["note"]["content"] == (
        "Admin dodał notatkę do leada."
    )


def test_empty_lead_note_is_rejected(client, auth_headers):
    response = client.post(
        "/leads/1/notes",
        json={"content": ""},
        headers=auth_headers
    )

    assert response.status_code == 422


def test_create_note_for_nonexistent_lead(client, auth_headers):
    response = client.post(
        "/leads/999999/notes",
        json={"content": "Notatka do nieistniejącego leada"},
        headers=auth_headers
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Lead nie został znaleziony"


def test_sales_can_get_lead_notes(client):
    headers = make_headers("sales", "sales", 3)

    create_response = create_lead(client, headers, "Kasia", "kasia@example.com")

    lead_id = get_lead_id(client, headers, "kasia@example.com")

    client.post(
        f"/leads/{lead_id}/notes",
        json={"content": "Pierwsza notatka do klienta."},
        headers=headers
    )

    response = client.get(
        f"/leads/{lead_id}/notes",
        headers=headers
    )

    assert response.status_code == 200

    data = response.json()

    assert data["lead_id"] == lead_id
    assert len(data["notes"]) == 1
    assert data["notes"][0]["content"] == (
        "Pierwsza notatka do klienta."
    )


def test_user_can_get_own_lead_notes(client):
    headers = make_headers("testuser", "user", 2)

    create_response = create_lead(client, headers)

    lead_id = get_lead_id(client, headers, "anna@example.com")

    client.post(
        f"/leads/{lead_id}/notes",
        json={"content": "Notatka uĹĽytkownika"},
        headers=headers
    )

    response = client.get(
        f"/leads/{lead_id}/notes",
        headers=headers
    )

    assert response.status_code == 200
    assert len(response.json()["notes"]) == 1


def test_user_cannot_get_another_users_lead_notes(
    client,
    auth_headers
):
    create_lead(client, auth_headers)

    user_headers = make_headers("testuser", "user", 2)

    response = client.get(
        "/leads/1/notes",
        headers=user_headers
    )

    assert response.status_code == 404


def test_admin_can_get_lead_notes(client, auth_headers):
    create_lead(client, auth_headers)

    client.post(
        "/leads/1/notes",
        json={"content": "Pierwsza notatka."},
        headers=auth_headers
    )

    client.post(
        "/leads/1/notes",
        json={"content": "Druga notatka."},
        headers=auth_headers
    )

    response = client.get(
        "/leads/1/notes",
        headers=auth_headers
    )

    assert response.status_code == 200

    data = response.json()

    assert data["lead_id"] == 1
    assert len(data["notes"]) == 2
    assert data["notes"][0]["content"] == "Pierwsza notatka."
    assert data["notes"][1]["content"] == "Druga notatka."


# ============================================================
# Historia leadĂłw
# ============================================================

def test_create_lead_creates_history(client, auth_headers):
    response = create_lead(
        client,
        auth_headers,
        "Historia",
        "historia@example.com"
    )

    assert response.status_code == 200

    lead_id = get_lead_id(client, auth_headers, "historia@example.com")

    history_response = client.get(
        f"/leads/{lead_id}/history",
        headers=auth_headers
    )

    assert history_response.status_code == 200

    data = history_response.json()

    assert data["lead_id"] == lead_id
    assert len(data["history"]) >= 1
    assert data["history"][0]["action"] == "created"
    assert data["history"][0]["details"] == "Lead został utworzony"


def test_user_can_get_own_lead_history(client):
    headers = make_headers("testuser", "user", 2)

    create_response = create_lead(client, headers)

    lead_id = get_lead_id(client, headers, "anna@example.com")

    response = client.get(
        f"/leads/{lead_id}/history",
        headers=headers
    )

    assert response.status_code == 200
    assert response.json()["lead_id"] == lead_id


def test_user_cannot_get_another_users_lead_history(
    client,
    auth_headers
):
    create_lead(client, auth_headers)

    user_headers = make_headers("testuser", "user", 2)

    response = client.get(
        "/leads/1/history",
        headers=user_headers
    )

    assert response.status_code == 404


def get_lead_id(client, headers, email):
    response = client.get("/leads", headers=headers)

    assert response.status_code == 200

    lead = next(
        lead for lead in response.json()
        if lead["email"] == email
    )

    return lead["id"]


def test_role_change_is_applied_to_existing_token(client, db, auth_headers):
    # Przygotowanie leadów należących do dwóch użytkowników.
    user_headers = make_headers("testuser", "user", 2)

    create_lead(
        client,
        auth_headers,
        "Lead administratora",
        "admin@example.com"
    )

    create_lead(
        client,
        user_headers,
        "Lead użytkownika",
        "user@example.com"
    )

    # Zmiana roli użytkownika bez wydawania nowego tokenu.
    user = db.query(UserDB).filter(UserDB.id == 2).first()
    user.role = "admin"
    db.commit()

    # Użycie starego tokenu z pierwotną rolą "user".
    response = client.get("/leads", headers=user_headers)

    assert response.status_code == 200
    assert len(response.json()) == 2

# TESTY ZG?OSZE? USUNI?CIA KLIENT?W

# ============================================================
# TESTY ZG?OSZE? USUNI?CIA KLIENT?W
# ============================================================

def test_user_can_request_deletion_of_own_lead(client):
    headers = make_headers("testuser", "user", 2)
    create_response = create_lead(
        client, headers, "Klient do usuni?cia", "usunac@example.com"
    )
    assert create_response.status_code == 200

    lead_id = get_lead_id(client, headers, "usunac@example.com")
    response = client.delete(f"/leads/{lead_id}", headers=headers)

    assert response.status_code == 200
    assert "zg?oszenie" in response.json()["message"].lower()


def test_deletion_request_hides_lead_from_user_and_shows_it_to_admin(
    client, auth_headers
):
    user_headers = make_headers("testuser", "user", 2)
    create_response = create_lead(
        client, user_headers, "Klient oczekuj?cy", "oczekuje@example.com"
    )
    assert create_response.status_code == 200

    lead_id = get_lead_id(client, user_headers, "oczekuje@example.com")
    delete_response = client.delete(
        f"/leads/{lead_id}", headers=user_headers
    )
    assert delete_response.status_code == 200

    user_leads = client.get("/leads", headers=user_headers)
    assert user_leads.status_code == 200
    assert all(lead["id"] != lead_id for lead in user_leads.json())

    admin_requests = client.get(
        "/admin/deletion-requests", headers=auth_headers
    )
    assert admin_requests.status_code == 200
    assert any(lead["id"] == lead_id for lead in admin_requests.json())


def test_admin_can_approve_deletion_request(client, auth_headers):
    user_headers = make_headers("testuser", "user", 2)
    create_response = create_lead(
        client, user_headers, "Klient do zatwierdzenia", "zatwierdz@example.com"
    )
    assert create_response.status_code == 200

    lead_id = get_lead_id(client, user_headers, "zatwierdz@example.com")
    request_response = client.delete(
        f"/leads/{lead_id}", headers=user_headers
    )
    assert request_response.status_code == 200

    approval = client.post(
        f"/admin/deletion-requests/{lead_id}/approve",
        headers=auth_headers
    )
    assert approval.status_code == 200

    lead_response = client.get(
        f"/leads/{lead_id}", headers=auth_headers
    )
    assert lead_response.status_code == 404


def test_admin_can_reject_deletion_request(client, auth_headers):
    user_headers = make_headers("testuser", "user", 2)
    create_response = create_lead(
        client, user_headers, "Klient po odrzuceniu", "odrzuc@example.com"
    )
    assert create_response.status_code == 200

    lead_id = get_lead_id(client, user_headers, "odrzuc@example.com")
    request_response = client.delete(
        f"/leads/{lead_id}", headers=user_headers
    )
    assert request_response.status_code == 200

    rejection = client.post(
        f"/admin/deletion-requests/{lead_id}/reject",
        headers=auth_headers
    )
    assert rejection.status_code == 200

    user_leads = client.get("/leads", headers=user_headers)
    assert user_leads.status_code == 200
    assert any(lead["id"] == lead_id for lead in user_leads.json())




# TESTY BLOKADY OPERACJI ADMINISTRACYJNYCH DLA ZWYK?EGO U?YTKOWNIKA

def test_user_cannot_view_deletion_requests(client):
    user_headers = make_headers("testuser", "user", 2)

    response = client.get(
        "/admin/deletion-requests",
        headers=user_headers
    )

    assert response.status_code == 403


def test_user_cannot_approve_deletion_request(client):
    user_headers = make_headers("testuser", "user", 2)

    create_response = create_lead(
        client, user_headers, "Klient testowy", "test_approve@example.com"
    )
    assert create_response.status_code == 200

    lead_id = get_lead_id(client, user_headers, "test_approve@example.com")

    request_response = client.delete(
        f"/leads/{lead_id}",
        headers=user_headers
    )
    assert request_response.status_code == 200

    response = client.post(
        f"/admin/deletion-requests/{lead_id}/approve",
        headers=user_headers
    )

    assert response.status_code == 403


def test_user_cannot_reject_deletion_request(client):
    user_headers = make_headers("testuser", "user", 2)

    create_response = create_lead(
        client, user_headers, "Klient testowy", "test_reject@example.com"
    )
    assert create_response.status_code == 200

    lead_id = get_lead_id(client, user_headers, "test_reject@example.com")

    request_response = client.delete(
        f"/leads/{lead_id}",
        headers=user_headers
    )
    assert request_response.status_code == 200

    response = client.post(
        f"/admin/deletion-requests/{lead_id}/reject",
        headers=user_headers
    )

    assert response.status_code == 403


def test_login_rate_limit(client):
    """Sprawdza blokowanie sz?stej pr?by logowania w ci?gu 5 minut."""
    dane_logowania = {
        "username": "nieistniejacy",
        "password": "NiepoprawneHaslo123"
    }

    for _ in range(5):
        response = client.post("/login", json=dane_logowania)
        assert response.status_code == 401

    response = client.post("/login", json=dane_logowania)
    assert response.status_code == 429


def test_get_client_ip_from_forwarded_header():
    """Sprawdza odczytywanie pierwszego adresu IP z nag??wka Render."""
    from main import get_client_ip
    from starlette.requests import Request

    scope = {
        "type": "http",
        "headers": [
            (b"x-forwarded-for", b"203.0.113.10, 10.0.0.1")
        ],
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
        "method": "GET",
        "scheme": "http",
        "path": "/",
        "query_string": b"",
        "http_version": "1.1"
    }

    request = Request(scope)

    assert get_client_ip(request) == "203.0.113.10"



def test_password_hash_uses_bcrypt_sha256():
    """Sprawdza nowe hashowanie i obs?ug? d?ugich hase?."""
    from app.security import hash_password, verify_password

    password = "A" * 100
    password_hash = hash_password(password)

    assert password_hash.startswith("$bcrypt-sha256$")
    assert verify_password(password, password_hash)
    assert not verify_password(password[:72], password_hash)


def test_legacy_bcrypt_password_remains_valid():
    """Sprawdza zgodno?? z has?ami zapisanymi wcze?niej jako bcrypt."""
    from passlib.hash import bcrypt
    from app.security import verify_password

    old_password = "StareHaslo123!"
    old_hash = bcrypt.hash(old_password)

    assert verify_password(old_password, old_hash)
    assert not verify_password("InneHaslo123!", old_hash)
