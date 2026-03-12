from utils.test_data import create_payment_payload, create_ride_request_payload


def _create_completed_ride(api_client, auth_context, schemas):
    payload = create_ride_request_payload(auth_context['user']['user_id'])
    ride_response, _ = api_client.post(
        '/api/v1/rides/request',
        headers=auth_context['headers'],
        json=payload,
        expected_status=201,
        schema=schemas['ride'],
    )
    ride = ride_response.json()

    for status in ['driver_assigned', 'in_progress', 'completed']:
        api_client.patch(
            f"/api/v1/rides/{ride['ride_id']}/status",
            headers=auth_context['headers'],
            json={'status': status},
            expected_status=200,
            schema=schemas['ride'],
        )

    latest_ride_response, _ = api_client.get(
        f"/api/v1/rides/{ride['ride_id']}",
        headers=auth_context['headers'],
        expected_status=200,
        schema=schemas['ride'],
    )
    return latest_ride_response.json()


def test_process_payment_success(api_client, auth_context, schemas):
    completed_ride = _create_completed_ride(api_client, auth_context, schemas)
    payload = create_payment_payload(completed_ride['ride_id'], completed_ride['final_fare'])

    response, _ = api_client.post(
        '/api/v1/payments/process',
        headers=auth_context['headers'],
        json=payload,
        expected_status=201,
        schema=schemas['payment'],
    )

    body = response.json()
    assert body['ride_id'] == completed_ride['ride_id']
    assert body['status'] == 'success'


def test_process_payment_before_ride_completion_returns_bad_request(api_client, auth_context, schemas):
    payload = create_ride_request_payload(auth_context['user']['user_id'])
    ride_response, _ = api_client.post(
        '/api/v1/rides/request',
        headers=auth_context['headers'],
        json=payload,
        expected_status=201,
        schema=schemas['ride'],
    )

    ride = ride_response.json()
    payment_payload = create_payment_payload(ride['ride_id'], ride['estimated_fare'])

    response, _ = api_client.post(
        '/api/v1/payments/process',
        headers=auth_context['headers'],
        json=payment_payload,
        expected_status=400,
    )

    error = response.json()['error']
    assert error['code'] == 'RIDE_NOT_COMPLETED'


def test_process_payment_invalid_method_returns_bad_request(api_client, auth_context, schemas):
    completed_ride = _create_completed_ride(api_client, auth_context, schemas)
    payload = create_payment_payload(completed_ride['ride_id'], completed_ride['final_fare'])
    payload['payment_method'] = 'cash'

    response, _ = api_client.post(
        '/api/v1/payments/process',
        headers=auth_context['headers'],
        json=payload,
        expected_status=400,
    )

    error = response.json()['error']
    assert error['code'] == 'VALIDATION_ERROR'


def test_process_payment_amount_mismatch_returns_bad_request(api_client, auth_context, schemas):
    completed_ride = _create_completed_ride(api_client, auth_context, schemas)
    payload = create_payment_payload(completed_ride['ride_id'], completed_ride['final_fare'] + 1)

    response, _ = api_client.post(
        '/api/v1/payments/process',
        headers=auth_context['headers'],
        json=payload,
        expected_status=400,
    )

    error = response.json()['error']
    assert error['code'] == 'AMOUNT_MISMATCH'


def test_process_payment_is_idempotent_for_duplicate_requests(api_client, auth_context, schemas):
    completed_ride = _create_completed_ride(api_client, auth_context, schemas)
    payload = create_payment_payload(completed_ride['ride_id'], completed_ride['final_fare'])

    first_response, _ = api_client.post(
        '/api/v1/payments/process',
        headers=auth_context['headers'],
        json=payload,
        expected_status=201,
        schema=schemas['payment'],
    )
    second_response, _ = api_client.post(
        '/api/v1/payments/process',
        headers=auth_context['headers'],
        json=payload,
        expected_status=200,
        schema=schemas['payment'],
    )

    assert first_response.json()['payment_id'] == second_response.json()['payment_id']
    assert second_response.json().get('duplicate') is True

