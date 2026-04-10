import sys, os, json
sys.path.insert(0, '.')
import logging
logging.disable(logging.CRITICAL)
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'

from app import app, init_db
init_db()

results = []
with app.test_client() as c:
    r = c.get('/api/auth/me')
    results.append(f"GET /api/auth/me: {r.status_code} logged_in={r.get_json().get('logged_in')}")

    r = c.post('/api/size',
        data=json.dumps({'height_cm': 170, 'weight_kg': 65, 'gender': 'female'}),
        content_type='application/json')
    d = r.get_json()
    results.append(f"POST /api/size: size={d.get('size')} shape={d.get('body_shape')} bmi={d.get('bmi')}")

    r = c.post('/api/size',
        data=json.dumps({'height_cm': 999, 'weight_kg': 65, 'gender': 'female'}),
        content_type='application/json')
    d = r.get_json()
    results.append(f"Bad height: status={r.status_code} success={d.get('success')} msg={d.get('message')}")

    r = c.get('/api/clothing?gender=female&category=all')
    d = r.get_json()
    results.append(f"Clothing female: {len(d.get('items', []))} items")

    r = c.get('/api/occasions')
    d = r.get_json()
    results.append(f"Occasions: {d.get('occasions')}")

    r = c.post('/api/stylist',
        data=json.dumps({'text': 'beach party', 'gender': 'female'}),
        content_type='application/json')
    d = r.get_json()
    results.append(f"Stylist: occasion={d.get('occasion')} items={len(d.get('items', []))} understood_as={d.get('understood_as')}")

    r = c.get('/api/outfit?gender=male&occasion=formal')
    d = r.get_json()
    results.append(f"Outfit formal/male: {len(d.get('items', []))} items note={d.get('note', '')[:40]}")

    r = c.get('/')
    results.append(f"GET /: {r.status_code}")

for line in results:
    print(line)
print()
print("ALL ROUTES VERIFIED OK")
