import crypto from 'node:crypto';

let nextUserId = 2;
let nextRoomTypeId = 2;
let nextRoomId = 3;
let nextBookingId = 1;
const sessions = new Map();
const users = [{ id: 1, email: 'admin@example.com', passwordHash: hash('admin'), role: 'admin' }];
const hotels = [{ id: 1, name: 'Demo Hotel', address: '1 Main Street' }];
const roomTypes = [{ id: 1, hotelId: 1, name: 'Standard Queen', capacity: 2, nightlyRateCents: 12000 }];
const rooms = [
  { id: 1, hotelId: 1, roomTypeId: 1, roomNumber: '101' },
  { id: 2, hotelId: 1, roomTypeId: 1, roomNumber: '102' },
];
const bookings = [];

export function register({ email, password, role = 'guest' }) {
  const normalizedEmail = String(email || '').trim().toLowerCase();
  if (!normalizedEmail || !password) throw new Error('Email and password are required');
  if (users.some((user) => user.email === normalizedEmail)) throw new Error('User already exists');
  const user = { id: nextUserId++, email: normalizedEmail, passwordHash: hash(password), role };
  users.push(user);
  return issueSession(user);
}

export function login({ email, password }) {
  const user = users.find((candidate) => candidate.email === String(email || '').trim().toLowerCase());
  if (!user || user.passwordHash !== hash(password)) throw new Error('Invalid credentials');
  return issueSession(user);
}

export function logout(token) {
  return sessions.delete(token);
}

export function listHotels() { return hotels; }
export function getHotel(id) { return hotels.find((hotel) => hotel.id === Number(id)); }
export function createHotel(input) {
  const hotel = { id: hotels.length + 1, name: required(input.name, 'Hotel name'), address: String(input.address || '') };
  hotels.push(hotel);
  return hotel;
}

export function listRoomTypes(hotelId = 1) { return roomTypes.filter((type) => type.hotelId === Number(hotelId)); }
export function createRoomType(input) {
  const type = {
    id: nextRoomTypeId++,
    hotelId: Number(input.hotelId || 1),
    name: required(input.name, 'Room type name'),
    capacity: positiveInt(input.capacity, 'capacity'),
    nightlyRateCents: nonNegativeInt(input.nightlyRateCents, 'nightlyRateCents'),
  };
  roomTypes.push(type);
  return type;
}

export function listRooms(hotelId = 1) { return rooms.filter((room) => room.hotelId === Number(hotelId)); }
export function createRoom(input) {
  const room = {
    id: nextRoomId++,
    hotelId: Number(input.hotelId || 1),
    roomTypeId: positiveInt(input.roomTypeId, 'roomTypeId'),
    roomNumber: required(input.roomNumber, 'Room number'),
  };
  rooms.push(room);
  return room;
}

export function findAvailableRooms({ roomTypeId, checkIn, checkOut, guests = 1 }) {
  validateDateRange(checkIn, checkOut);
  const matchingTypes = roomTypes.filter((type) => (!roomTypeId || type.id === Number(roomTypeId)) && type.capacity >= Number(guests));
  const typeIds = new Set(matchingTypes.map((type) => type.id));
  return rooms.filter((room) => typeIds.has(room.roomTypeId) && isRoomAvailable(room.id, checkIn, checkOut));
}

export function createBooking(input) {
  validateDateRange(input.checkIn, input.checkOut);
  const available = findAvailableRooms(input);
  if (available.length === 0) throw new Error('No rooms available for the selected dates');
  const booking = {
    id: nextBookingId++,
    userId: input.userId ? Number(input.userId) : null,
    roomId: available[0].id,
    checkIn: input.checkIn,
    checkOut: input.checkOut,
    status: 'pending',
  };
  bookings.push(booking);
  return booking;
}

export function listBookings() { return bookings; }

function isRoomAvailable(roomId, checkIn, checkOut) {
  return !bookings.some((booking) => booking.roomId === roomId && booking.status !== 'cancelled' && datesOverlap(checkIn, checkOut, booking.checkIn, booking.checkOut));
}

function datesOverlap(startA, endA, startB, endB) { return startA < endB && endA > startB; }
function validateDateRange(checkIn, checkOut) { if (!checkIn || !checkOut || checkOut <= checkIn) throw new Error('checkOut must be after checkIn'); }
function required(value, name) { const text = String(value || '').trim(); if (!text) throw new Error(`${name} is required`); return text; }
function positiveInt(value, name) { const number = Number(value); if (!Number.isInteger(number) || number < 1) throw new Error(`${name} must be a positive integer`); return number; }
function nonNegativeInt(value, name) { const number = Number(value); if (!Number.isInteger(number) || number < 0) throw new Error(`${name} must be a non-negative integer`); return number; }
function hash(password) { return crypto.createHash('sha256').update(String(password)).digest('hex'); }
function issueSession(user) { const token = crypto.randomUUID(); sessions.set(token, { userId: user.id, role: user.role }); return { token, user: { id: user.id, email: user.email, role: user.role } }; }
