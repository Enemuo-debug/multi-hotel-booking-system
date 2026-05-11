import assert from 'node:assert/strict';
import test from 'node:test';
import { createServer } from '../src/server.js';

test('auth, availability, and booking flow', async () => {
  const server = createServer().listen(0);
  const base = `http://127.0.0.1:${server.address().port}`;
  try {
    const authResponse = await post(`${base}/api/auth/register`, { email: 'guest@example.com', password: 'secret' });
    assert.ok(authResponse.token);

    let response = await fetch(`${base}/api/availability?roomTypeId=1&checkIn=2026-06-01&checkOut=2026-06-03&guests=2`);
    let data = await response.json();
    assert.equal(data.rooms.length, 2);

    const booking = await post(`${base}/api/bookings`, { roomTypeId: 1, checkIn: '2026-06-01', checkOut: '2026-06-03', guests: 2, userId: authResponse.user.id });
    assert.equal(booking.status, 'pending');

    response = await fetch(`${base}/api/availability?roomTypeId=1&checkIn=2026-06-01&checkOut=2026-06-03&guests=2`);
    data = await response.json();
    assert.equal(data.rooms.length, 1);
  } finally {
    server.close();
  }
});

test('admin endpoints create room types and rooms', async () => {
  const server = createServer().listen(0);
  const base = `http://127.0.0.1:${server.address().port}`;
  try {
    const roomType = await post(`${base}/api/room-types`, { hotelId: 1, name: 'Suite', capacity: 4, nightlyRateCents: 24000 });
    const room = await post(`${base}/api/rooms`, { hotelId: 1, roomTypeId: roomType.id, roomNumber: '201' });
    assert.equal(room.roomTypeId, roomType.id);
  } finally {
    server.close();
  }
});

async function post(url, body) {
  const response = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  return response.json();
}
