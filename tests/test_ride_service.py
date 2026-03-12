from utils.test_data import create_ride_request_payload


def _create_ride(api_client, auth_context, schemas):
    payload = create_ride_request_payload(auth_context['user']['user_id'])
    response, _ = api_client.post(
        '/api/v1/rides/request',
        headers=auth_context['headers'],
        json=payload,
        expected_status=201,
        schema=schemas['ride'],
    )
    return response.json(), payload


def test_request_ride_success(api_client, auth_context, schemas):
    ride, request_payload = _create_ride(api_client, auth_context, schemas)

    assert ride['user_id'] == auth_context['user']['user_id']
    assert ride['status'] == 'requested'
    assert ride['vehicle_type'] == request_payload['vehicle_type']


def test_request_ride_invalid_coordinates_returns_bad_request(api_client, auth_context):
    payload = create_ride_request_payload(auth_context['user']['user_id'])
    payload['pickup_lat'] = 200

    response, _ = api_client.post(
        '/api/v1/rides/request',
        headers=auth_context['headers'],
        json=payload,
        expected_status=400,
    )

    error = response.json()['error']
    assert error['code'] == 'VALIDATION_ERROR'


def test_request_ride_invalid_vehicle_type_returns_bad_request(api_client, auth_context):
    payload = create_ride_request_payload(auth_context['user']['user_id'])
    payload['vehicle_type'] = 'helicopter'

    response, _ = api_client.post(
        '/api/v1/rides/request',
        headers=auth_context['headers'],
        json=payload,
        expected_status=400,
    )

    error = response.json()['error']
    assert error['code'] == 'VALIDATION_ERROR'


def test_get_ride_status_success(api_client, auth_context, schemas):
    created_ride, _ = _create_ride(api_client, auth_context, schemas)

    response, _ = api_client.get(
        f"/api/v1/rides/{created_ride['ride_id']}",
        headers=auth_context['headers'],
        expected_status=200,
        schema=schemas['ride'],
    )

    body = response.json()
    assert body['ride_id'] == created_ride['ride_id']


def test_update_ride_status_valid_transitions(api_client, auth_context, schemas):
    created_ride, _ = _create_ride(api_client, auth_context, schemas)
    ride_id = created_ride['ride_id']

    transitions = ['driver_assigned', 'in_progress', 'completed']
    for status in transitions:
        response, _ = api_client.patch(
            f'/api/v1/rides/{ride_id}/status',
            headers=auth_context['headers'],
            json={'status': status},
            expected_status=200,
            schema=schemas['ride'],
        )
        assert response.json()['status'] == status


def test_update_ride_status_invalid_transition_returns_bad_request(api_client, auth_context, schemas):
    created_ride, _ = _create_ride(api_client, auth_context, schemas)

    response, _ = api_client.patch(
        f"/api/v1/rides/{created_ride['ride_id']}/status",
        headers=auth_context['headers'],
        json={'status': 'completed'},
        expected_status=400,
    )

    error = response.json()['error']
    assert error['code'] == 'INVALID_STATUS_TRANSITION'


def test_ride_history_retrieval(api_client, auth_context, schemas):
    first_ride, _ = _create_ride(api_client, auth_context, schemas)
    second_ride, _ = _create_ride(api_client, auth_context, schemas)

    response, _ = api_client.get(
        f"/api/v1/rides/history?user_id={auth_context['user']['user_id']}",
        headers=auth_context['headers'],
        expected_status=200,
    )

    body = response.json()
    ride_ids = {ride['ride_id'] for ride in body['rides']}
    assert first_ride['ride_id'] in ride_ids
    assert second_ride['ride_id'] in ride_ids
    assert body['count'] >= 2


def test_ride_history_user_mismatch_returns_forbidden(api_client, auth_context):
    response, _ = api_client.get(
        '/api/v1/rides/history?user_id=usr_other',
        headers=auth_context['headers'],
        expected_status=403,
    )

    error = response.json()['error']
    assert error['code'] == 'FORBIDDEN'

