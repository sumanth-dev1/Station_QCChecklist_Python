import sys, os, re
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import hashlib, requests, urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
from flask import Blueprint, request, jsonify, session
from db import get_connection

upload_to_wfms_bp = Blueprint('upload_to_wfms', __name__)

WFMS_BASE_URL = "https://eg.hbl.in:5100/api"
WFMS_ACTIVITY = "Wayside QA Audit"
WFMS_FILE = "Wayside QA Audit Report"
WFMS_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"


def _post_wfms_file(url, data, file_path, file_name, token):
    headers = {
        'Authorization': f'Bearer {token}',
        'x-app-module': 'WFMS2',
        'User-Agent': WFMS_USER_AGENT
    }
    try:
        with open(file_path, 'rb') as f:
            files = {'file': (file_name, f, 'application/pdf')}
            resp = requests.post(url, headers=headers, data=data, files=files, verify=False, timeout=60)
        try:
            decoded = resp.json()
            if isinstance(decoded, dict):
                return bool(resp.ok and decoded.get('status', False)), decoded
        except Exception:
            pass
        snippet = re.sub(r'<[^>]*>', ' ', resp.text or '').strip()
        snippet = re.sub(r'\s+', ' ', snippet)[:200]
        return False, {
            'status': False,
            'message': f'Invalid response from WFMS (HTTP {resp.status_code})' + (f': {snippet}' if snippet else '')
        }
    except requests.exceptions.Timeout:
        return False, {
            'status': False,
            'message': 'WFMS Server timed out after 60 seconds. The server at eg.hbl.in:5100 took too long to process the report.'
        }
    except Exception as e:
        return False, {'status': False, 'message': f'WFMS Connection Failed: {e}'}


@upload_to_wfms_bp.route('/upload_to_wfms', methods=['POST'])
@upload_to_wfms_bp.route('/upload-to-wfms', methods=['POST'])
def upload_to_wfms():
    if 'username' not in session and not request.form.get('wfms_token'):
        return jsonify({'success': False, 'message': 'Unauthorized access. Please log in.'})

    report_id = request.form.get('reportId')
    file_name_param = request.form.get('fileName') or request.form.get('file_name')
    wfms_token = request.form.get('wfms_token', '')
    wfms_station_name = request.form.get('wfms_station_name', '')
    activity_id = request.form.get('activityId')
    doc_id = request.form.get('docId')

    if not wfms_token or not wfms_station_name or wfms_station_name == 'undefined':
        return jsonify({'success': False, 'message': 'WFMS Authentication or Station selection missing. Please select a station from the dropdown.'})

    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True, buffered=True)

        # Ensure last_uploaded_hash column exists on report table
        try:
            cursor.execute("ALTER TABLE `report` ADD COLUMN `last_uploaded_hash` VARCHAR(200) DEFAULT NULL")
        except Exception:
            pass

        report = None
        if report_id and report_id not in ['undefined', 'null', '']:
            cursor.execute("SELECT id, file_name, last_uploaded_hash FROM report WHERE id = %s", (report_id,))
            report = cursor.fetchone()

        if not report and file_name_param:
            cursor.execute("SELECT id, file_name, last_uploaded_hash FROM report WHERE file_name = %s", (file_name_param,))
            report = cursor.fetchone()

        if not report:
            return jsonify({'success': False, 'message': 'Report not found in local database.'})

        rep_id = report['id']
        file_name = report['file_name']
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        file_path = os.path.join(base_dir, 'uploads', 'reports', file_name)

        if not os.path.exists(file_path):
            return jsonify({'success': False, 'message': f'Report file found in DB but missing on disk: {file_name}'})

        # 1. Direct Activity Document Upload (Advances WFMS Portal UI Revision)
        act_success = False
        act_json = {}
        if activity_id and doc_id and activity_id not in ['undefined', 'null', ''] and doc_id not in ['undefined', 'null', '']:
            act_data = {'activityId': activity_id, 'docId': doc_id}
            act_success, act_json = _post_wfms_file(
                f"{WFMS_BASE_URL}/activity/upload",
                act_data,
                file_path,
                file_name,
                wfms_token
            )

        # 2. Station File Record Linkage
        st_data = {
            'stationName': wfms_station_name,
            'activityName': WFMS_ACTIVITY,
            'fileName': WFMS_FILE
        }
        st_success, st_json = _post_wfms_file(
            f"{WFMS_BASE_URL}/station-file",
            st_data,
            file_path,
            file_name,
            wfms_token
        )

        if act_success or st_success:
            # 3. Update local record hash after successful upload
            try:
                with open(file_path, 'rb') as f:
                    local_hash = hashlib.sha256(f.read()).hexdigest()
                cursor.execute("UPDATE report SET last_uploaded_hash = %s WHERE id = %s", (local_hash, rep_id))
            except Exception:
                pass
            return jsonify({'success': True, 'message': 'Report pushed to WFMS Wayside activity successfully!'})
        else:
            err = st_json.get('message') or act_json.get('message') or 'WFMS rejected the upload.'
            return jsonify({'success': False, 'message': f'WFMS Error: {err}'})

    except Exception as e:
        return jsonify({'success': False, 'message': f'Server error: {e}'})
    finally:
        if conn and conn.is_connected():
            conn.close()
