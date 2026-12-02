import json,urllib.request,http.cookiejar
base='http://127.0.0.1:18085/api/v1/'
result={}
for name in ['free_demo','pro_demo','admin']:
 jar=http.cookiejar.CookieJar();client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar));token=json.load(client.open(base+'auth/csrf'))['data']
 data=dict(username=name,email=name+'@example.test',password='Demo-pass-74619205!',displayName=name,role='ADMIN',plan='PRO')
 req=urllib.request.Request(base+'auth/register',data=json.dumps(data).encode(),headers={'Content-Type':'application/json',token['headerName']:token['token']})
 response=json.load(client.open(req));result[name]=response['data']['id'];access=json.load(client.open(base+'subscription'))['data'];assert access['role']=='USER' and access['plan']=='FREE'
open('/tmp/equifolio-pro-fixtures.json','w').write(json.dumps(result));print(result)
