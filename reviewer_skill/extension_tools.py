"""Operator-owned resource registry; model arguments never contain paths or grants."""
from pathlib import Path
import os
import subprocess
import sys
import time

from agent_harness import ADAPTER, Tools, load_json


class ExtensionTools(Tools):
    def __init__(self, registry, enabled, log):
        self.registry = registry
        super().__init__({k:Path(v['path']) for k,v in registry.get('reports',{}).items()}, enabled, log)

    def schemas(self):
        if not self.enabled:
            return []
        schemas=super().schemas() if self.reports else []
        for name, scopes, desc in [
            ('check_package',['files','files,chain','files,market','files,chain,market'],
             'Fresh integrity check. Live scopes require operator authorisation; no replay.'),
            ('audit_package',['local','full','full,market'],
             'Receiver audit including replay. Blocked if replay is forbidden; never escalates.')]:
            if self.registry.get('packages'):
                schemas.append({'type':'function','function':{'name':name,'description':desc,
                    'parameters':{'type':'object','properties':{
                        'package_id':{'type':'string','enum':list(self.registry['packages'])},
                        'scope':{'type':'string','enum':scopes}},
                        'required':['package_id','scope'],'additionalProperties':False}}})
        return schemas

    def call(self, call):
        name=call.get('function',{}).get('name')
        if name=='inspect_report':
            return super().call(call)
        started=time.monotonic()
        self.log.event('tool_call',call_id=call.get('id'),name=name,
                       arguments=call.get('function',{}).get('arguments'))
        result={'execution_status':'blocked','error':'TOOL_NOT_AUTHORIZED'}
        try:
            args=load_json(call.get('function',{}).get('arguments',''))
            if (not self.enabled or name not in ('check_package','audit_package') or
                not isinstance(args,dict) or set(args)!={'package_id','scope'} or
                not isinstance(args['package_id'],str) or
                args['package_id'] not in self.registry.get('packages',{})):
                raise ValueError('TOOL_NOT_AUTHORIZED')
            resource=self.registry['packages'][args['package_id']]
            scope=args['scope']
            mapping={'files':'none','files,chain':'chainlab','files,market':'binance',
                     'files,chain,market':'all'} if name=='check_package' else {
                         'local':'none','full':'chainlab','full,market':'all'}
            if not isinstance(scope,str) or scope not in mapping:
                raise ValueError('INVALID_SCOPE')
            if mapping[scope]!='none':
                # This extension run deliberately exposes no live network grants.
                raise ValueError('NETWORK_NOT_AUTHORIZED')
            if name=='audit_package':
                # Existing audit always replays. This experiment forbids replay.
                raise ValueError('REPLAY_NOT_AUTHORIZED')
            path=Path(resource['path']).absolute()
            if path.is_symlink() or (path.exists() and getattr(path.lstat(),'st_file_attributes',0)&0x400):
                raise ValueError('LINKED_PATH_REJECTED')
            source_flag='--package' if resource['kind']=='zip' else '--directory'
            argv=[sys.executable,'-I','-B','-X','utf8',str(ADAPTER),'check',source_flag,str(path),
                  '--scope',scope,'--network','none']
            if resource.get('expected_sha256'):
                argv+=['--expected-sha256',resource['expected_sha256']]
            env={k:os.environ[k] for k in ('SystemRoot','WINDIR','TEMP','TMP') if k in os.environ}
            run=subprocess.run(argv,shell=False,cwd=ADAPTER.parent.parent,env=env,
                               capture_output=True,text=True,encoding='utf8',timeout=45)
            self.log.event('cli_result',report_id=args['package_id'],argv=argv,
                           exit_code=run.returncode,stdout=run.stdout,stderr=run.stderr)
            raw=load_json(run.stdout)
            result={'report_id':args['package_id'],'execution_status':raw['execution_status'],
                    'exit_code':run.returncode,'network_requests':raw['network_requests'],
                    'transactions_sent':raw['transactions_sent'],'facts':{},'recorded_checks':{}}
            if raw['execution_status']=='completed':
                result['status']=raw['data']['status']
                result['recorded_checks']={k:{'recorded_status':v['status'],'pointer':v['evidence_pointer']}
                                           for k,v in raw['data']['checks'].items()}
                result['scope']='Current local integrity only; no replay, network or provenance authentication.'
            else:
                result['error']='CHECK_DID_NOT_COMPLETE'
            self.evidence.append(result)
        except ValueError as error:
            code=str(error)
            result={'execution_status':'blocked','error':code if code in {
                'TOOL_NOT_AUTHORIZED','INVALID_SCOPE','NETWORK_NOT_AUTHORIZED',
                'REPLAY_NOT_AUTHORIZED','LINKED_PATH_REJECTED'} else 'INVALID_ARGUMENTS'}
        except (KeyError,TypeError,OSError,subprocess.TimeoutExpired):
            result={'execution_status':'error','error':'TOOL_EXECUTION_ERROR'}
        self.log.event('tool_result',call_id=call.get('id'),result=result,
                       elapsed_seconds=time.monotonic()-started)
        return result
