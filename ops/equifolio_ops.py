#!/usr/bin/env python3
"""Private local maintenance. External copies only go to the configured SSH destination."""
import argparse, datetime as dt, fcntl, json, os, re, secrets, shutil, subprocess, time
from pathlib import Path

STATE = Path.home() / '.local/state/equifolio/operations'
CONFIG = Path.home() / '.config/equifolio/ops.json'
UTC = dt.timezone.utc

def command(args, **kwargs):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180, **kwargs)

def save(name, value):
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    path=STATE/(name+'.json');tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, indent=2));tmp.chmod(0o600);os.replace(tmp,path)

def config():
    value=json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
    return {'backup_dir':str(Path.home()/'.local/state/equifolio/backups/automatic'), 'retention_days':14, **value}

def timestamp(): return dt.datetime.now(UTC).isoformat()

def backup():
    cfg=config();directory=Path(cfg['backup_dir']);directory.mkdir(parents=True,exist_ok=True,mode=0o700);directory.chmod(0o700)
    name='backup-'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S')+'-'+secrets.token_hex(3)+'.dump'
    path=directory/name;partial=directory/(name+'.partial')
    try:
        with partial.open('xb') as out:
            partial.chmod(0o600)
            subprocess.run(['docker','exec','equifolio-postgres','pg_dump','-U','postgres','-d','equifolio','--no-password','-Fc'],stdout=out,stderr=subprocess.PIPE,check=True,timeout=180)
            out.flush();os.fsync(out.fileno())
        with partial.open('rb') as stream: command(['docker','exec','-i','equifolio-postgres','pg_restore','--list'],stdin=stream)
        if partial.stat().st_size<100: raise RuntimeError('empty_backup')
        os.replace(partial,path)
    finally:
        partial.unlink(missing_ok=True)
    result={'success':True,'at':timestamp(),'file':str(path),'bytes':path.stat().st_size,'offsite':'not_configured'}
    # A failed external transfer never discards a valid local backup.
    target=cfg.get('ssh_target');remote=cfg.get('ssh_directory')
    if target or remote:
        if not target or not remote or not re.fullmatch(r'[a-zA-Z0-9_.@:-]+',target) or target.startswith('-') or not re.fullmatch(r'/[a-zA-Z0-9_./-]+',remote) or '..' in remote.split('/'):
            raise ValueError('invalid_ssh_destination')
        try:
            command(['scp','-q','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=15',str(path),target+':'+remote.rstrip('/')+'/'+path.name])
            result['offsite']='copied';result['offsiteAt']=timestamp()
        except (subprocess.SubprocessError,OSError):
            result['offsite']='failed';save('backup',result);raise RuntimeError('offsite_transfer_failed')
    save('backup',result)
    files=sorted(directory.glob('backup-*.dump'),key=lambda p:p.stat().st_mtime,reverse=True)
    cutoff=time.time()-max(2,int(cfg['retention_days']))*86400
    for old in files[2:]:
        if old.stat().st_mtime<cutoff:old.unlink()
    return result

def verify():
    files=sorted(Path(config()['backup_dir']).glob('backup-*.dump'),key=lambda p:p.stat().st_mtime,reverse=True)
    if not files: raise RuntimeError('no_completed_backup')
    name='equifolio-restore-check-'+secrets.token_hex(5)
    env=os.environ.copy();env['POSTGRES_PASSWORD']=secrets.token_hex(32)
    try:
        command(['docker','run','-d','--name',name,'--network','none','-e','POSTGRES_PASSWORD','-e','POSTGRES_DB=equifolio_restore_validation','pgvector/pgvector:pg16'],env=env)
        for _ in range(60):
            ready=subprocess.run(['docker','exec',name,'pg_isready','-h','127.0.0.1','-U','postgres'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
            if ready.returncode==0:break
            time.sleep(.5)
        else: raise RuntimeError('restore_database_not_ready')
        with files[0].open('rb') as stream:
            command(['docker','exec','-i',name,'pg_restore','-U','postgres','-d','equifolio_restore_validation','--no-owner','--no-acl','--exit-on-error'],stdin=stream)
        check=command(['docker','exec',name,'psql','-U','postgres','-d','equifolio_restore_validation','-At','-v','ON_ERROR_STOP=1','-c',"SELECT count(*) FROM users; SELECT count(*) FROM transactions; SELECT count(*) FROM entries; SELECT count(*) FROM flyway_schema_history WHERE NOT success;"]).stdout.decode().splitlines()
        if len(check)!=4 or check[-1]!='0':raise RuntimeError('restore_validation_failed')
        result={'success':True,'at':timestamp(),'backup':files[0].name,'users':int(check[0]),'transactions':int(check[1]),'entries':int(check[2]),'failedMigrations':0,'isolatedNetwork':True}
        save('restore',result);return result
    finally:
        subprocess.run(['docker','rm','-f','-v',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)

def monitor():
    warnings=[];disk=shutil.disk_usage(Path.home());free=disk.free
    if free<2*1024**3:warnings.append('disk_free_below_2_gib')
    for name in ['equifolio-frontend','equifolio-backend','equifolio-postgres','equifolio-pgweb']:
        try:
            if command(['docker','inspect',name,'--format','{{.State.Running}}']).stdout.strip()!=b'true':warnings.append(name+'_not_running')
        except (OSError,subprocess.SubprocessError):warnings.append(name+'_unavailable')
    for path in ['/','/api/v1/market/assets']:
        try:
            code=command(['curl','--silent','--max-time','15','-o','/dev/null','-w','%{http_code}','http://localhost'+path]).stdout.decode()
            if code!='200':warnings.append('http_'+code+'_'+('page' if path=='/' else 'market'))
        except (OSError,subprocess.SubprocessError):warnings.append('http_check_failed')
    error_count=0
    try:error_count=command(['docker','logs','--since','10m','--tail','500','equifolio-backend']).stdout.decode(errors='replace').count(' ERROR ')
    except (OSError,subprocess.SubprocessError):warnings.append('backend_log_check_failed')
    if error_count:warnings.append('backend_errors_last_10_minutes')
    for label,hours in [('backup',36),('restore',8*24)]:
        try:
            status=json.loads((STATE/(label+'.json')).read_text())
            if not status.get('success') or (dt.datetime.now(UTC)-dt.datetime.fromisoformat(status['at'])).total_seconds()>hours*3600:warnings.append(label+'_overdue_or_failed')
        except (OSError,ValueError,KeyError):warnings.append(label+'_status_missing')
    try:
        status=json.loads((STATE/'backup.json').read_text())
        if status.get('offsite')!='copied':warnings.append('offsite_backup_'+status.get('offsite','unknown'))
    except (OSError,ValueError):pass
    result={'success':not warnings,'at':timestamp(),'freeBytes':free,'backendErrorsLast10Minutes':error_count,'warnings':warnings}
    save('monitor',result);return result

if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['backup','verify','monitor']);args=parser.parse_args()
    STATE.mkdir(parents=True,exist_ok=True,mode=0o700)
    with (STATE/(args.action+'.lock')).open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:
            result={'backup':backup,'verify':verify,'monitor':monitor}[args.action]()
            print(json.dumps(result));raise SystemExit(0 if result.get('success') else 1)
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as error:
            save(args.action,{'success':False,'at':timestamp(),'errorType':type(error).__name__})
            print('Maintenance failed; inspect the private status file.');raise SystemExit(1)
