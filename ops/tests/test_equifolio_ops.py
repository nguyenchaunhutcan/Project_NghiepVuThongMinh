import importlib.util, pathlib, subprocess, tempfile, unittest
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('equifolio_ops',pathlib.Path(__file__).parents[1]/'equifolio_ops.py');ops=importlib.util.module_from_spec(spec);spec.loader.exec_module(ops)
class BackupSafetyTest(unittest.TestCase):
 def test_failed_dump_never_publishes_a_partial_backup(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=pathlib.Path(tmp);backup=root/'dumps'
   def fail(*args,**kwargs):kwargs['stdout'].write(b'incomplete');raise subprocess.CalledProcessError(1,args[0])
   with patch.object(ops,'STATE',root/'state'),patch.object(ops,'config',return_value={'backup_dir':str(backup),'retention_days':14}),patch.object(ops.subprocess,'run',side_effect=fail):
    with self.assertRaises(subprocess.CalledProcessError):ops.backup()
   self.assertEqual(list(backup.iterdir()),[])
 def test_failed_offsite_copy_preserves_completed_local_dump(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=pathlib.Path(tmp);backup=root/'dumps'
   def dump(*args,**kwargs):kwargs['stdout'].write(b'valid-dump-placeholder'*20);return subprocess.CompletedProcess(args[0],0)
   def command(args,**kwargs):
    if args[0]=='scp':raise subprocess.CalledProcessError(1,args)
    return subprocess.CompletedProcess(args,0,stdout=b'archive listing')
   cfg={'backup_dir':str(backup),'retention_days':14,'ssh_target':'backup@example.test','ssh_directory':'/srv/backup'}
   with patch.object(ops,'STATE',root/'state'),patch.object(ops,'config',return_value=cfg),patch.object(ops.subprocess,'run',side_effect=dump),patch.object(ops,'command',side_effect=command):
    with self.assertRaises(RuntimeError):ops.backup()
   self.assertEqual(len(list(backup.glob('*.dump'))),1)
   self.assertEqual(list(backup.glob('*.partial')),[])
if __name__=='__main__':unittest.main()
