"""Run only against a disposable database/backend; this creates and changes a test account."""
import http.cookiejar
import json
import os
import urllib.request
import urllib.error
import uuid

base = os.environ.get('ACCOUNT_TEST_BASE_URL', 'http://127.0.0.1:18080')
assert ':18080' in base, 'Use the isolated test backend, never production'
jar = http.cookiejar.CookieJar()
client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

def call(path, method='GET', body=None, cookie=None):
    headers = {'Content-Type': 'application/json'}
    if cookie: headers['Cookie'] = cookie
    request = urllib.request.Request(base + '/api/v1/' + path, data=json.dumps(body).encode() if body is not None else None, headers=headers, method=method)
    opener = urllib.request.build_opener() if cookie else client
    try:
        with opener.open(request, timeout=20) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)

suffix = uuid.uuid4().hex[:12]
username = 'account_test_' + suffix
email = username + '@example.test'
password = 'Initial-password-' + suffix
new_password = 'Changed-password-' + suffix
assert call('account/me')[0] == 401
assert call('auth/register', 'POST', {'username': username, 'email': email, 'password': '123456'})[0] == 400
assert call('auth/register', 'POST', {'username': username, 'email': email, 'password': 'ắ' * 25})[0] == 400
status, result = call('auth/register', 'POST', {'username': username, 'email': email, 'password': password, 'displayName': 'Tài khoản kiểm tra'})
assert status == 200, result
user_id = result['data']['id']
old_cookie = '; '.join(c.name + '=' + c.value for c in jar)
status, account = call('account/me')
assert status == 200 and account['data']['displayName'] == 'Tài khoản kiểm tra'
assert not {'passwordHash', 'credentialVersion', 'rowVersion'}.intersection(account['data'])
assert call('auth/register', 'POST', {'username': username.upper(), 'email': 'other_' + email, 'password': password})[0] == 400
assert call('account/profile', 'PUT', {'username': username, 'email': email, 'displayName': 'Tên mới'})[0] == 200
renamed = username + '_new'
updated_email = 'new_' + email
assert call('account/profile', 'PUT', {'username': renamed, 'email': updated_email, 'currentPassword': 'wrong', 'displayName': 'Tên mới'})[0] == 400
assert call('account/me')[1]['data']['username'] == username
assert call('account/profile', 'PUT', {'username': renamed, 'email': updated_email, 'currentPassword': password, 'displayName': 'Tên mới', 'id': 1})[0] == 200
assert call('account/me')[1]['data']['id'] == user_id
assert call('auth/me', cookie=old_cookie)[0] == 200
assert call('account/password', 'POST', {'currentPassword': password, 'newPassword': 'short'})[0] == 400
assert call('account/password', 'POST', {'currentPassword': 'wrong', 'newPassword': new_password})[0] == 400
assert call('account/password', 'POST', {'currentPassword': password, 'newPassword': password})[0] == 400
assert call('account/password', 'POST', {'currentPassword': password, 'newPassword': new_password})[0] == 200
assert call('auth/me', cookie=old_cookie)[0] == 401
assert call('account/me', cookie=old_cookie)[0] == 401
assert call('auth/login', 'POST', {'usernameOrEmail': renamed, 'password': password})[0] == 401
assert call('auth/login', 'POST', {'usernameOrEmail': updated_email.upper(), 'password': new_password})[0] == 200
status, updated = call('account/me')
assert status == 200 and updated['data']['username'] == renamed
assert updated['data']['riskScore'] == account['data']['riskScore']
print(json.dumps({'success': True, 'isolated_backend': True, 'checks': ['anonymous blocked', 'registration minimum', 'UTF8 limit', 'register and cookie', 'private fields hidden', 'duplicate username', 'name edit', 'identity confirmation', 'ignore supplied id', 'unchanged survey', 'old tokens revoked', 'old password rejected', 'new email/password login']}))
