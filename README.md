# Multi Hotel Booking System

MVP backend for a hotel booking platform. It includes:

- Relational models for users, hotels, room types, rooms, and bookings.
- JWT authentication with bcrypt password hashing.
- Admin-only endpoints for hotel, room type, and room management.
- Availability checks by date range, room type, capacity, and current bookings.
- Booking creation with validation and overbooking protection.

## Quick Start

```bash
python -m venv .venv
. .venv/Scripts/activate
pip install -r requirements.txt
flask --app hotel_booking:create_app init-db
flask --app hotel_booking:create_app run
```

For Unix shells, activate the virtual environment with `. .venv/bin/activate`.

## Tests

```bash
pip install -r requirements.txt
pytest
```

## API Overview

Authentication:

- `POST /auth/register`
- `POST /auth/login`

Catalog/admin:

- `GET /users`, `GET /users/<id>`
- `POST /hotels`, `GET /hotels`, `GET /hotels/<id>`
- `POST /room-types`, `GET /room-types`, `PUT /room-types/<id>`
- `POST /rooms`, `GET /rooms`, `PUT /rooms/<id>`

Booking:

- `GET /availability?hotel_id=1&room_type_id=1&start_date=2026-06-01&end_date=2026-06-03&guests=2`
- `POST /bookings`
- `GET /bookings`

The first registered user may choose `"role": "admin"` to bootstrap a hotel owner account. Once any user exists, future registrations are regular users.
