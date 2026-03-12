def test_get_available_drivers_success(api_client, auth_context):
    response, _ = api_client.get(
        '/api/v1/drivers/available?lat=37.7749&lng=-122.4194',
        headers=auth_context['headers'],
        expected_status=200,
    )

    body = response.json()
    assert body['count'] >= 1
    assert isinstance(body['drivers'], list)


def test_available_drivers_are_sorted_by_eta(api_client, auth_context):
    response, _ = api_client.get(
        '/api/v1/drivers/available?lat=37.7749&lng=-122.4194',
        headers=auth_context['headers'],
        expected_status=200,
    )

    etas = [driver['eta_minutes'] for driver in response.json()['drivers']]
    assert etas == sorted(etas)


def test_get_available_drivers_requires_auth(api_client):
    response, _ = api_client.get('/api/v1/drivers/available?lat=37.7749&lng=-122.4194', expected_status=401)

    error = response.json()['error']
    assert error['code'] == 'UNAUTHORIZED'


def test_get_available_drivers_invalid_coordinates_returns_bad_request(api_client, auth_context):
    response, _ = api_client.get(
        '/api/v1/drivers/available?lat=999&lng=-122.4194',
        headers=auth_context['headers'],
        expected_status=400,
    )

    error = response.json()['error']
    assert error['code'] == 'VALIDATION_ERROR'


def test_get_available_drivers_returns_empty_when_no_nearby_driver(api_client, auth_context):
    response, _ = api_client.get(
        '/api/v1/drivers/available?lat=0&lng=0',
        headers=auth_context['headers'],
        expected_status=200,
    )

    body = response.json()
    assert body['count'] == 0
    assert body['drivers'] == []

