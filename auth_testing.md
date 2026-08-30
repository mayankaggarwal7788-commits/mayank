# FarmDirect Auth Testing Playbook

## Backend Endpoints (all under /api)

| Endpoint | Method | Auth | Notes |
|----------|--------|------|-------|
| /api/auth/register | POST | Public | body `{email,password(>=8),name,role:"consumer"|"farmer",location?}` |
| /api/auth/login    | POST | Public | body `{email,password}` |
| /api/auth/me       | GET  | Bearer | Returns current user |
| /api/auth/logout   | POST | Bearer | Client discards token |

Password hashing: bcrypt. JWT: HS256, `JWT_SECRET` from `/app/backend/.env`, 7-day expiry.

## Seeded Users (idempotent on startup)

- admin@farmdirect.in / Admin@123 (role=admin)
- farmer@farmdirect.in / Farmer@123 (role=farmer)
- consumer@farmdirect.in / Consumer@123 (role=consumer)

## Test Flows

1. **Login existing seeded admin** → 200, receive `{token, user:{role:"admin"}}`.
2. **/auth/me with valid Bearer** → 200 user object without `password_hash`.
3. **/auth/me without Bearer** → 401.
4. **Register new consumer** → 200, `{token, user}`.
5. **Register duplicate email** → 409.
6. **Register with role=admin via API** → 422 (validation pattern only allows `consumer|farmer`).
7. **Register with 4-char password** → 422 validation.
8. **Login with wrong password** → 401 with detail "Invalid email or password".
9. **Frontend `/login` page**: signin tab, correct creds → redirected to `/{role}/dashboard`; signup tab creates account and redirects.
10. **Frontend one-click demo buttons** (Consumer/Farmer/Admin) still work — they set session role without hitting real auth.
11. **Frontend logout** clears token from localStorage and returns to `/`.

## MongoDB verification

```
mongosh
use test_database
db.users.find({}, {password_hash: 0}).pretty()
db.users.getIndexes()  // expect unique index on email
```

## Curl smoke test

```
API=$(grep REACT_APP_BACKEND_URL /app/frontend/.env | cut -d= -f2)
curl -s -X POST "$API/api/auth/login" -H "Content-Type: application/json" \
  -d '{"email":"admin@farmdirect.in","password":"Admin@123"}'
```
