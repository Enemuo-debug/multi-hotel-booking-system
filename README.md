# multi-hotel-booking-system

A minimal hotel booking API MVP covering schema, auth, room management, availability, and booking creation.

## Run

```bash
npm start
```

## Test

```bash
npm test
```

## Endpoints

- `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`
- `GET /api/hotels`, `POST /api/hotels`
- `GET /api/room-types`, `POST /api/room-types`
- `GET /api/rooms`, `POST /api/rooms`
- `GET /api/availability?roomTypeId=1&checkIn=2026-06-01&checkOut=2026-06-03&guests=2`
- `GET /api/bookings`, `POST /api/bookings`

`db/schema.sql` contains the PostgreSQL relational schema for users, hotels, room types, rooms, and bookings.
