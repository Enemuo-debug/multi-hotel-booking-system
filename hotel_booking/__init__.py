from __future__ import annotations

from datetime import UTC, datetime, timedelta
from functools import wraps
import os

import bcrypt
import jwt
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import CheckConstraint, UniqueConstraint

db = SQLAlchemy()


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user")
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(UTC).replace(tzinfo=None))

    __table_args__ = (CheckConstraint("role in ('user', 'admin')", name="user_role_check"),)

    def set_password(self, password: str) -> None:
        self.password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    def check_password(self, password: str) -> bool:
        return bcrypt.checkpw(password.encode("utf-8"), self.password_hash.encode("utf-8"))

    def to_dict(self) -> dict:
        return {"id": self.id, "email": self.email, "role": self.role}


class Hotel(db.Model):
    __tablename__ = "hotels"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    address = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(UTC).replace(tzinfo=None))

    room_types = db.relationship("RoomType", backref="hotel", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "address": self.address}


class RoomType(db.Model):
    __tablename__ = "room_types"

    id = db.Column(db.Integer, primary_key=True)
    hotel_id = db.Column(db.Integer, db.ForeignKey("hotels.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    nightly_price_cents = db.Column(db.Integer, nullable=False)

    rooms = db.relationship("Room", backref="room_type", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("hotel_id", "name", name="room_type_hotel_name_unique"),
        CheckConstraint("capacity > 0", name="room_type_capacity_positive"),
        CheckConstraint("nightly_price_cents >= 0", name="room_type_price_non_negative"),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "hotel_id": self.hotel_id,
            "name": self.name,
            "capacity": self.capacity,
            "nightly_price_cents": self.nightly_price_cents,
        }


class Room(db.Model):
    __tablename__ = "rooms"

    id = db.Column(db.Integer, primary_key=True)
    hotel_id = db.Column(db.Integer, db.ForeignKey("hotels.id"), nullable=False, index=True)
    room_type_id = db.Column(db.Integer, db.ForeignKey("room_types.id"), nullable=False, index=True)
    number = db.Column(db.String(40), nullable=False)
    active = db.Column(db.Boolean, nullable=False, default=True)

    __table_args__ = (UniqueConstraint("hotel_id", "number", name="room_hotel_number_unique"),)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "hotel_id": self.hotel_id,
            "room_type_id": self.room_type_id,
            "number": self.number,
            "active": self.active,
        }


class Booking(db.Model):
    __tablename__ = "bookings"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    hotel_id = db.Column(db.Integer, db.ForeignKey("hotels.id"), nullable=False, index=True)
    room_type_id = db.Column(db.Integer, db.ForeignKey("room_types.id"), nullable=False, index=True)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    guests = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="confirmed")
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(UTC).replace(tzinfo=None))

    user = db.relationship("User")
    hotel = db.relationship("Hotel")
    room_type = db.relationship("RoomType")

    __table_args__ = (
        CheckConstraint("end_date > start_date", name="booking_date_range_check"),
        CheckConstraint("guests > 0", name="booking_guests_positive"),
        CheckConstraint("status in ('pending', 'confirmed', 'cancelled')", name="booking_status_check"),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "hotel_id": self.hotel_id,
            "room_type_id": self.room_type_id,
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "guests": self.guests,
            "status": self.status,
        }


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///hotel_booking.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY=os.getenv("SECRET_KEY", "dev-secret-change-me"),
        JWT_TTL_HOURS=int(os.getenv("JWT_TTL_HOURS", "24")),
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    register_cli(app)
    register_routes(app)
    return app


def register_cli(app: Flask) -> None:
    @app.cli.command("init-db")
    def init_db() -> None:
        with app.app_context():
            db.create_all()
        print("Initialized database.")


def register_routes(app: Flask) -> None:
    @app.errorhandler(400)
    def bad_request(error):
        return jsonify({"error": str(error.description if hasattr(error, "description") else error)}), 400

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify({"error": error.description}), error.code

    @app.errorhandler(ValueError)
    def value_error(error):
        db.session.rollback()
        return jsonify({"error": str(error)}), 400

    @app.post("/auth/register")
    def register():
        data = request.get_json(silent=True) or {}
        email = normalized_email(data.get("email"))
        password = data.get("password", "")
        if not email or len(password) < 8:
            return jsonify({"error": "email and password with at least 8 characters are required"}), 400
        if User.query.filter_by(email=email).first():
            return jsonify({"error": "email already registered"}), 409

        requested_role = data.get("role", "user")
        role = "admin" if requested_role == "admin" and User.query.count() == 0 else "user"
        user = User(email=email, role=role)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return jsonify({"user": user.to_dict(), "token": encode_token(app, user)}), 201

    @app.post("/auth/login")
    def login():
        data = request.get_json(silent=True) or {}
        user = User.query.filter_by(email=normalized_email(data.get("email"))).first()
        if not user or not user.check_password(data.get("password", "")):
            return jsonify({"error": "invalid credentials"}), 401
        return jsonify({"user": user.to_dict(), "token": encode_token(app, user)})

    @app.get("/users")
    @require_auth
    def users():
        return jsonify([user.to_dict() for user in User.query.order_by(User.id).all()])

    @app.get("/users/<int:user_id>")
    @require_auth
    def user_detail(user_id: int):
        return jsonify(get_or_404(User, user_id).to_dict())

    @app.post("/hotels")
    @require_admin
    def create_hotel():
        data = request.get_json(silent=True) or {}
        hotel = Hotel(name=required_text(data, "name"), address=required_text(data, "address"))
        db.session.add(hotel)
        db.session.commit()
        return jsonify(hotel.to_dict()), 201

    @app.get("/hotels")
    def hotels():
        return jsonify([hotel.to_dict() for hotel in Hotel.query.order_by(Hotel.id).all()])

    @app.get("/hotels/<int:hotel_id>")
    def hotel_detail(hotel_id: int):
        return jsonify(get_or_404(Hotel, hotel_id).to_dict())

    @app.post("/room-types")
    @require_admin
    def create_room_type():
        data = request.get_json(silent=True) or {}
        hotel = get_or_404(Hotel, int(data.get("hotel_id", 0)))
        room_type = RoomType(
            hotel_id=hotel.id,
            name=required_text(data, "name"),
            capacity=positive_int(data, "capacity"),
            nightly_price_cents=non_negative_int(data, "nightly_price_cents"),
        )
        db.session.add(room_type)
        db.session.commit()
        return jsonify(room_type.to_dict()), 201

    @app.get("/room-types")
    def room_types():
        query = RoomType.query
        if request.args.get("hotel_id"):
            query = query.filter_by(hotel_id=int(request.args["hotel_id"]))
        return jsonify([room_type.to_dict() for room_type in query.order_by(RoomType.id).all()])

    @app.put("/room-types/<int:room_type_id>")
    @require_admin
    def update_room_type(room_type_id: int):
        room_type = get_or_404(RoomType, room_type_id)
        data = request.get_json(silent=True) or {}
        if "name" in data:
            room_type.name = required_text(data, "name")
        if "capacity" in data:
            room_type.capacity = positive_int(data, "capacity")
        if "nightly_price_cents" in data:
            room_type.nightly_price_cents = non_negative_int(data, "nightly_price_cents")
        db.session.commit()
        return jsonify(room_type.to_dict())

    @app.post("/rooms")
    @require_admin
    def create_room():
        data = request.get_json(silent=True) or {}
        hotel = get_or_404(Hotel, int(data.get("hotel_id", 0)))
        room_type = get_or_404(RoomType, int(data.get("room_type_id", 0)))
        if room_type.hotel_id != hotel.id:
            return jsonify({"error": "room type does not belong to hotel"}), 400
        room = Room(
            hotel_id=hotel.id,
            room_type_id=room_type.id,
            number=required_text(data, "number"),
            active=bool(data.get("active", True)),
        )
        db.session.add(room)
        db.session.commit()
        return jsonify(room.to_dict()), 201

    @app.get("/rooms")
    def rooms():
        query = Room.query
        if request.args.get("hotel_id"):
            query = query.filter_by(hotel_id=int(request.args["hotel_id"]))
        if request.args.get("room_type_id"):
            query = query.filter_by(room_type_id=int(request.args["room_type_id"]))
        return jsonify([room.to_dict() for room in query.order_by(Room.id).all()])

    @app.put("/rooms/<int:room_id>")
    @require_admin
    def update_room(room_id: int):
        room = get_or_404(Room, room_id)
        data = request.get_json(silent=True) or {}
        if "number" in data:
            room.number = required_text(data, "number")
        if "active" in data:
            room.active = bool(data["active"])
        db.session.commit()
        return jsonify(room.to_dict())

    @app.get("/availability")
    def availability():
        start_date, end_date = parse_date_range(request.args)
        hotel_id = int(request.args.get("hotel_id", 0))
        room_type_id = int(request.args.get("room_type_id", 0))
        guests = positive_int(request.args, "guests", default=1)
        room_type = get_or_404(RoomType, room_type_id)
        if room_type.hotel_id != hotel_id:
            return jsonify({"error": "room type does not belong to hotel"}), 400
        available = available_rooms(hotel_id, room_type_id, start_date, end_date, guests)
        return jsonify(
            {
                "hotel_id": hotel_id,
                "room_type_id": room_type_id,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "available_rooms": available,
                "available": available > 0,
            }
        )

    @app.post("/bookings")
    @require_auth
    def create_booking():
        data = request.get_json(silent=True) or {}
        start_date, end_date = parse_date_range(data)
        hotel_id = int(data.get("hotel_id", 0))
        room_type_id = int(data.get("room_type_id", 0))
        guests = positive_int(data, "guests")
        room_type = get_or_404(RoomType, room_type_id)
        if room_type.hotel_id != hotel_id:
            return jsonify({"error": "room type does not belong to hotel"}), 400

        try:
            with db.session.begin_nested():
                if available_rooms(hotel_id, room_type_id, start_date, end_date, guests) <= 0:
                    return jsonify({"error": "no rooms available for selected dates"}), 409
                booking = Booking(
                    user_id=request.current_user.id,
                    hotel_id=hotel_id,
                    room_type_id=room_type_id,
                    start_date=start_date,
                    end_date=end_date,
                    guests=guests,
                    status=data.get("status", "confirmed"),
                )
                db.session.add(booking)
            db.session.commit()
        except ValueError as exc:
            db.session.rollback()
            return jsonify({"error": str(exc)}), 400
        return jsonify(booking.to_dict()), 201

    @app.get("/bookings")
    @require_auth
    def bookings():
        query = Booking.query
        if request.current_user.role != "admin":
            query = query.filter_by(user_id=request.current_user.id)
        return jsonify([booking.to_dict() for booking in query.order_by(Booking.id).all()])


def require_auth(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return jsonify({"error": "missing bearer token"}), 401
        try:
            payload = jwt.decode(header.removeprefix("Bearer "), current_app().config["SECRET_KEY"], algorithms=["HS256"])
            request.current_user = db.session.get(User, int(payload["sub"]))
        except (jwt.PyJWTError, KeyError, ValueError):
            return jsonify({"error": "invalid token"}), 401
        if request.current_user is None:
            return jsonify({"error": "invalid token"}), 401
        return view(*args, **kwargs)

    return wrapped


def require_admin(view):
    @require_auth
    @wraps(view)
    def wrapped(*args, **kwargs):
        if request.current_user.role != "admin":
            return jsonify({"error": "admin access required"}), 403
        return view(*args, **kwargs)

    return wrapped


def current_app() -> Flask:
    from flask import current_app as flask_current_app

    return flask_current_app


def encode_token(app: Flask, user: User) -> str:
    now = datetime.now(UTC)
    payload = {"sub": str(user.id), "role": user.role, "iat": now, "exp": now + timedelta(hours=app.config["JWT_TTL_HOURS"])}
    return jwt.encode(payload, app.config["SECRET_KEY"], algorithm="HS256")


def normalized_email(value) -> str:
    return str(value or "").strip().lower()


def required_text(data, field: str) -> str:
    value = str(data.get(field, "")).strip()
    if not value:
        raise ValueError(f"{field} is required")
    return value


def positive_int(data, field: str, default=None) -> int:
    if default is not None and field not in data:
        return default
    value = int(data.get(field, 0))
    if value <= 0:
        raise ValueError(f"{field} must be positive")
    return value


def non_negative_int(data, field: str) -> int:
    value = int(data.get(field, -1))
    if value < 0:
        raise ValueError(f"{field} must be non-negative")
    return value


def parse_date_range(data):
    start = datetime.strptime(str(data.get("start_date", "")), "%Y-%m-%d").date()
    end = datetime.strptime(str(data.get("end_date", "")), "%Y-%m-%d").date()
    if end <= start:
        raise ValueError("end_date must be after start_date")
    return start, end


def get_or_404(model, item_id: int):
    item = db.session.get(model, item_id)
    if item is None:
        from flask import abort

        abort(404)
    return item


def available_rooms(hotel_id: int, room_type_id: int, start_date, end_date, guests: int) -> int:
    room_type = get_or_404(RoomType, room_type_id)
    if room_type.hotel_id != hotel_id or room_type.capacity < guests:
        return 0
    total_rooms = Room.query.filter_by(hotel_id=hotel_id, room_type_id=room_type_id, active=True).count()
    overlapping = (
        Booking.query.filter(
            Booking.hotel_id == hotel_id,
            Booking.room_type_id == room_type_id,
            Booking.status.in_(("pending", "confirmed")),
            Booking.start_date < end_date,
            Booking.end_date > start_date,
        ).count()
    )
    return max(total_rooms - overlapping, 0)
