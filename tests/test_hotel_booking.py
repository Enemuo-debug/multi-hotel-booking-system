import pytest

from hotel_booking import db, create_app


@pytest.fixture()
def app():
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SECRET_KEY": "test-secret",
        }
    )
    with app.app_context():
        db.create_all()
        yield app


@pytest.fixture()
def client(app):
    return app.test_client()


def register(client, email, password="password123", role="user"):
    response = client.post("/auth/register", json={"email": email, "password": password, "role": role})
    assert response.status_code == 201
    return response.get_json()


def auth_header(token):
    return {"Authorization": f"Bearer {token}"}


def create_catalog(client, admin_token, rooms=1):
    hotel = client.post(
        "/hotels",
        json={"name": "Harbor Hotel", "address": "100 Main St"},
        headers=auth_header(admin_token),
    )
    assert hotel.status_code == 201
    room_type = client.post(
        "/room-types",
        json={"hotel_id": hotel.get_json()["id"], "name": "Queen", "capacity": 2, "nightly_price_cents": 12500},
        headers=auth_header(admin_token),
    )
    assert room_type.status_code == 201
    for index in range(rooms):
        response = client.post(
            "/rooms",
            json={"hotel_id": hotel.get_json()["id"], "room_type_id": room_type.get_json()["id"], "number": f"10{index}"},
            headers=auth_header(admin_token),
        )
        assert response.status_code == 201
    return hotel.get_json(), room_type.get_json()


def test_first_user_can_bootstrap_admin_and_later_users_cannot(client):
    admin = register(client, "owner@example.com", role="admin")
    user = register(client, "guest@example.com", role="admin")

    assert admin["user"]["role"] == "admin"
    assert user["user"]["role"] == "user"


def test_admin_can_manage_hotel_room_types_and_rooms(client):
    admin = register(client, "owner@example.com", role="admin")
    hotel, room_type = create_catalog(client, admin["token"], rooms=2)

    rooms = client.get(f"/rooms?hotel_id={hotel['id']}")
    assert rooms.status_code == 200
    assert len(rooms.get_json()) == 2

    updated = client.put(
        f"/room-types/{room_type['id']}",
        json={"nightly_price_cents": 13900},
        headers=auth_header(admin["token"]),
    )
    assert updated.status_code == 200
    assert updated.get_json()["nightly_price_cents"] == 13900


def test_regular_user_cannot_create_rooms(client):
    register(client, "owner@example.com", role="admin")
    user = register(client, "guest@example.com")

    response = client.post(
        "/hotels",
        json={"name": "Blocked", "address": "Nope"},
        headers=auth_header(user["token"]),
    )

    assert response.status_code == 403


def test_availability_and_booking_prevent_overbooking(client):
    admin = register(client, "owner@example.com", role="admin")
    user = register(client, "guest@example.com")
    hotel, room_type = create_catalog(client, admin["token"], rooms=1)

    available = client.get(
        f"/availability?hotel_id={hotel['id']}&room_type_id={room_type['id']}&start_date=2026-06-01&end_date=2026-06-03&guests=2"
    )
    assert available.status_code == 200
    assert available.get_json()["available_rooms"] == 1

    first_booking = client.post(
        "/bookings",
        json={
            "hotel_id": hotel["id"],
            "room_type_id": room_type["id"],
            "start_date": "2026-06-01",
            "end_date": "2026-06-03",
            "guests": 2,
        },
        headers=auth_header(user["token"]),
    )
    assert first_booking.status_code == 201

    second_booking = client.post(
        "/bookings",
        json={
            "hotel_id": hotel["id"],
            "room_type_id": room_type["id"],
            "start_date": "2026-06-02",
            "end_date": "2026-06-04",
            "guests": 2,
        },
        headers=auth_header(user["token"]),
    )
    assert second_booking.status_code == 409


def test_booking_validates_capacity_and_date_range(client):
    admin = register(client, "owner@example.com", role="admin")
    user = register(client, "guest@example.com")
    hotel, room_type = create_catalog(client, admin["token"], rooms=1)

    too_many_guests = client.post(
        "/bookings",
        json={
            "hotel_id": hotel["id"],
            "room_type_id": room_type["id"],
            "start_date": "2026-06-01",
            "end_date": "2026-06-02",
            "guests": 3,
        },
        headers=auth_header(user["token"]),
    )
    assert too_many_guests.status_code == 409

    bad_dates = client.post(
        "/bookings",
        json={
            "hotel_id": hotel["id"],
            "room_type_id": room_type["id"],
            "start_date": "2026-06-02",
            "end_date": "2026-06-02",
            "guests": 1,
        },
        headers=auth_header(user["token"]),
    )
    assert bad_dates.status_code == 400
