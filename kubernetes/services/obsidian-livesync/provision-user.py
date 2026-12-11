"""Provision one CouchDB database and its database-scoped LiveSync user."""
import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = 'http://obsidian-livesync-svc-couchdb:5984'
DATABASE = 'obsidiannotes'
USER = os.environ['SYNC_USERNAME']
PASSWORD = os.environ['SYNC_PASSWORD']
ADMIN = (os.environ['COUCHDB_ADMIN_USER'], os.environ['COUCHDB_ADMIN_PASSWORD'])
MANAGER = 'pi-kube-obsidian-livesync'


def request(method, path, body=None, credentials=ADMIN, missing_ok=False, auth_failure_ok=False):
    token = base64.b64encode((':'.join(credentials)).encode()).decode()
    headers = {'Authorization': 'Basic ' + token}
    data = None
    if body is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            raw = response.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        if (missing_ok and exc.code == 404) or (auth_failure_ok and exc.code == 401):
            return None
        raise RuntimeError(f'{method} {path} failed with HTTP {exc.code}') from None


def main():
    for attempt in range(30):
        try:
            request('GET', '/_up')
            break
        except (OSError, RuntimeError):
            if attempt == 29:
                raise
            time.sleep(2)

    db_path = '/' + urllib.parse.quote(DATABASE, safe='')
    user_path = '/_users/' + urllib.parse.quote('org.couchdb.user:' + USER, safe=':')
    database = request('GET', db_path, missing_ok=True)
    user = request('GET', user_path, missing_ok=True)
    if user is not None and user.get('gitopsManagedBy') != MANAGER:
        raise RuntimeError('Existing CouchDB user is not managed by this job')
    if database is None:
        if user is not None:
            raise RuntimeError('Managed user exists but database is missing; refusing to recreate it')
        request('PUT', db_path, {})
        print('Created LiveSync database')
    if user is None:
        user = {'_id': 'org.couchdb.user:' + USER, 'name': USER,
                'type': 'user', 'roles': [], 'gitopsManagedBy': MANAGER,
                'password': PASSWORD}
        request('PUT', user_path, user)
        print('Created LiveSync user')
    else:
        session = request('GET', '/_session', credentials=(USER, PASSWORD), auth_failure_ok=True)
        if not session or session.get('userCtx', {}).get('name') != USER:
            user['password'] = PASSWORD
            request('PUT', user_path, user)
            print('Updated LiveSync user password')

    security_path = db_path + '/_security'
    security = request('GET', security_path)
    admins = security.setdefault('admins', {})
    names = admins.setdefault('names', [])
    admins.setdefault('roles', [])
    if USER not in names:
        names.append(USER)
        request('PUT', security_path, security)
        print('Granted database administrator access')
    request('GET', db_path, credentials=(USER, PASSWORD))
    print('LiveSync user can access its database')


if __name__ == '__main__':
    main()
