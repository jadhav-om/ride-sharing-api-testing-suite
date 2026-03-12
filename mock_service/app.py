import math
import re
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from typing import Dict, List, Optional

from flask import Flask, jsonify, request

app = Flask(__name__)

EMAIL_REGEX = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
VALID_VEHICLE_TYPES = {'economy', 'premium', 'shared'}
VALID_PAYMENT_METHODS = {'card', 'wallet', 'upi'}
VALID_RIDE_STATUSES = ['requested', 'driver_assigned', 'in_progress', 'completed', 'cancelled']
STATUS_TRANSITIONS = {
    'requested': {'driver_assigned', 'cancelled'},
    'driver_assigned': {'in_progress', 'cancelled'},
    'in_progress': {'completed', 'cancelled'},
    'completed': set(),
    'cancelled': set(),
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _base_drivers() -> List[Dict[str, object]]:
    return [
        {
            'driver_id': 'drv_1001',
            'name': 'Ava Brooks',
            'vehicle_type': 'economy',
            'rating': 4.9,
            'lat': 37.7755,
            'lng': -122.4180,
            'available': True,
        },
        {
            'driver_id': 'drv_1002',
            'name': 'Noah Patel',
            'vehicle_type': 'premium',
            'rating': 4.8,
            'lat': 37.7720,
            'lng': -122.4210,
            'available': True,
        },
        {
            'driver_id': 'drv_1003',
            'name': 'Mia Chen',
            'vehicle_type': 'shared',
            'rating': 4.7,
            'lat': 37.7780,
            'lng': -122.4145,
            'available': True,
        },
    ]


def _new_state() -> Dict[str, object]:
    return {
        'users': {},  # user_id -> user
        'users_by_email': {},  # email -> user_id
        'tokens': {},  # token -> user_id
        'rides': {},  # ride_id -> ride
        'payments': {},  # payment_id -> payment
        'payments_by_ride': {},  # ride_id -> payment_id
        'drivers': _base_drivers(),
        'driver_index': 0,
    }


STATE = _new_state()


def reset_state() -> None:
    global STATE
    STATE = _new_state()


def error_response(status: int, code: str, message: str):
    return jsonify({'error': {'code': code, 'message': message}, 'timestamp': now_iso()}), status


def get_token_from_headers() -> Optional[str]:
    authorization = request.headers.get('Authorization', '')
    if not authorization.startswith('Bearer '):
        return None
    return authorization.replace('Bearer ', '', 1).strip()


def get_authenticated_user_id() -> Optional[str]:
    token = get_token_from_headers()
    if not token:
        return None
    return STATE['tokens'].get(token)


def require_auth():
    user_id = get_authenticated_user_id()
    if not user_id:
        return None, error_response(401, 'UNAUTHORIZED', 'Missing or invalid bearer token')
    return user_id, None


def calculate_distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    return math.sqrt((lat1 - lat2) ** 2 + (lng1 - lng2) ** 2) * 111


def parse_float(value, field_name: str):
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f'{field_name} must be a valid number')


@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'ok', 'service': 'ride-sharing-mock-api', 'timestamp': now_iso()})


@app.route('/test/reset', methods=['POST'])
def test_reset():
    reset_state()
    return jsonify({'status': 'reset'})


@app.route('/api/v1/users/register', methods=['POST'])
def register_user():
    payload = request.get_json(silent=True) or {}

    required_fields = ['name', 'email', 'password', 'phone']
    missing_fields = [field for field in required_fields if not payload.get(field)]
    if missing_fields:
        return error_response(400, 'VALIDATION_ERROR', f'Missing required fields: {", ".join(missing_fields)}')

    email = str(payload['email']).strip().lower()
    if not EMAIL_REGEX.match(email):
        return error_response(400, 'VALIDATION_ERROR', 'Invalid email format')

    if email in STATE['users_by_email']:
        return error_response(409, 'USER_EXISTS', 'User already exists')

    user_id = f'usr_{uuid.uuid4().hex[:10]}'
    user = {
        'user_id': user_id,
        'name': payload['name'],
        'email': email,
        'phone': payload['phone'],
        'password': payload['password'],
        'created_at': now_iso(),
    }

    STATE['users'][user_id] = user
    STATE['users_by_email'][email] = user_id

    response = {k: v for k, v in user.items() if k != 'password'}
    return jsonify(response), 201


@app.route('/api/v1/auth/login', methods=['POST'])
def login_user():
    payload = request.get_json(silent=True) or {}
    email = str(payload.get('email', '')).strip().lower()
    password = str(payload.get('password', ''))

    if not email or not password:
        return error_response(400, 'VALIDATION_ERROR', 'Email and password are required')

    user_id = STATE['users_by_email'].get(email)
    if not user_id:
        return error_response(401, 'AUTH_FAILED', 'Invalid email or password')

    user = STATE['users'][user_id]
    if user['password'] != password:
        return error_response(401, 'AUTH_FAILED', 'Invalid email or password')

    token = f'token_{uuid.uuid4().hex}'
    STATE['tokens'][token] = user_id

    return jsonify(
        {
            'access_token': token,
            'token_type': 'Bearer',
            'expires_in': 3600,
            'user_id': user_id,
        }
    )


@app.route('/api/v1/users/<user_id>', methods=['GET'])
def get_user(user_id: str):
    auth_user_id, auth_error = require_auth()
    if auth_error:
        return auth_error

    if user_id not in STATE['users']:
        return error_response(404, 'USER_NOT_FOUND', 'User not found')

    if auth_user_id != user_id:
        return error_response(403, 'FORBIDDEN', 'You can only access your own profile')

    user = {k: v for k, v in STATE['users'][user_id].items() if k != 'password'}
    return jsonify(user)


@app.route('/api/v1/drivers/available', methods=['GET'])
def available_drivers():
    _auth_user_id, auth_error = require_auth()
    if auth_error:
        return auth_error

    try:
        lat = parse_float(request.args.get('lat'), 'lat')
        lng = parse_float(request.args.get('lng'), 'lng')
    except ValueError as exc:
        return error_response(400, 'VALIDATION_ERROR', str(exc))

    if not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
        return error_response(400, 'VALIDATION_ERROR', 'Latitude or longitude out of range')

    drivers = []
    for driver in STATE['drivers']:
        if not driver['available']:
            continue
        eta_minutes = max(1, int(calculate_distance_km(lat, lng, driver['lat'], driver['lng']) * 2.4))
        distance_km = round(calculate_distance_km(lat, lng, driver['lat'], driver['lng']), 2)
        if distance_km <= 20:
            item = deepcopy(driver)
            item['distance_km'] = distance_km
            item['eta_minutes'] = eta_minutes
            drivers.append(item)

    drivers.sort(key=lambda d: d['eta_minutes'])

    return jsonify({'count': len(drivers), 'drivers': drivers})


@app.route('/api/v1/rides/request', methods=['POST'])
def request_ride():
    auth_user_id, auth_error = require_auth()
    if auth_error:
        return auth_error

    payload = request.get_json(silent=True) or {}
    required_fields = ['user_id', 'pickup_lat', 'pickup_lng', 'drop_lat', 'drop_lng', 'vehicle_type']
    missing_fields = [field for field in required_fields if payload.get(field) is None]
    if missing_fields:
        return error_response(400, 'VALIDATION_ERROR', f'Missing required fields: {", ".join(missing_fields)}')

    if payload['user_id'] != auth_user_id:
        return error_response(403, 'FORBIDDEN', 'Token does not match the requested user')

    if payload['vehicle_type'] not in VALID_VEHICLE_TYPES:
        return error_response(400, 'VALIDATION_ERROR', 'Unsupported vehicle type')

    try:
        pickup_lat = parse_float(payload['pickup_lat'], 'pickup_lat')
        pickup_lng = parse_float(payload['pickup_lng'], 'pickup_lng')
        drop_lat = parse_float(payload['drop_lat'], 'drop_lat')
        drop_lng = parse_float(payload['drop_lng'], 'drop_lng')
    except ValueError as exc:
        return error_response(400, 'VALIDATION_ERROR', str(exc))

    for value, min_value, max_value, field_name in [
        (pickup_lat, -90, 90, 'pickup_lat'),
        (drop_lat, -90, 90, 'drop_lat'),
        (pickup_lng, -180, 180, 'pickup_lng'),
        (drop_lng, -180, 180, 'drop_lng'),
    ]:
        if not (min_value <= value <= max_value):
            return error_response(400, 'VALIDATION_ERROR', f'{field_name} out of range')

    available = [driver for driver in STATE['drivers'] if driver['available']]
    if not available:
        return error_response(503, 'NO_DRIVERS', 'No drivers currently available')

    driver = available[STATE['driver_index'] % len(available)]
    STATE['driver_index'] += 1

    ride_id = f'ride_{uuid.uuid4().hex[:10]}'
    distance_km = calculate_distance_km(pickup_lat, pickup_lng, drop_lat, drop_lng)
    estimated_fare = round(4.5 + distance_km * 1.9, 2)

    ride = {
        'ride_id': ride_id,
        'user_id': auth_user_id,
        'driver_id': driver['driver_id'],
        'vehicle_type': payload['vehicle_type'],
        'pickup_lat': pickup_lat,
        'pickup_lng': pickup_lng,
        'drop_lat': drop_lat,
        'drop_lng': drop_lng,
        'status': 'requested',
        'estimated_fare': estimated_fare,
        'final_fare': None,
        'requested_at': now_iso(),
        'updated_at': now_iso(),
    }

    STATE['rides'][ride_id] = ride
    return jsonify(ride), 201


@app.route('/api/v1/rides/<ride_id>', methods=['GET'])
def get_ride(ride_id: str):
    auth_user_id, auth_error = require_auth()
    if auth_error:
        return auth_error

    ride = STATE['rides'].get(ride_id)
    if not ride:
        return error_response(404, 'RIDE_NOT_FOUND', 'Ride not found')

    if ride['user_id'] != auth_user_id:
        return error_response(403, 'FORBIDDEN', 'You can only access your own rides')

    return jsonify(ride)


@app.route('/api/v1/rides/<ride_id>/status', methods=['PATCH'])
def update_ride_status(ride_id: str):
    auth_user_id, auth_error = require_auth()
    if auth_error:
        return auth_error

    ride = STATE['rides'].get(ride_id)
    if not ride:
        return error_response(404, 'RIDE_NOT_FOUND', 'Ride not found')

    if ride['user_id'] != auth_user_id:
        return error_response(403, 'FORBIDDEN', 'You can only update your own rides')

    payload = request.get_json(silent=True) or {}
    new_status = payload.get('status')

    if new_status not in VALID_RIDE_STATUSES:
        return error_response(400, 'VALIDATION_ERROR', 'Invalid status value')

    current_status = ride['status']
    if new_status not in STATUS_TRANSITIONS[current_status]:
        return error_response(400, 'INVALID_STATUS_TRANSITION', f'Cannot move from {current_status} to {new_status}')

    ride['status'] = new_status
    ride['updated_at'] = now_iso()

    if new_status == 'completed' and ride['final_fare'] is None:
        ride['final_fare'] = ride['estimated_fare']

    return jsonify(ride)


@app.route('/api/v1/rides/history', methods=['GET'])
def ride_history():
    auth_user_id, auth_error = require_auth()
    if auth_error:
        return auth_error

    user_id = request.args.get('user_id')
    if not user_id:
        return error_response(400, 'VALIDATION_ERROR', 'user_id query parameter is required')

    if user_id != auth_user_id:
        return error_response(403, 'FORBIDDEN', 'Token does not match user_id')

    rides = [ride for ride in STATE['rides'].values() if ride['user_id'] == user_id]
    rides.sort(key=lambda item: item['requested_at'])

    return jsonify({'user_id': user_id, 'count': len(rides), 'rides': rides})


@app.route('/api/v1/payments/process', methods=['POST'])
def process_payment():
    auth_user_id, auth_error = require_auth()
    if auth_error:
        return auth_error

    payload = request.get_json(silent=True) or {}
    required_fields = ['ride_id', 'amount', 'currency', 'payment_method']
    missing_fields = [field for field in required_fields if payload.get(field) is None]
    if missing_fields:
        return error_response(400, 'VALIDATION_ERROR', f'Missing required fields: {", ".join(missing_fields)}')

    ride_id = payload['ride_id']
    ride = STATE['rides'].get(ride_id)
    if not ride:
        return error_response(404, 'RIDE_NOT_FOUND', 'Ride not found')

    if ride['user_id'] != auth_user_id:
        return error_response(403, 'FORBIDDEN', 'You can only pay for your own rides')

    if ride['status'] != 'completed':
        return error_response(400, 'RIDE_NOT_COMPLETED', 'Payment is allowed only after ride completion')

    if payload['payment_method'] not in VALID_PAYMENT_METHODS:
        return error_response(400, 'VALIDATION_ERROR', 'Unsupported payment method')

    try:
        amount = round(float(payload['amount']), 2)
    except (TypeError, ValueError):
        return error_response(400, 'VALIDATION_ERROR', 'amount must be numeric')

    if amount <= 0:
        return error_response(400, 'VALIDATION_ERROR', 'amount must be greater than 0')

    expected_amount = round(float(ride['final_fare'] or ride['estimated_fare']), 2)
    if amount != expected_amount:
        return error_response(400, 'AMOUNT_MISMATCH', f'Expected amount {expected_amount}')

    existing_payment_id = STATE['payments_by_ride'].get(ride_id)
    if existing_payment_id:
        existing = deepcopy(STATE['payments'][existing_payment_id])
        existing['duplicate'] = True
        return jsonify(existing), 200

    payment_id = f'pay_{uuid.uuid4().hex[:10]}'
    payment = {
        'payment_id': payment_id,
        'ride_id': ride_id,
        'user_id': auth_user_id,
        'amount': amount,
        'currency': payload['currency'],
        'payment_method': payload['payment_method'],
        'status': 'success',
        'processed_at': now_iso(),
    }

    STATE['payments'][payment_id] = payment
    STATE['payments_by_ride'][ride_id] = payment_id

    return jsonify(payment), 201


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5001, debug=False)

