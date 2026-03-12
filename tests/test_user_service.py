from utils.test_data import (
    create_invalid_user_payload_missing_email,
    create_login_payload,
    create_user_payload,
)


def test_get_user_profile_success(api_client, auth_context, schemas):
    user = auth_context['user']

    response, _ = api_client.get(
        f"/api/v1/users/{user['user_id']}",
        headers=auth_context['headers'],
        expected_status=200,
        schema=schemas['user'],
    )

    body = response.json()
    assert body['user_id'] == user['user_id']
    assert body['email'] == user['email'].lower()


def test_get_user_profile_requires_authentication(api_client, registered_user):
    response, _ = api_client.get(f"/api/v1/users/{registered_user['user_id']}", expected_status=401)

    error = response.json()['error']
    assert error['code'] == 'UNAUTHORIZED'


def test_get_user_profile_not_found(api_client, auth_context):
    response, _ = api_client.get('/api/v1/users/usr_not_found', headers=auth_context['headers'], expected_status=404)

    error = response.json()['error']
    assert error['code'] == 'USER_NOT_FOUND'


def test_register_user_missing_required_field_returns_bad_request(api_client):
    payload = create_invalid_user_payload_missing_email()

    response, _ = api_client.post('/api/v1/users/register', json=payload, expected_status=400)

    error = response.json()['error']
    assert error['code'] == 'VALIDATION_ERROR'
    assert 'missing required fields' in error['message'].lower()


def test_user_service_response_time_is_within_threshold(api_client):
    payload = create_user_payload()

    response, elapsed_ms = api_client.post('/api/v1/users/register', json=payload, expected_status=201)

    assert response.status_code == 201
    assert elapsed_ms < 1000


def test_user_profile_access_for_different_user_returns_forbidden(api_client):
    first = create_user_payload()
    second = create_user_payload()

    first_register, _ = api_client.post('/api/v1/users/register', json=first, expected_status=201)
    second_register, _ = api_client.post('/api/v1/users/register', json=second, expected_status=201)

    first_login_payload = create_login_payload(first['email'], first['password'])
    first_login, _ = api_client.post('/api/v1/auth/login', json=first_login_payload, expected_status=200)

    headers = {'Authorization': f"Bearer {first_login.json()['access_token']}"}
    second_user_id = second_register.json()['user_id']

    response, _ = api_client.get(f'/api/v1/users/{second_user_id}', headers=headers, expected_status=403)
    error = response.json()['error']
    assert error['code'] == 'FORBIDDEN'

