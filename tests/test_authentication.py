from utils.test_data import (
    create_invalid_user_payload_bad_email,
    create_login_payload,
    create_user_payload,
)


def test_register_user_success(api_client, schemas):
    payload = create_user_payload()

    response, elapsed_ms = api_client.post(
        '/api/v1/users/register',
        json=payload,
        expected_status=201,
        schema=schemas['user'],
    )

    body = response.json()
    assert body['email'] == payload['email'].lower()
    assert body['name'] == payload['name']
    assert elapsed_ms <= 1500


def test_register_duplicate_user_email_returns_conflict(api_client):
    payload = create_user_payload()

    api_client.post('/api/v1/users/register', json=payload, expected_status=201)
    response, _ = api_client.post('/api/v1/users/register', json=payload, expected_status=409)

    error = response.json()['error']
    assert error['code'] == 'USER_EXISTS'


def test_register_user_with_invalid_email_returns_bad_request(api_client):
    payload = create_invalid_user_payload_bad_email()

    response, _ = api_client.post('/api/v1/users/register', json=payload, expected_status=400)

    error = response.json()['error']
    assert error['code'] == 'VALIDATION_ERROR'
    assert 'email' in error['message'].lower()


def test_login_success(api_client):
    payload = create_user_payload()
    api_client.post('/api/v1/users/register', json=payload, expected_status=201)

    login_payload = create_login_payload(payload['email'], payload['password'])
    response, _ = api_client.post('/api/v1/auth/login', json=login_payload, expected_status=200)

    body = response.json()
    assert body['token_type'] == 'Bearer'
    assert body['access_token'].startswith('token_')


def test_login_invalid_password_returns_unauthorized(api_client):
    payload = create_user_payload()
    api_client.post('/api/v1/users/register', json=payload, expected_status=201)

    login_payload = create_login_payload(payload['email'], 'WrongPassword!')
    response, _ = api_client.post('/api/v1/auth/login', json=login_payload, expected_status=401)

    error = response.json()['error']
    assert error['code'] == 'AUTH_FAILED'


def test_login_without_required_fields_returns_bad_request(api_client):
    response, _ = api_client.post('/api/v1/auth/login', json={'email': ''}, expected_status=400)

    error = response.json()['error']
    assert error['code'] == 'VALIDATION_ERROR'

