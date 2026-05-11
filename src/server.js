import http from 'node:http';
import { fileURLToPath } from 'node:url';
import {
  createBooking,
  createHotel,
  createRoom,
  createRoomType,
  findAvailableRooms,
  listBookings,
  listHotels,
  listRooms,
  listRoomTypes,
  login,
  logout,
  register,
} from './store.js';

const routes = {
  'GET /api/hotels': () => listHotels(),
  'POST /api/hotels': (body) => createHotel(body),
  'GET /api/room-types': (_body, url) => listRoomTypes(url.searchParams.get('hotelId') || 1),
  'POST /api/room-types': (body) => createRoomType(body),
  'GET /api/rooms': (_body, url) => listRooms(url.searchParams.get('hotelId') || 1),
  'POST /api/rooms': (body) => createRoom(body),
  'GET /api/bookings': () => listBookings(),
  'POST /api/bookings': (body) => createBooking(body),
  'POST /api/auth/register': (body) => register(body),
  'POST /api/auth/login': (body) => login(body),
  'POST /api/auth/logout': (body) => ({ loggedOut: logout(body.token) }),
};

export function createServer() {
  return http.createServer(async (req, res) => {
    try {
      const url = new URL(req.url, 'http://localhost');
      if (req.method === 'GET' && url.pathname === '/api/availability') {
        return sendJson(res, { rooms: findAvailableRooms(Object.fromEntries(url.searchParams)) });
      }
      const handler = routes[`${req.method} ${url.pathname}`];
      if (!handler) return sendJson(res, { error: 'Not found' }, 404);
      const body = req.method === 'GET' ? {} : await readJson(req);
      return sendJson(res, handler(body, url), req.method === 'POST' ? 201 : 200);
    } catch (error) {
      return sendJson(res, { error: error.message || 'Server error' }, 400);
    }
  });
}

async function readJson(req) {
  let raw = '';
  for await (const chunk of req) raw += chunk;
  return raw ? JSON.parse(raw) : {};
}

function sendJson(res, payload, status = 200) {
  const body = JSON.stringify(payload);
  res.writeHead(status, { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(body) });
  res.end(body);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const port = Number(process.env.PORT || 3000);
  createServer().listen(port, () => console.log(`Hotel booking API running on http://localhost:${port}`));
}
