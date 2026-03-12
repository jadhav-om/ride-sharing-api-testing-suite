import uuid
from typing import Dict

VALID_PAYMENT_METHODS = ['card', 'wallet', 'upi']
VALID_VEHICLE_TYPES = ['economy', 'premium', 'shared']


def unique_suffix() -> str:
    return uuid.uuid4().hex[:8]


def create_user_payload() -> Dict[str, str]:
    suffix = unique_suffix()
    return {
        'name': f'QA User {suffix}',
        'email': f'qa.user.{suffix}@example.com',
        'password': f'Pass!{suffix}',
        'phone': f'+1555{suffix[:6]}',
    }


def create_invalid_user_payload_missing_email() -> Dict[str, str]:
    payload = create_user_payload()
    payload.pop('email')
    return payload


def create_invalid_user_payload_bad_email() -> Dict[str, str]:
    payload = create_user_payload()
    payload['email'] = 'invalid-email-format'
    return payload


def create_login_payload(email: str, password: str) -> Dict[str, str]:
    return {'email': email, 'password': password}


def create_ride_request_payload(user_id: str) -> Dict[str, object]:
    return {
        'user_id': user_id,
        'pickup_lat': 37.7749,
        'pickup_lng': -122.4194,
        'drop_lat': 37.7849,
        'drop_lng': -122.4094,
        'vehicle_type': 'economy',
    }


def create_invalid_ride_request_payload(user_id: str) -> Dict[str, object]:
    payload = create_ride_request_payload(user_id)
    payload['pickup_lat'] = 999
    return payload


def create_payment_payload(ride_id: str, amount: float) -> Dict[str, object]:
    return {
        'ride_id': ride_id,
        'amount': amount,
        'currency': 'USD',
        'payment_method': 'card',
    }


def create_invalid_payment_payload(ride_id: str, amount: float) -> Dict[str, object]:
    payload = create_payment_payload(ride_id, amount)
    payload['payment_method'] = 'cash'
    return payload

