import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from flask import Blueprint, request, jsonify, Response
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

wfms_proxy_bp = Blueprint('wfms_proxy', __name__)

WFMS_BASE_URL = "https://eg.hbl.in:5100/api"
WFMS_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

def _forward_json_response(resp):
    try:
        resp.json()
        return Response(resp.content, status=resp.status_code, mimetype='application/json')
    except Exception:
        snippet = (resp.text or '').strip()[:200]
        return jsonify({
            'status': False,
            'message': f'WFMS server returned non-JSON response (HTTP {resp.status_code})' + (f': {snippet}' if snippet else '')
        }), resp.status_code

@wfms_proxy_bp.route('/wfms_proxy', methods=['POST'])
def wfms_proxy():
    action = request.form.get('action') or ''

    if action == 'login':
        user = request.form.get('user', '')
        password = request.form.get('pass', '')

        try:
            resp = requests.post(
                f"{WFMS_BASE_URL}/login",
                json={"username": user, "password": password},
                headers={
                    "Content-Type": "application/json",
                    "x-app-module": "WFMS2",
                    "User-Agent": WFMS_USER_AGENT
                },
                timeout=30,
                verify=False
            )
            return _forward_json_response(resp)
        except Exception as e:
            return jsonify({'status': False, 'message': f'Login Connection Error: {e}'})

    elif action == 'get_assignments':
        token = request.form.get('token', '')

        try:
            resp = requests.get(
                f"{WFMS_BASE_URL}/activity/all?pageNo=1&pageSize=500&dashboard=1",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                    "x-app-module": "WFMS2",
                    "User-Agent": WFMS_USER_AGENT
                },
                timeout=30,
                verify=False
            )
            return _forward_json_response(resp)
        except Exception as e:
            return jsonify({'status': False, 'message': f'Connection Error: {e}'})

    elif action == 'get_all_stations':
        token = request.form.get('token', '')

        try:
            resp = requests.get(
                f"{WFMS_BASE_URL}/stations",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                    "x-app-module": "WFMS2",
                    "User-Agent": WFMS_USER_AGENT
                },
                timeout=30,
                verify=False
            )
            return _forward_json_response(resp)
        except Exception as e:
            return jsonify({'status': False, 'message': f'Stations Connection Error: {e}'})

    return jsonify({'status': False, 'message': f'Unknown action: {action}'})
