锘縤mport pytest
import requests

BASE = 'http://localhost:8000'
TOKEN = None
HEADERS = {}

def setup_module():
    global TOKEN, HEADERS
    r = requests.post(BASE + '/api/auth/login', json={'username': 'admin', 'password': 'admin123'})
    assert r.status_code == 200
    TOKEN = r.json()['token']
    HEADERS = {'Authorization': 'Bearer ' + TOKEN}

class TestHealth:
    def test_health(self):
        r = requests.get(BASE + '/api/health')
        assert r.status_code == 200
        assert r.json()['status'] == 'ok'

class TestRoomFlow:
    def test_list_rooms(self):
        r = requests.get(BASE + '/api/rooms', headers=HEADERS)
        assert r.status_code == 200
        assert len(r.json()) > 0

    def test_room_status_change_creates_task(self):
        rooms = requests.get(BASE + '/api/rooms', headers=HEADERS).json()
        avail = [r for r in rooms if r['status'] == 'available']
        if not avail:
            pytest.skip('No available rooms')
        room = avail[0]
        r = requests.put(BASE + '/api/rooms/' + room['id'], headers=HEADERS,
            json={'status': 'dirty', 'status_change_reason': 'test'})
        assert r.status_code == 200
        tasks = requests.get(BASE + '/api/cleaning/tasks', headers=HEADERS).json()
        assert any(t.get('room', {}).get('room_number') == room['room_number'] for t in tasks)
        requests.put(BASE + '/api/rooms/' + room['id'], headers=HEADERS,
            json={'status': 'available', 'status_change_reason': 'restore'})

class TestBookingFlow:
    def test_full_booking_cycle(self):
        rooms = requests.get(BASE + '/api/rooms', headers=HEADERS).json()
        avail = [r for r in rooms if r['status'] == 'available']
        if not avail:
            pytest.skip('No available rooms')
        room = avail[0]

        booking_data = {
            'guest_name': 'E2ETest',
            'guest_id_card': '999999999999999999',
            'guest_phone': '13800000000',
            'room_id': room['id'],
            'source': 'walk_in',
            'expected_check_in': '2026-12-01T14:00:00',
            'expected_check_out': '2026-12-03T12:00:00',
            'room_price': room['room_type']['base_price'],
            'deposit': 200
        }
        r = requests.post(BASE + '/api/bookings', json=booking_data, headers=HEADERS)
        assert r.status_code == 200
        booking = r.json()
        assert booking['status'] == 'confirmed'

        r2 = requests.get(BASE + '/api/rooms/' + room['id'], headers=HEADERS)
        assert r2.json()['status'] == 'reserved'

        r = requests.post(BASE + '/api/bookings/' + booking['id'] + '/check-in',
            json={'payment_method': 'cash'}, headers=HEADERS)
        assert r.status_code == 200

        r2 = requests.get(BASE + '/api/rooms/' + room['id'], headers=HEADERS)
        assert r2.json()['status'] == 'occupied'

        r = requests.post(BASE + '/api/bookings/' + booking['id'] + '/check-out',
            json={}, headers=HEADERS)
        assert r.status_code == 200

        r2 = requests.get(BASE + '/api/rooms/' + room['id'], headers=HEADERS)
        assert r2.json()['status'] == 'dirty'

        tasks = requests.get(BASE + '/api/cleaning/tasks', headers=HEADERS).json()
        task = next((t for t in tasks if t.get('room', {}).get('room_number') == room['room_number']), None)
        if task:
            r = requests.post(BASE + '/api/cleaning/tasks/' + task['id'] + '/complete',
                json={'cleaner_name': 'test', 'remark': 'E2E test'}, headers=HEADERS)
            assert r.status_code == 200

        r2 = requests.get(BASE + '/api/rooms/' + room['id'], headers=HEADERS)
        assert r2.json()['status'] == 'available'

class TestDashboard:
    def test_stats(self):
        r = requests.get(BASE + '/api/dashboard/stats', headers=HEADERS)
        assert r.status_code == 200
        data = r.json()
        assert 'total_rooms' in data
        assert 'occupied_rooms' in data

    def test_revenue_trend(self):
        r = requests.get(BASE + '/api/dashboard/revenue-trend', headers=HEADERS)
        assert r.status_code == 200
        data = r.json()
        assert 'days' in data
        assert 'revenues' in data

class TestAuth:
    def test_login_fail(self):
        r = requests.post(BASE + '/api/auth/login', json={'username': 'bad', 'password': 'bad'})
        assert r.status_code == 401

    def test_rooms_public(self):
        r = requests.get(BASE + '/api/rooms')
        assert r.status_code == 200
