# Gophers

Gophers is a driver-only installable web app for creating an account and saving the fare for a route. The client is plain HTML, CSS, and JavaScript; FastAPI handles authentication and stores driver settings in MySQL.

## Run locally

1. Import the repository's `data.sql` file in MySQL Workbench/phpMyAdmin, or run this from the repository root:

   ```sh
   mysql -u root -p < data.sql
   ```

2. From `backend`, copy `.env.example` to `.env`. Set `DATABASE_URL` to your MySQL connection string and replace `GOPHERS_SECRET_KEY` with a random secret. The secret can be generated with:

   ```sh
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

3. Install dependencies and start the app from the `backend` directory:

   ```sh
   uv sync
   uv run uvicorn main:app --reload
   ```

4. Open `http://127.0.0.1:8000`. The app creates its initial `drivers` table on startup. It serves the PWA and API from the same origin; the service worker and install prompt require HTTPS in production.

Driver accounts use email and password. Passwords are stored as scrypt hashes; login uses an HTTP-only, signed session cookie. Fare settings are private to the signed-in driver.

## API

- `POST /api/auth/register` — create a driver account
- `POST /api/auth/login` — sign in
- `GET /api/auth/me` — get the signed-in driver
- `POST /api/auth/logout` — sign out
- `GET /api/driver/settings` — read the driver's route and fare
- `PUT /api/driver/settings` — save the driver's route name and per-passenger fare in NGN
- `GET /api/health` — health check

The API is documented at `/docs` while the app is running.