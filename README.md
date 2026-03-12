# API Testing & Microservices Validation Suite (Ride Sharing System)

Production-style API automation framework for validating microservices in a ride-sharing domain (Uber/Lyft-like workflows).

This project demonstrates:
- REST API test automation with `pytest` + `requests`
- microservice contract validation with JSON Schemas
- reusable API client and centralized test data
- retry-aware, parallel execution
- HTML reporting and CI/CD with GitHub Actions

## Microservices Covered

The suite validates core APIs for:
- User Service
- Driver Service
- Ride Booking Service
- Payment Service
- Location-based Driver Discovery

## Project Structure

```text
ride-sharing-api-testing/
+-- tests/
¦   +-- test_authentication.py
¦   +-- test_user_service.py
¦   +-- test_driver_service.py
¦   +-- test_ride_service.py
¦   +-- test_payment_service.py
+-- utils/
¦   +-- api_client.py
¦   +-- config.py
¦   +-- test_data.py
+-- schemas/
¦   +-- user_schema.json
¦   +-- ride_schema.json
¦   +-- payment_schema.json
+-- mock_service/
¦   +-- app.py
+-- postman_collection/
¦   +-- ride-sharing-api-tests.json
+-- .github/workflows/
¦   +-- api-tests.yml
+-- reports/
+-- requirements.txt
+-- pytest.ini
+-- .env
+-- README.md
```

## Test Coverage

The suite includes **30 API test cases** across positive and negative scenarios:

- user registration and validation failures
- user authentication and invalid login handling
- user profile authorization checks
- driver availability and geo-validation
- ride request lifecycle and status transitions
- ride history retrieval and access control
- payment processing, amount validation, idempotency

Each test validates:
- HTTP status codes
- response payload fields
- JSON schema (for key contracts)
- response time thresholds
- error handling behavior

## Setup

### 1. Create virtual environment (recommended)

```bash
python -m venv .venv
.venv\Scripts\activate
```

### 2. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 3. Configure environment

Copy `.env.example` to `.env` (or edit `.env` directly):

```env
BASE_URL=http://127.0.0.1:5001
REQUEST_TIMEOUT=10
MAX_RESPONSE_TIME_MS=1500
RETRY_TOTAL=2
RETRY_BACKOFF_FACTOR=0.2
START_MOCK_SERVER=true
MOCK_SERVER_STARTUP_TIMEOUT=30
```

## Running Tests

### Run full suite

```bash
pytest
```

### Run in parallel (microservices validation at scale)

```bash
pytest -n 2
```

### Generate HTML report

```bash
pytest -n 2 --html=reports/report.html --self-contained-html
```

## Postman Collection

Import:

`postman_collection/ride-sharing-api-tests.json`

Collection variables used:
- `base_url`
- `token`
- `user_id`
- `ride_id`

## CI/CD Pipeline (GitHub Actions)

Workflow: `.github/workflows/api-tests.yml`

Pipeline steps:
1. Install Python dependencies
2. Start mock ride-sharing API service
3. Wait for API health check
4. Run pytest in parallel with HTML reporting
5. Upload `reports/` artifacts

## Example API Requests and Responses

### Register User

`POST /api/v1/users/register`

Request:
```json
{
  "name": "QA User",
  "email": "qa.user@example.com",
  "password": "Pass!1234",
  "phone": "+15551234567"
}
```

Response (201):
```json
{
  "user_id": "usr_a1b2c3d4",
  "name": "QA User",
  "email": "qa.user@example.com",
  "phone": "+15551234567",
  "created_at": "2026-03-12T00:00:00Z"
}
```

### Request Ride

`POST /api/v1/rides/request`

Response (201):
```json
{
  "ride_id": "ride_f1e2d3c4",
  "user_id": "usr_a1b2c3d4",
  "driver_id": "drv_1001",
  "status": "requested",
  "estimated_fare": 8.35,
  "requested_at": "2026-03-12T00:00:00Z",
  "updated_at": "2026-03-12T00:00:00Z"
}
```

### Process Payment

`POST /api/v1/payments/process`

Response (201):
```json
{
  "payment_id": "pay_9a8b7c6d",
  "ride_id": "ride_f1e2d3c4",
  "user_id": "usr_a1b2c3d4",
  "amount": 8.35,
  "currency": "USD",
  "payment_method": "card",
  "status": "success",
  "processed_at": "2026-03-12T00:00:00Z"
}
```

## Notes

- For reliability in local and CI runs, a mock microservices API (`mock_service/app.py`) is included.
- To point tests to a real environment, set `BASE_URL` and optionally `START_MOCK_SERVER=false`.

