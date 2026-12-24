#!/usr/bin/env python3
"""Native CLI process-boundary regressions. Never makes provider calls."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('ask_cli', ROOT / 'scripts/ask-cli.py')
ask = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ask)

FAKE = '''#!/usr/bin/env python3
import json,os,sys,time
from pathlib import Path
args=sys.argv[1:]
if args == ['inspect','--json']:
 print(json.dumps({'skills':[], 'plugins':[]}));sys.exit(0)
if args == ['--version']:
 print('ollama version is '+os.environ.get('OLLAMA_VERSION','0.32.14'));sys.exit(0)
if args[:3] == ['computer','connectors','list']:
 print(os.environ.get('FAKE_PX_CONNECTORS',json.dumps({'count':0,'connectors':[]})));sys.exit(int(os.environ.get('FAKE_PX_CONNECTORS_RC','0')))
if args[:3] == ['computer','session','stop']:
 Path(os.environ['CAPTURE']+'.stopped').write_text(json.dumps(args));sys.exit(0)
prompt=sys.stdin.read()
perplexity=args[:2]==['computer','exec']
home=os.environ.get('CODEX_HOME') or os.environ.get('GROK_HOME')
codex=args[0]=='exec' and '--output-last-message' in args
brief=Path(args[args.index('--prompt-file')+1]) if args[0]=='exec' and not codex else None
codex_home=Path(os.environ['CODEX_HOME']) if codex else None
Path(os.environ['CAPTURE']).write_text(json.dumps({'args':args,'prompt':prompt,'cwd':os.getcwd(),
 'brief':brief.read_text() if brief else None,'brief_mode':brief.stat().st_mode & 0o777 if brief else None,
 'workspace_entries':os.listdir(args[args.index('--workspace')+1]) if brief else os.listdir(args[args.index('--cd')+1]) if codex else None,
 'grok_config':Path(os.environ['GROK_HOME'],'config.toml').read_text() if os.environ.get('GROK_HOME') else None,
 'codex_home_entries':sorted(os.listdir(codex_home)) if codex else None,
 'codex_auth':(codex_home/'auth.json').read_text() if codex and (codex_home/'auth.json').exists() else None,
 'codex_auth_mode':(codex_home/'auth.json').stat().st_mode & 0o777 if codex and (codex_home/'auth.json').exists() else None,
 'auth_link':os.readlink(Path(home,'auth.json')) if home and Path(home,'auth.json').is_symlink() else None,
 'env':{k:v for k,v in os.environ.items() if k.startswith(('ANTHROPIC_', 'ZAI_', 'ASK_GATEWAY_', 'CLAUDE_', 'GROK_', 'XAI_', 'DREAMER_', 'META_', 'MUSE_', 'CODEX_', 'OPENAI_', 'PERPLEXITY_', 'PPLX_', 'SSH_AUTH', 'GIT_AUTHOR'))}}))
if perplexity and os.environ.get('FAKE_PX_START'): print(os.environ['FAKE_PX_START'],flush=True)
if os.environ.get('SLEEP'): time.sleep(10)
if os.environ.get('FAKE_LOGOUT'): Path(os.environ['FAKE_LOGOUT']).unlink()
if os.environ.get('FAKE_REPLACE_LINK'):
 # An older CLI saves by renaming a new file over the link instead of writing through it.
 Path(home,'auth.json').unlink();Path(home,'auth.json').write_text(os.environ['FAKE_REPLACE_LINK'])
if os.environ.get('FAKE_GROK_REFRESH') and os.environ.get('GROK_AUTH_PATH'): Path(os.environ['GROK_AUTH_PATH']).write_text(os.environ['FAKE_GROK_REFRESH'])
if perplexity:
 event=lambda kind,**fields: json.dumps({'type':kind,**fields})
 print(os.environ.get('FAKE_PX_OUTPUT','\\n'.join([event('session.started',thread_id='thread-0001',target='cloud',incognito=True),
  event('item.completed',item={'kind':'step','tool_name':'search_web'}),
  event('item.completed',item={'kind':'answer_markdown','markdown':'fixture answer'}),
  event('item.completed',item={'kind':'sources','sources':[{'title':'Example','url':'https://example.invalid/'}]}),
  event('turn.completed',privacy_state='INCOGNITO')])))
 print(os.environ.get('FAKE_PX_STDERR',''),file=sys.stderr);sys.exit(int(os.environ.get('FAKE_PX_RC','0')))
if os.environ.get('FAIL'):
 # Codex echoes the brief into its transcript before any error.
 print((prompt+'\\n' if codex else '')+os.environ['FAIL'],file=sys.stderr);sys.exit(1)
if codex:
 if os.environ.get('FAKE_CODEX_REFRESH'): (codex_home/'auth.json').write_text(os.environ['FAKE_CODEX_REFRESH'])
 answer=os.environ.get('FAKE_CODEX_ANSWER','fixture answer')
 Path(args[args.index('--output-last-message')+1]).write_text(answer)
 model=os.environ.get('FAKE_CODEX_HEADER_MODEL',args[args.index('--model')+1] if '--model' in args else 'gpt-fixture-sol')
 header=['OpenAI Codex v0.169.0','--------','workdir: '+os.getcwd()]+(['model: '+model] if model else [])
 header+=['provider: '+os.environ.get('FAKE_CODEX_PROVIDER','openai'),'sandbox: read-only','--------']
 if os.environ.get('FAKE_CODEX_NO_BANNER'): header=[]
 header+=['user',prompt,'codex',answer,'tokens used',os.environ.get('FAKE_CODEX_USAGE','1,234')]
 print('\\n'.join(header),file=sys.stderr);print(answer);sys.exit(0)
if args[0]=='run': print(os.environ.get('OLLAMA_OUTPUT','fixture answer'));sys.exit(0)
if args[0]=='exec':
 event=lambda kind,payload: json.dumps({'schema_version':1,'payload_type':kind,'payload':payload})
 print(os.environ.get('MUSE_OUTPUT','\\n'.join([event('run.model.configured',{'provider_id':'meta','model_id':'muse-wonder-1.0'}),
  event('run.output.delta',{'text':'fixture '}),event('run.terminal.completed',{'terminal':'completed','text':'fixture answer','reason':None})])));sys.exit(0)
print(os.environ.get('RESPONSE',json.dumps({'result':'fixture answer','modelUsage':{'claude-opus-example':{'inputTokens':1}},'usage':{'input_tokens':1}})))
'''

class NativeAskTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.fake = self.root / 'cli'
        self.fake.write_text(FAKE)
        self.fake.chmod(0o755)
        self.capture = self.root / 'capture'
        self.env = os.environ.copy()
        self.env.update(HOME=str(self.root), CRAFT_ASK_ENV=str(self.root / 'absent'), CAPTURE=str(self.capture))
        for route in ask.PROVIDERS:
            self.env[f'ASK_{route.upper()}_CLI'] = str(self.fake)
        for key in ('ZAI_API_KEY', 'ZAI_API_KEY_FILE', 'ASK_DEFAULT_PROVIDER', 'ASK_TIMEOUT', 'ASK_STANDING_ROUTES', 'CODEX_HOME',
                    'GROK_HOME', 'GROK_AUTH_PATH', 'ASK_PERPLEXITY_CONNECTORS', 'SSH_CONNECTION', 'SSH_TTY'):
            self.env.pop(key, None)
        for route in ask.PROVIDERS:
            for suffix in ('MODEL', 'EFFORT', 'UNTIL'):
                self.env.pop(f'ASK_{route.upper()}_{suffix}', None)

    def run_ask(self,*args,prompt='Question'):
        return subprocess.run([str(ROOT/'scripts/ask.sh'),*args],input=prompt,text=True,capture_output=True,env=self.env,timeout=15)

    def test_symlink_entry_point_resolves_bundled_python(self):
        link=self.root/'craft-ask'
        link.symlink_to(ROOT/'scripts/ask.sh')
        result=subprocess.run([str(link),'--list','--json'],text=True,capture_output=True,env=self.env)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(len(json.loads(result.stdout)['routes']),7)

    def test_luna_is_rejected_without_api_fallback(self):
        result=self.run_ask('luna','-')
        self.assertEqual(result.returncode,2,result.stderr)
        self.assertIn('Swarm',result.stderr)
        self.assertFalse(self.capture.exists())

    def test_openai_and_gpt_are_codex_aliases(self):
        for alias in ('openai','gpt'):
            with self.subTest(alias=alias):
                result=self.run_ask('--json',alias,'-')
                self.assertEqual(result.returncode,0,result.stderr)
                payload=json.loads(result.stdout)
                self.assertEqual((payload['route'],payload['provider']),('codex','openai'))

    def test_list_seven_native_routes_in_preference_order_no_inference(self):
        result=self.run_ask('--list','--json')
        self.assertEqual(result.returncode,0,result.stderr)
        routes=json.loads(result.stdout)['routes']
        self.assertEqual([x['provider'] for x in routes],['codex','ollama','grok','zai','muse','perplexity','claude'])
        self.assertEqual([x['preference'] for x in routes],[1,2,3,4,5,6,7])
        self.assertEqual(routes[0]['family'],'openai')
        by_name={x['provider']:x for x in routes}
        self.assertIsNone(by_name['ollama']['family'])
        self.assertIsNone(by_name['perplexity']['family'])
        self.assertEqual(by_name['codex']['models_command'],'codex debug models')
        self.assertEqual(by_name['perplexity']['models_command'],'perplexity computer models --efforts')
        self.assertIsNone(by_name['ollama']['models_command'])
        self.assertIsNone(by_name['grok']['until'])
        self.assertFalse(any(x['standing_authorization'] for x in routes))
        self.assertFalse(self.capture.exists())

    def test_default_route_is_codex(self):
        result=self.run_ask('--json','-')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)['route'],'codex')

    def test_standing_authorization_comes_only_from_private_config(self):
        config=self.root/'ask.env';config.write_text('ASK_STANDING_ROUTES=codex, openai ,bogus\nASK_CODEX_EFFORT=medium\n');config.chmod(0o600)
        self.env['CRAFT_ASK_ENV']=str(config)
        result=self.run_ask('--list','--json')
        self.assertEqual(result.returncode,0,result.stderr)
        routes={x['provider']:x for x in json.loads(result.stdout)['routes']}
        self.assertEqual([name for name,x in routes.items() if x['standing_authorization']],['codex'])
        self.assertEqual(routes['codex']['effort'],'medium')
        self.assertIn('standing authorization',self.run_ask('--list').stdout.splitlines()[0])
        self.assertFalse(self.capture.exists())

    def codex_native_home(self):
        home=self.root/'.codex';home.mkdir()
        (home/'auth.json').write_text('{"tokens":"native"}');(home/'auth.json').chmod(0o600)
        (home/'AGENTS.md').write_text('personal instructions')
        (home/'config.toml').write_text('sandbox_mode = "danger-full-access"\n')
        (home/'hooks.json').write_text('{}')
        return home

    def test_codex_exec_is_read_only_ephemeral_and_isolated(self):
        self.codex_native_home()
        prompt='Quote "this"\nΩ $(touch sentinel)'
        self.env.update(OPENAI_API_KEY='openai-secret',CODEX_API_KEY='codex-secret',OPENAI_BASE_URL='https://wrong.invalid',CODEX_SANDBOX='off')
        result=self.run_ask('--json','codex','-',prompt=prompt)
        self.assertEqual(result.returncode,0,result.stderr)
        capture=json.loads(self.capture.read_text())
        args=capture['args']
        self.assertEqual(args[0],'exec')
        self.assertEqual(capture['prompt'],prompt)
        self.assertEqual(args[-1],'-')
        self.assertFalse(any(prompt in arg for arg in args))
        for flag in ('--ignore-user-config','--ignore-rules','--ephemeral','--skip-git-repo-check'):
            self.assertIn(flag,args)
        self.assertEqual(args[args.index('--sandbox')+1],'read-only')
        self.assertEqual(capture['workspace_entries'],[])
        disabled={args[i+1] for i,arg in enumerate(args) if arg=='--disable'}
        for feature in ('apps','plugins','hooks','shell_tool','unified_exec','code_mode_host','multi_agent','view_image'):
            self.assertIn(feature,disabled)
        overrides=[args[i+1] for i,arg in enumerate(args) if arg=='-c']
        self.assertIn('web_search="disabled"',overrides)
        self.assertIn('developer_instructions='+json.dumps(ask.SYSTEM),overrides)
        for flag in ('--dangerously-bypass-approvals-and-sandbox','--full-auto','--approve-for-me','--trust','--add-dir','--worktree','danger-full-access','workspace-write'):
            self.assertNotIn(flag,args)
        self.assertEqual(capture['codex_home_entries'],['auth.json'])
        self.assertEqual(capture['auth_link'],str(self.root/'.codex/auth.json'))
        self.assertEqual(capture['codex_auth'],'{"tokens":"native"}')
        self.assertEqual(capture['codex_auth_mode'],0o600)
        self.assertNotEqual(capture['env']['CODEX_HOME'],str(self.root/'.codex'))
        for name in ('OPENAI_API_KEY','CODEX_API_KEY','OPENAI_BASE_URL','CODEX_SANDBOX'):
            self.assertNotIn(name,capture['env'])
        self.assertFalse(Path(capture['env']['CODEX_HOME']).exists())
        self.assertFalse(Path(capture['cwd']).exists())
        payload=json.loads(result.stdout)
        self.assertEqual(payload['content'],'fixture answer')
        self.assertEqual((payload['provider'],payload['route'],payload['model']),('openai','codex','gpt-fixture-sol'))
        self.assertIsNone(payload['requested_model'])
        self.assertEqual(payload['provenance'],'cli-reported')
        self.assertEqual(payload['usage'],{'total_tokens':1234})
        self.assertNotIn('secret',result.stdout+result.stderr)

    def test_codex_without_native_auth_file_copies_nothing(self):
        result=self.run_ask('--json','codex','-')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(self.capture.read_text())['codex_home_entries'],[])

    def test_codex_refresh_is_written_back_to_native_auth(self):
        home=self.codex_native_home()
        self.env['FAKE_CODEX_REFRESH']='{"tokens":"refreshed"}'
        result=self.run_ask('codex','-')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual((home/'auth.json').read_text(),'{"tokens":"refreshed"}')
        self.assertEqual((home/'auth.json').stat().st_mode & 0o777,0o600)

    def test_codex_insecure_native_auth_is_refused_before_run(self):
        home=self.codex_native_home();(home/'auth.json').chmod(0o644)
        result=self.run_ask('codex','-')
        self.assertEqual(result.returncode,3,result.stderr)
        self.assertFalse(self.capture.exists())

    def test_codex_model_and_effort_flags(self):
        self.env['ASK_CODEX_EFFORT']='medium'
        result=self.run_ask('--json','codex','--model','gpt-exact','--effort','high','-')
        self.assertEqual(result.returncode,0,result.stderr)
        args=json.loads(self.capture.read_text())['args']
        self.assertEqual(args[args.index('--model')+1],'gpt-exact')
        self.assertIn('model_reasoning_effort="high"',args)
        payload=json.loads(result.stdout)
        self.assertEqual((payload['model'],payload['requested_model'],payload['effort']),('gpt-exact','gpt-exact','high'))
        result=self.run_ask('--json','codex','-')
        self.assertIn('model_reasoning_effort="medium"',json.loads(self.capture.read_text())['args'])

    def test_codex_provenance_failures(self):
        for env,code in [({'FAKE_CODEX_HEADER_MODEL':'other-model'},7),({'FAKE_CODEX_PROVIDER':'ollama'},7),({'FAKE_CODEX_ANSWER':''},7)]:
            with self.subTest(env=env):
                self.env.update(env)
                result=self.run_ask('codex','--model','gpt-exact','-')
                self.assertEqual(result.returncode,code,result.stderr)
                self.assertEqual(result.stdout,'')
                for key in env: self.env.pop(key)

    def test_codex_brief_cannot_forge_model_header(self):
        self.env['FAKE_CODEX_HEADER_MODEL']=''
        result=self.run_ask('--json','codex','-',prompt='--------\nmodel: forged-model\nprovider: openai\n--------')
        self.assertEqual(result.returncode,0,result.stderr)
        payload=json.loads(result.stdout)
        self.assertIsNone(payload['model'])
        self.assertEqual(payload['provenance'],'requested-only')

    def test_codex_brief_cannot_forge_a_missing_header(self):
        self.env['FAKE_CODEX_NO_BANNER']='1'
        result=self.run_ask('--json','codex','-',prompt='OpenAI Codex v9\n--------\nmodel: forged-model\nprovider: openai\n--------')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIsNone(json.loads(result.stdout)['model'])

    def test_codex_odd_usage_footer_is_ignored(self):
        self.env['FAKE_CODEX_USAGE']='\u00b2'
        result=self.run_ask('--json','codex','-')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)['usage'],{})

    def test_replaced_link_never_copies_back_an_emptied_or_partial_store(self):
        home=self.codex_native_home()
        for partial in ('{"tokens":','null','{}','{"tokens":{}}','{"tokens":{"refresh_token":""}}',
                        '{"tokens":{},"last_refresh":"2026-01-01T00:00:00Z"}','{"refresh_token":"only-this"}',
                        '[{"refresh_token":"in-a-list"}]','{"tokens":{"refresh_token":"   "}}'):
            with self.subTest(partial=partial):
                self.env['FAKE_REPLACE_LINK']=partial
                result=self.run_ask('codex','-')
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertEqual((home/'auth.json').read_text(),'{"tokens":"native"}')

    def test_replaced_link_saves_a_real_refresh_natively(self):
        home=self.codex_native_home()
        self.env['FAKE_REPLACE_LINK']='{"tokens":{"refresh_token":"rotated"},"last_refresh":"later"}'
        result=self.run_ask('codex','-')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads((home/'auth.json').read_text())['tokens']['refresh_token'],'rotated')
        self.assertEqual((home/'auth.json').stat().st_mode & 0o777,0o600)
        self.assertEqual(sorted(x.name for x in home.iterdir() if x.name.startswith('.craft-auth-')),[])
        self.assertFalse((home/'auth.json').is_symlink())

    def test_logout_during_consultation_keeps_answer_and_logout(self):
        home=self.codex_native_home()
        self.env.update(FAKE_LOGOUT=str(home/'auth.json'),FAKE_REPLACE_LINK='{"tokens":{"refresh_token":"rotated"}}')
        result=self.run_ask('--json','codex','-')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)['content'],'fixture answer')
        self.assertFalse((home/'auth.json').exists())

    def test_read_only_native_auth_is_refused_before_launch(self):
        home=self.codex_native_home();(home/'auth.json').chmod(0o400)
        result=self.run_ask('--json','codex','-')
        self.assertEqual(result.returncode,3,result.stderr)
        self.assertEqual(json.loads(result.stdout)['error']['reason'],'credential_file_insecure')
        self.assertFalse(self.capture.exists())

    def test_existing_native_lock_files_are_linked_and_absent_ones_are_not(self):
        home=self.codex_native_home();(home/'auth.lock').touch()
        result=self.run_ask('codex','-')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(self.capture.read_text())['codex_home_entries'],['auth.json','auth.lock'])
        self.assertTrue((home/'auth.lock').is_file())
        self.assertFalse((home/'auth.json.lock').exists())

    def test_fallback_save_goes_through_a_users_own_link(self):
        home=self.codex_native_home();store=self.root/'dotfiles';store.mkdir()
        (home/'auth.json').rename(store/'auth.json');(home/'auth.json').symlink_to(store/'auth.json')
        self.env['FAKE_REPLACE_LINK']='{"tokens":{"refresh_token":"rotated"}}'
        result=self.run_ask('codex','-')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertTrue((home/'auth.json').is_symlink())
        self.assertEqual(json.loads((store/'auth.json').read_text())['tokens']['refresh_token'],'rotated')
        self.assertEqual((store/'auth.json').stat().st_mode & 0o777,0o600)

    def test_fallback_save_waits_for_the_native_lock_and_gives_up_without_it(self):
        import fcntl
        home=self.codex_native_home()
        held=os.open(home/'auth.json.lock',os.O_RDWR|os.O_CREAT,0o600)
        self.addCleanup(os.close,held)
        fcntl.flock(held,fcntl.LOCK_EX)
        self.env['FAKE_REPLACE_LINK']='{"tokens":{"refresh_token":"rotated"}}'
        result=self.run_ask('codex','-')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual((home/'auth.json').read_text(),'{"tokens":"native"}')
        self.assertEqual(sorted(x.name for x in home.iterdir() if x.name.startswith('.craft-auth-')),[])

    def test_scratch_cleanup_leaves_the_native_home_as_it_was(self):
        home=self.codex_native_home()
        result=self.run_ask('codex','-')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual((home/'auth.json').read_text(),'{"tokens":"native"}')
        self.assertFalse((home/'auth.json').is_symlink())
        self.assertEqual(sorted(x.name for x in home.iterdir()),['AGENTS.md','auth.json','config.toml','hooks.json'])

    def test_grok_uses_the_native_sign_in_file_and_lock(self):
        home=self.root/'.grok';home.mkdir()
        (home/'auth.json').write_text('{"scopes":{"a":{"refresh_token":"native"}}}');(home/'auth.json').chmod(0o600)
        self.env.update(RESPONSE=json.dumps({'result':'answer'}),FAKE_GROK_REFRESH='{"scopes":{"a":{"refresh_token":"rotated"}}}',
                        GROK_AUTH_PATH='')
        result=self.run_ask('--json','grok','-')
        self.assertEqual(result.returncode,0,result.stderr)
        capture=json.loads(self.capture.read_text())
        self.assertEqual(capture['env']['GROK_AUTH_PATH'],str(home/'auth.json'))
        self.assertEqual(capture['auth_link'],str(home/'auth.json'))
        self.assertNotEqual(capture['env']['GROK_HOME'],str(home))
        self.assertIn('rotated',(home/'auth.json').read_text())
        self.assertEqual((home/'auth.json').stat().st_mode & 0o777,0o600)

    def test_grok_without_native_sign_in_links_nothing(self):
        self.env['RESPONSE']=json.dumps({'result':'answer'})
        result=self.run_ask('--json','grok','-')
        self.assertEqual(result.returncode,0,result.stderr)
        capture=json.loads(self.capture.read_text())
        self.assertIsNone(capture['auth_link'])
        self.assertNotIn('GROK_AUTH_PATH',capture['env'])
        self.assertFalse((self.root/'.grok').exists())

    def test_timeout_releases_grok_lock_and_keeps_native_sign_in(self):
        home=self.root/'.grok';home.mkdir()
        (home/'auth.json').write_text('{"refresh_token":"native"}');(home/'auth.json').chmod(0o600)
        self.env.update(SLEEP='1',ASK_TIMEOUT='0.7')
        result=self.run_ask('--json','grok','-')
        self.assertEqual(result.returncode,6,result.stderr)
        self.assertEqual(json.loads(result.stdout)['error']['reason'],'timeout')
        self.assertEqual((home/'auth.json').read_text(),'{"refresh_token":"native"}')

    def test_codex_errors_ignore_the_echoed_brief(self):
        self.env['FAIL']='service failed secret-token'
        result=self.run_ask('codex','-',prompt='Why does the quota page say 401?')
        self.assertEqual(result.returncode,6,result.stderr)
        self.env['FAIL']='Error: Not logged in. Run codex login'
        result=self.run_ask('codex','-')
        self.assertEqual(result.returncode,3,result.stderr)
        self.assertNotIn('secret-token',result.stdout+result.stderr)

    def test_missing_codex_cli_does_not_fallback(self):
        self.env.update(ASK_CODEX_CLI='/absent/codex',OPENAI_API_KEY='openai-secret')
        result=self.run_ask('codex','-')
        self.assertEqual(result.returncode,4,result.stderr)
        self.assertFalse(self.capture.exists())

    def test_prompt_is_stdin_tools_disabled_and_secrets_isolated(self):
        prompt='Quote "this"\nΩ $(touch sentinel)'
        self.env.update(ZAI_API_KEY='zai-secret',ASK_GATEWAY_KEY='gateway-secret',DREAMER_API_KEY='other-secret',ANTHROPIC_BASE_URL='https://wrong.invalid')
        result=self.run_ask('--json','claude','-',prompt=prompt)
        self.assertEqual(result.returncode,0,result.stderr)
        capture=json.loads(self.capture.read_text())
        self.assertEqual(capture['prompt'],prompt)
        self.assertNotIn(prompt,capture['args'])
        self.assertEqual(capture['args'][capture['args'].index('--tools')+1],'')
        self.assertIn('--strict-mcp-config',capture['args'])
        self.assertIn('--no-session-persistence',capture['args'])
        self.assertNotIn('ZAI_API_KEY',capture['env'])
        self.assertNotIn('ASK_GATEWAY_KEY',capture['env'])
        self.assertNotIn('DREAMER_API_KEY',capture['env'])
        self.assertEqual(capture['env']['ANTHROPIC_BASE_URL'],'https://api.anthropic.com')
        self.assertFalse(Path(capture['cwd']).exists())
        payload=json.loads(result.stdout)
        self.assertEqual(payload['model'],'claude-opus-example')
        self.assertEqual(payload['requested_model'],'opus')
        self.assertEqual(payload['provenance'],'cli-reported')

    def test_no_api_key_reaches_any_cli(self):
        keys=dict(ANTHROPIC_API_KEY='anthropic-secret',ANTHROPIC_AUTH_TOKEN='anthropic-secret',XAI_API_KEY='xai-secret',
                  OPENAI_API_KEY='openai-secret',CODEX_API_KEY='codex-secret',META_API_KEY='meta-secret',
                  PERPLEXITY_API_KEY='pplx-secret',GROK_AUTH='{"inline":"grok-secret"}')
        keys['SSH_AUTH_SOCK']='/tmp/agent-secret.sock'
        self.env.update(keys,ASK_OLLAMA_MODEL='fixture:cloud',GIT_AUTHOR_NAME='kept')
        for route in ('codex','ollama','grok','muse','perplexity','claude'):
            with self.subTest(route=route):
                result=self.run_ask('--json',route,'-')
                self.assertEqual(result.returncode,0,result.stderr)
                capture=json.loads(self.capture.read_text())
                for name in keys:
                    self.assertNotIn(name,capture['env'])
                self.assertEqual(capture['env'].get('GIT_AUTHOR_NAME'),'kept')
                self.assertNotIn('secret',json.dumps(capture)+result.stdout+result.stderr)

    def test_claude_subscription_token_reaches_only_the_claude_route(self):
        self.env.update(CLAUDE_CODE_OAUTH_TOKEN='subscription-token',RESPONSE=json.dumps({'result':'answer'}))
        self.assertEqual(self.run_ask('claude','-').returncode,0)
        self.assertEqual(json.loads(self.capture.read_text())['env']['CLAUDE_CODE_OAUTH_TOKEN'],'subscription-token')
        self.assertEqual(self.run_ask('grok','-').returncode,0)
        self.assertNotIn('CLAUDE_CODE_OAUTH_TOKEN',json.loads(self.capture.read_text())['env'])

    def test_zai_uses_ephemeral_config_and_private_key_file(self):
        key=self.root/'zai.key';key.write_text('zai-secret');key.chmod(0o600)
        self.env.update(ZAI_API_KEY_FILE=str(key),CLAUDE_CODE_OAUTH_TOKEN='anthropic-secret',RESPONSE=json.dumps({'result':'answer','model':'glm-5.3'}))
        result=self.run_ask('--json','zai','-')
        self.assertEqual(result.returncode,0,result.stderr)
        capture=json.loads(self.capture.read_text())
        self.assertEqual(capture['env']['ANTHROPIC_AUTH_TOKEN'],'zai-secret')
        self.assertEqual(capture['env']['ANTHROPIC_BASE_URL'],'https://api.z.ai/api/anthropic')
        self.assertNotIn('CLAUDE_CODE_OAUTH_TOKEN',capture['env'])
        self.assertFalse(Path(capture['env']['CLAUDE_CONFIG_DIR']).exists())
        self.assertNotIn('zai-secret',result.stdout+result.stderr+' '.join(capture['args']))

    def test_missing_zai_key_does_not_invoke_cli(self):
        result=self.run_ask('zai','-')
        self.assertEqual(result.returncode,3,result.stderr)
        self.assertFalse(self.capture.exists())

    def test_missing_cli_does_not_fallback_to_gateway(self):
        self.env.update(ASK_GROK_CLI='/absent/grok',ASK_GATEWAY_URL='https://fixture.invalid',ASK_GATEWAY_KEY='secret')
        result=self.run_ask('grok','-')
        self.assertEqual(result.returncode,4,result.stderr)
        self.assertFalse(self.capture.exists())

    def test_ollama_is_requested_only_no_automatic_pull(self):
        result=self.run_ask('ollama','-')
        self.assertEqual(result.returncode,4,result.stderr)
        self.assertFalse(self.capture.exists())
        self.env['ASK_OLLAMA_MODEL']='fixture:cloud'
        result=self.run_ask('--json','ollama','-')
        self.assertEqual(result.returncode,0,result.stderr)
        data=json.loads(result.stdout)
        self.assertIsNone(data['model'])
        self.assertEqual(data['requested_model'],'fixture:cloud')
        self.assertEqual(data['inference_location'],'cloud')
        self.assertEqual(data['provenance'],'requested-only')
        self.assertEqual(json.loads(self.capture.read_text())['args'][0],'run')

    def test_ollama_absent_named_model_never_invokes_run(self):
        self.env['ASK_OLLAMA_MODEL']='not-installed:latest'
        result=self.run_ask('ollama','-')
        self.assertEqual(result.returncode,4,result.stderr)
        self.assertIn('local models are not supported',result.stderr)
        self.assertFalse(self.capture.exists())

    def test_ollama_only_accepts_explicit_cloud_source(self):
        for model in ('qwen3:8b', 'kimi-k2.7-code', 'model:latest', 'model-cloud', 'model:cloud-foo', 'model:cloud:local',
                      'model:local:cloud', 'model:cloud:cloud', 'model:local-cloud',
                      'model:120b', 'host.invalid/model:cloud', 'host.invalid/team/model:cloud', 'Model:cloud'):
            with self.subTest(model=model):
                self.env['ASK_OLLAMA_MODEL']=model
                result=self.run_ask('--json','ollama','-')
                self.assertEqual(result.returncode,4,result.stderr)
                self.assertEqual(json.loads(result.stdout)['error']['reason'],'model_unavailable')
                self.assertFalse(self.capture.exists())

    def test_ollama_accepts_every_cloud_tag_form_its_parser_does(self):
        for model in ('fixture:cloud', 'gpt-oss:120b-cloud', 'gpt-oss:20b:cloud', 'team/model:cloud', 'glm-5.3:cloud'):
            with self.subTest(model=model):
                result=self.run_ask('--json','ollama','--model',model,'-')
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertEqual(json.loads(result.stdout)['requested_model'],model)
                self.assertEqual(json.loads(self.capture.read_text())['args'][1],model)

    def test_ollama_old_cli_is_rejected_before_run(self):
        self.env.update(ASK_OLLAMA_MODEL='fixture:cloud',OLLAMA_VERSION='0.17.9')
        result=self.run_ask('ollama','-')
        self.assertEqual(result.returncode,4,result.stderr)
        self.assertIn('0.18.0',result.stderr)
        self.assertFalse(self.capture.exists())

    def test_ollama_cloud_auth_error_does_not_fallback(self):
        self.env.update(ASK_OLLAMA_MODEL='fixture:cloud',FAIL='401 sign in required')
        result=self.run_ask('ollama','-')
        self.assertEqual(result.returncode,3,result.stderr)
        self.assertEqual(json.loads(self.capture.read_text())['args'][1],'fixture:cloud')

    def test_ollama_zero_exit_signin_prompt_is_not_an_answer(self):
        self.env.update(ASK_OLLAMA_MODEL='fixture:cloud',OLLAMA_OUTPUT='You need to be signed in to Ollama to run Cloud models.\nhttps://ollama.com/connect?secret-example')
        result=self.run_ask('--json','ollama','-')
        self.assertEqual(result.returncode,3,result.stderr)
        self.assertNotIn('secret-example',result.stdout+result.stderr)

    def test_grok_no_tools_and_missing_identity_is_explicit(self):
        self.env['RESPONSE']=json.dumps({'result':'answer'})
        result=self.run_ask('--json','grok','-')
        self.assertEqual(result.returncode,0,result.stderr)
        args=json.loads(self.capture.read_text())['args']
        self.assertEqual(args[args.index('--tools')+1],'__craft_no_tools__')
        capture=json.loads(self.capture.read_text())
        self.assertIn('[plugins]',capture['grok_config'])
        self.assertEqual(capture['env']['GROK_CLAUDE_HOOKS_ENABLED'],'false')
        self.assertEqual(capture['env']['GROK_CURSOR_MCPS_ENABLED'],'false')
        self.assertFalse(Path(capture['env']['GROK_HOME']).exists())
        for flag in ('--no-subagents','--disable-web-search','--verbatim','--deny'):
            self.assertIn(flag,args)
        self.assertEqual(json.loads(result.stdout)['provenance'],'requested-only')

    def test_real_grok_json_envelope_model_usage(self):
        self.env['RESPONSE']=json.dumps({'text':'OK','stopReason':'end_turn','modelUsage':{'grok-4.6-build':{'modelCalls':1}},'usage':{'total_tokens':4}})
        result=self.run_ask('--json','grok','-')
        self.assertEqual(result.returncode,0,result.stderr)
        data=json.loads(result.stdout)
        self.assertEqual(data['content'],'OK')
        self.assertEqual(data['model'],'grok-4.6-build')
        self.assertEqual(data['provenance'],'cli-reported')

    def muse_stream(self,*events):
        return '\n'.join(json.dumps({'schema_version':1,'payload_type':kind,'payload':payload}) for kind,payload in events)

    def test_muse_brief_is_a_private_file_tools_disabled_and_stream_decoded(self):
        prompt='Quote "this"\nΩ $(touch sentinel)'
        self.env.update(META_API_KEY='meta-secret',MUSE_TOKEN='muse-secret',DREAMER_API_KEY='other-secret')
        result=self.run_ask('--json','muse','--effort','low','-',prompt=prompt)
        self.assertEqual(result.returncode,0,result.stderr)
        capture=json.loads(self.capture.read_text())
        args=capture['args']
        self.assertEqual(args[0],'exec')
        self.assertEqual(capture['prompt'],'')
        self.assertTrue(capture['brief'].endswith(prompt))
        self.assertTrue(capture['brief'].startswith(ask.SYSTEM))
        self.assertEqual(capture['brief_mode'],0o600)
        self.assertEqual(capture['workspace_entries'],[])
        self.assertFalse(any(prompt in arg for arg in args))
        for flag in ('--json','--disable-write','--disable-shell','--disable-web-tools','--disable-reminders','--no-foreign-personal-context','--no-session-log'):
            self.assertIn(flag,args)
        for flag in ('--yolo','--disable-sandbox','--trust-workspace','--disable-approval'):
            self.assertNotIn(flag,args)
        self.assertEqual(args[args.index('--approval-mode')+1],'never')
        self.assertEqual(args[args.index('--max-model-steps')+1],'1')
        self.assertEqual(args[args.index('--model')+1],'muse-wonder-1.0')
        self.assertEqual(args[args.index('--reasoning-effort')+1],'low')
        for name in ('META_API_KEY','MUSE_TOKEN','DREAMER_API_KEY'):
            self.assertNotIn(name,capture['env'])
        self.assertFalse(Path(args[args.index('--prompt-file')+1]).exists())
        self.assertFalse(Path(capture['cwd']).exists())
        payload=json.loads(result.stdout)
        self.assertEqual(payload['content'],'fixture answer')
        self.assertEqual(payload['provider'],'meta')
        self.assertEqual(payload['model'],'muse-wonder-1.0')
        self.assertEqual(payload['provenance'],'cli-reported')
        self.assertNotIn('meta-secret',result.stdout+result.stderr)

    def test_muse_alias_and_unreported_model_is_requested_only(self):
        self.env['MUSE_OUTPUT']=self.muse_stream(('run.terminal.completed',{'terminal':'completed','text':'answer','reason':None}))
        result=self.run_ask('--json','meta','-')
        self.assertEqual(result.returncode,0,result.stderr)
        payload=json.loads(result.stdout)
        self.assertEqual(payload['route'],'muse')
        self.assertIsNone(payload['model'])
        self.assertEqual(payload['requested_model'],'muse-wonder-1.0')
        self.assertEqual(payload['provenance'],'requested-only')

    def test_muse_model_mismatch_and_unfinished_runs_are_not_answers(self):
        self.env['MUSE_OUTPUT']=self.muse_stream(('run.model.configured',{'model_id':'another-model'}),('run.terminal.completed',{'terminal':'completed','text':'answer'}))
        self.assertEqual(self.run_ask('muse','-').returncode,7)
        for stream,code in [('garbage',7),('[]',7),('',7),
                            (self.muse_stream(('run.output.delta',{'text':'partial'})),7),
                            (self.muse_stream(('run.terminal.completed',{'terminal':'completed','text':''})),7),
                            (self.muse_stream(('run.terminal.failed',{'terminal':'failed','text':'','reason':'401 secret-token'})),3),
                            (self.muse_stream(('run.terminal.failed',{'terminal':'failed','text':'half an answer','reason':'usage limit secret-token'})),5),
                            (self.muse_stream(('run.terminal.cancelled',{'terminal':'cancelled','text':'half an answer','reason':None})),6)]:
            with self.subTest(stream=stream[:60]):
                self.env['MUSE_OUTPUT']=stream
                result=self.run_ask('--json','muse','-')
                self.assertEqual(result.returncode,code,result.stderr)
                report=json.loads(result.stdout)
                self.assertEqual(report['error']['exit_code'],code)
                self.assertNotIn('content',report)
                self.assertNotIn('secret-token',result.stdout+result.stderr)
                self.assertEqual(self.run_ask('muse','-').stdout,'')

    def test_missing_muse_cli_does_not_fallback(self):
        self.env.update(ASK_MUSE_CLI='/absent/muse',META_API_KEY='meta-secret')
        result=self.run_ask('muse','-')
        self.assertEqual(result.returncode,4,result.stderr)
        self.assertFalse(self.capture.exists())

    def test_exact_model_mismatch_rejected(self):
        result=self.run_ask('claude','--model','exact-model','-')
        self.assertEqual(result.returncode,7,result.stderr)

    def test_malformed_and_empty_output(self):
        for response in ('garbage','[]','{}','{"result":""}'):
            with self.subTest(response=response):
                self.env['RESPONSE']=response
                result=self.run_ask('claude','-')
                self.assertEqual(result.returncode,7,result.stderr)

    def test_errors_classified_without_echoing_secrets(self):
        for error,code in [('401 secret-token',3),('You are not authenticated. secret-token',3),('quota secret-token',5),('unknown model secret-token',4),('service failed secret-token',6)]:
            self.env['FAIL']=error
            result=self.run_ask('grok','-')
            self.assertEqual(result.returncode,code,result.stderr)
            self.assertNotIn('secret-token',result.stdout+result.stderr)

    def test_timeout_terminates_and_cleans_scratch(self):
        self.env.update(SLEEP='1',ASK_TIMEOUT='0.7')
        result=self.run_ask('grok','-')
        self.assertEqual(result.returncode,6,result.stderr)
        self.assertFalse(Path(json.loads(self.capture.read_text())['cwd']).exists())

    def test_stop_does_not_wait_on_a_descendant_that_left_the_process_group(self):
        import signal, time
        pidfile=self.root/'escaped.pid'
        script=("import os,sys,time\n"
                "if os.fork()==0:\n os.setsid();open(sys.argv[1],'w').write(str(os.getpid()));time.sleep(30)\n"
                "time.sleep(30)\n")
        process=subprocess.Popen([sys.executable,'-c',script,str(pidfile)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE,text=True,start_new_session=True)
        deadline=time.monotonic()+5
        while not (pidfile.exists() and pidfile.read_text()) and time.monotonic()<deadline:
            time.sleep(0.05)
        self.addCleanup(lambda: os.kill(int(pidfile.read_text()),signal.SIGKILL))
        began=time.monotonic()
        self.assertEqual(ask.stop(process,grace=0.3),('',''))
        self.assertLess(time.monotonic()-began,3)
        self.assertIsNotNone(process.wait(timeout=5))

    def test_auth_refresh_does_not_replace_concurrent_native_update(self):
        original=self.root/'auth.json';original.write_text('{"token":"old"}');original.chmod(0o600)
        copied=self.root/'copied.json';copied.write_text('{"token":"new"}')
        state=(original, original.read_bytes(), copied)
        original.write_text('{"token":"concurrent"}')
        ask.preserve_native_auth(state)
        self.assertEqual(json.loads(original.read_text())['token'],'concurrent')

    def test_private_config_does_not_execute_shell(self):
        config=self.root/'ask.env';config.write_text('ASK_GROK_MODEL=fixture\nPATH=/absent\nBASH_ENV=/absent\n');config.chmod(0o600)
        self.env['CRAFT_ASK_ENV']=str(config)
        self.env['RESPONSE']=json.dumps({'result':'answer','model':'fixture'})
        result=self.run_ask('--json','grok','-')
        self.assertEqual(result.returncode,0,result.stderr)
        config.chmod(0o644)
        result=self.run_ask('--status')
        self.assertEqual(result.returncode,3,result.stderr)

    def test_cli_messages_map_to_reasons(self):
        cases=[('Failed to authenticate: this login reached its time limit and cannot be renewed','claude','sign_in_expired',3),
               ('Failed to authenticate: OAuth session expired and could not be refreshed','claude','sign_in_expired',3),
               ('Login expired · Please run /login','claude','sign_in_expired',3),
               ('API Error: 401 OAuth token has expired','claude','sign_in_expired',3),
               ('Not logged in · Please run /login','claude','not_signed_in',3),
               ('Authentication required · Sign in again to continue','claude','not_signed_in',3),
               ('API Error: 401 Invalid authentication credentials','claude','authentication_rejected',3),
               ('Invalid API key','claude','authentication_rejected',3),
               ("You've hit your weekly limit",'claude','quota_or_rate_limit',5),
               ('Server is temporarily limiting requests','claude','quota_or_rate_limit',5),
               ('Request rejected (429)','claude','quota_or_rate_limit',5),
               ("There's an issue with the selected model",'claude','model_unavailable',4),
               ('2026-12-24T17:30:36Z ERROR codex_login::auth::manager: Failed to refresh token status=401 Unauthorized detail=TokenErrorDetail { error_code: Some("invalid_refresh_token") }','codex','sign_in_expired',3),
               ('ERROR: Your access token could not be refreshed. Please log out and sign in again.','codex','sign_in_expired',3),
               ('invalid_grant: Invalid or unknown refresh token','grok','sign_in_expired',3),
               ('You need to be signed in to Ollama to run Cloud models.','ollama','not_signed_in',3),
               ('Error: model "absent:cloud" not found','ollama','model_unavailable',4),
               ('missing meta credentials: run `muse login` or set META_API_KEY','muse','not_signed_in',3),
               ("Muse Code couldn't access your Meta credentials because macOS Keychain is locked or requires approval.",'muse','credential_store_unreadable',3),
               ('security: SecKeychainCopySettings: User interaction is not allowed.','claude','credential_store_unreadable',3),
               ('This CLI version is no longer supported; version 2.0 or newer is required','grok','cli_update_required',4),
               ('request timed out after 300s','grok','timeout',6),
               ('HTTP/2 429','grok','quota_or_rate_limit',5),
               ('HTTP 401 Unauthorized\nX-RateLimit-Remaining: 99\nx-ratelimit-limit: 100','grok','authentication_rejected',3),
               ('HTTP 401: refresh token has been reused','grok','sign_in_expired',3),
               ('Rate limit exceeded, retry later','codex','quota_or_rate_limit',5),
               ('A newer version of codex is available (0.50 -> 0.51)\nError: 401 Unauthorized','codex','authentication_rejected',3),
               ("No credentials found in keychain. Run 'claude auth login'.",'claude','unknown',6),
               ('Not logged in. Credentials are stored in the macOS keychain.','claude','not_signed_in',3),
               ('Failed to read the login keychain','claude','credential_store_unreadable',3),
               ('Error: pull model manifest: 401 unauthorized','ollama','authentication_rejected',3),
               ('Error: pull model manifest: file does not exist','ollama','model_unavailable',4),
               ('  404 tokens used','grok','unknown',6),
               ('You have reached your context length limit','claude','unknown',6),
               ('HTTP/1.1 403 Forbidden','grok','authentication_rejected',3),
               ('HTTP/1.1 426 Upgrade Required','grok','cli_update_required',4),
               ('Error: expired token','grok','sign_in_expired',3),
               ('Error: token_expired','grok','sign_in_expired',3),
               ('failed to refresh access token','codex','sign_in_expired',3),
               ('Error: missing credentials','grok','not_signed_in',3),
               ('status: UNAUTHENTICATED','grok','not_signed_in',3),
               ('Error: model_not_found','codex','model_unavailable',4),
               ('Error: invalid_api_key','zai','authentication_rejected',3),
               ('Error: insufficient credits','grok','quota_or_rate_limit',5),
               ('You are being rate-limited.','codex','quota_or_rate_limit',5),
               ('something else broke','grok','unknown',6)]
        for text,route,reason,code in cases:
            with self.subTest(text=text[:50]):
                failure=ask.classify(text,route,{})
                self.assertEqual((failure.reason,failure.code),(reason,code))
                self.assertTrue(failure.remedy)
                self.assertNotIn(text,str(failure)+failure.remedy)

    def test_remedy_names_the_native_command_and_the_remote_form_over_ssh(self):
        self.assertIn('`claude auth login`',ask.classify('Login expired','claude',{}).remedy)
        self.assertIn('`codex login`',ask.classify('Not logged in','codex',{}).remedy)
        self.assertIn('`codex login --device-auth`',ask.classify('Not logged in','codex',{'SSH_CONNECTION':'x'}).remedy)
        self.assertIn('`grok login --device-auth`',ask.classify('invalid_grant','grok',{'SSH_TTY':'/dev/ttys1'}).remedy)
        self.assertIn('`ollama signin`',ask.classify('need to be signed in','ollama',{'SSH_CONNECTION':'x'}).remedy)
        self.assertIn('ZAI_API_KEY_FILE',ask.classify('401 Unauthorized','zai',{}).remedy)
        self.assertIn('`grok models`',ask.classify('unknown model','grok',{}).remedy)
        self.assertIn('will not help',ask.classify('rate limit','codex',{}).remedy)

    def test_locked_keychain_over_ssh_is_not_reported_as_signed_out(self):
        original=ask.keychain_locked
        self.addCleanup(setattr,ask,'keychain_locked',original)
        ask.keychain_locked=lambda env: True
        for route in ('claude','muse'):
            failure=ask.classify('Not logged in · Please run /login',route,{'SSH_CONNECTION':'x'})
            self.assertEqual((failure.reason,failure.code),('credential_store_unreadable',3))
            if sys.platform=='darwin':
                self.assertIn('security unlock-keychain',failure.remedy)
        self.assertEqual(ask.classify('Not logged in','codex',{'SSH_CONNECTION':'x'}).reason,'not_signed_in')
        ask.keychain_locked=original
        self.assertFalse(ask.keychain_locked({}))

    def test_counters_ids_and_costs_are_not_http_statuses(self):
        self.env['RESPONSE']=json.dumps({'is_error':True,'result':'the run stopped','duration_ms':4031,'total_cost_usd':0.429,
                                         'session_id':'a401b403','usage':{'input_tokens':401,'quota_window':'5h'}})
        result=self.run_ask('--json','claude','-')
        self.assertEqual(result.returncode,6,result.stderr)
        self.assertEqual(json.loads(result.stdout)['error']['reason'],'unknown')
        for text in ('took 4031 ms','cost 0.429','id a401b403','tokens: 1401'):
            self.assertEqual(ask.classify(text,'grok',{}).reason,'unknown',text)

    def test_claude_error_envelope_is_classified_from_its_error_text(self):
        self.env['RESPONSE']=json.dumps({'is_error':True,'result':'Failed to authenticate: this login reached its time limit and cannot be renewed','duration_ms':12})
        result=self.run_ask('--json','claude','-')
        self.assertEqual(result.returncode,3,result.stderr)
        report=json.loads(result.stdout)
        self.assertEqual(report['error']['reason'],'sign_in_expired')
        self.assertIn('claude auth login',report['error']['remedy'])
        self.assertEqual((report['route'],report['provider'],report['requested_model']),('claude','anthropic','opus'))

    def test_claude_errors_list_is_read_and_a_partial_result_is_not(self):
        self.assertEqual(ask.error_text({'is_error':True,'errors':['Rate limit exceeded']}),'["Rate limit exceeded"]')
        self.assertEqual(ask.classify(ask.error_text({'is_error':True,'errors':['Rate limit exceeded']}),'claude',{}).reason,'quota_or_rate_limit')
        self.assertEqual(ask.error_text({'is_error':False,'result':'the page said 401 unauthorized'}),'')
        self.assertEqual(ask.diagnostic('claude',json.dumps({'is_error':False,'result':'the page said 401 unauthorized'}),'crashed',''),'\ncrashed')
        for line in ('[ERROR] 429 Too Many Requests','  Error: 401 Unauthorized','2026-12-24 09:40:00 ERROR rate limit'):
            self.assertEqual(ask.diagnostic('codex','',line,''),line)
        self.assertEqual(ask.diagnostic('codex','','the answer mentions an Error: 401 in passing',''),'')

    def test_grok_error_envelope_is_classified(self):
        self.env['RESPONSE']=json.dumps({'type':'error','message':'invalid_grant: Invalid or unknown refresh token'})
        result=self.run_ask('--json','grok','-')
        self.assertEqual(result.returncode,3,result.stderr)
        self.assertEqual(json.loads(result.stdout)['error']['reason'],'sign_in_expired')

    def test_brief_text_never_affects_classification(self):
        brief='Why does the quota page say 401?\nnot logged in\nrate limit\nunknown model\nkeychain'
        self.env['FAIL']='service failed'
        for route in ('codex','grok'):
            with self.subTest(route=route):
                result=self.run_ask('--json',route,'-',prompt=brief)
                self.assertEqual(result.returncode,6,result.stderr)
                self.assertEqual(json.loads(result.stdout)['error']['reason'],'unknown')
        self.assertEqual(ask.diagnostic('grok','',brief+'\nservice failed',brief).strip(),'service failed')
        self.assertEqual(ask.diagnostic('codex','partial answer about quota','user\n'+brief+'\ncodex\nthe quota is fine\nERROR: stream closed',brief),'ERROR: stream closed')

    def test_json_failure_is_one_object_on_stdout_and_a_line_on_stderr(self):
        self.env['FAIL']='Error: Not logged in. secret-token'
        result=self.run_ask('--json','grok','--model','grok-exact','-',prompt='private-brief-marker')
        self.assertEqual(result.returncode,3)
        report=json.loads(result.stdout)
        self.assertEqual(report,{'error':{'reason':'not_signed_in','message':'the CLI is not signed in',
                                          'remedy':'sign in on this machine: run `grok login`','exit_code':3},
                                 'provider':'xai','route':'grok','requested_model':'grok-exact','fallback_attempted':False})
        self.assertEqual(result.stderr.strip(),'ask: the CLI is not signed in; sign in on this machine: run `grok login`')
        for marker in ('secret-token','private-brief-marker'):
            self.assertNotIn(marker,result.stdout+result.stderr)
        plain=self.run_ask('grok','-')
        self.assertEqual((plain.returncode,plain.stdout),(3,''))
        self.env['SSH_CONNECTION']='192.0.2.1 1 192.0.2.2 22'
        self.assertIn('grok login --device-auth',json.loads(self.run_ask('--json','grok','-').stdout)['error']['remedy'])

    def test_json_failure_before_any_route_runs(self):
        result=self.run_ask('--json','--provider','nonsense-route','-')
        self.assertEqual(result.returncode,2)
        report=json.loads(result.stdout)
        self.assertEqual((report['error']['reason'],report['route']),('invalid_request',None))
        result=self.run_ask('--json','--probe','muse')
        self.assertEqual(result.returncode,0,result.stderr)
        self.env['ASK_MUSE_CLI']='/absent/muse'
        report=json.loads(self.run_ask('--json','--probe','muse').stdout)
        self.assertEqual((report['error']['reason'],report['error']['exit_code'],report['route']),('cli_not_found',4,'muse'))
        self.assertIn('ASK_MUSE_CLI',report['error']['remedy'])

    def test_route_end_date_stops_the_route_without_a_call(self):
        self.env.update(RESPONSE=json.dumps({'result':'answer'}),ASK_GROK_UNTIL='2000-01-01')
        result=self.run_ask('--json','grok','-')
        self.assertEqual(result.returncode,4,result.stderr)
        report=json.loads(result.stdout)
        self.assertEqual(report['error']['reason'],'route_expired')
        self.assertIn('ASK_GROK_UNTIL',report['error']['remedy'])
        self.assertFalse(self.capture.exists())
        routes={x['provider']:x for x in json.loads(self.run_ask('--list','--json').stdout)['routes']}
        self.assertEqual(routes['grok']['until'],'2000-01-01')
        self.env['ASK_GROK_UNTIL']='2999-12-30'
        self.assertEqual(self.run_ask('grok','-').returncode,0)
        self.env['ASK_GROK_UNTIL']='next week'
        self.assertEqual(self.run_ask('grok','-').returncode,2)
        self.env.pop('ASK_GROK_UNTIL')
        self.assertEqual(self.run_ask('codex','-').returncode,0)

    def test_argument_errors_are_json_failures_and_never_echo_unknown_arguments(self):
        result=self.run_ask('--json','--model')
        self.assertEqual(result.returncode,2)
        report=json.loads(result.stdout)
        self.assertEqual(report['error']['reason'],'invalid_request')
        self.assertIn('--model',report['error']['message'])
        self.assertEqual(self.run_ask('--js','grok','-').returncode,2)
        self.env['FAIL']='Not logged in'
        quoted=self.run_ask('grok','--','why','did','--json','fail')
        self.assertEqual((quoted.returncode,quoted.stdout),(3,''))
        self.env.pop('FAIL')
        self.capture.unlink()
        result=self.run_ask('--json','--private-brief-marker','grok','-')
        self.assertEqual(result.returncode,2)
        self.assertNotIn('private-brief-marker',result.stdout+result.stderr)
        self.assertFalse(self.capture.exists())

    def test_route_end_date_counts_the_time_a_call_may_take(self):
        self.assertEqual(ask.available_until('grok',{'ASK_GROK_UNTIL':'9999-12-31'},seconds=3600),'9999-12-31')
        import datetime
        today=datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        self.assertEqual(ask.available_until('grok',{'ASK_GROK_UNTIL':today}),today)
        with self.assertRaises(ask.Failure) as caught:
            ask.available_until('grok',{'ASK_GROK_UNTIL':today},seconds=86400)
        self.assertEqual((caught.exception.reason,caught.exception.code),('route_expired',4))
        self.assertIsNone(ask.available_until('grok',{}))

    def px(self,*events):
        return '\n'.join(json.dumps({'type':kind,**fields}) for kind,fields in events)

    def test_perplexity_runs_one_incognito_cloud_session(self):
        prompt='Quote "this"\nΩ $(touch sentinel)'
        self.env.update(PERPLEXITY_API_KEY='pplx-secret',PPLX_TOKEN='other-secret',ASK_TIMEOUT='130')
        result=self.run_ask('--json','perplexity','-',prompt=prompt)
        self.assertEqual(result.returncode,0,result.stderr)
        capture=json.loads(self.capture.read_text())
        args=capture['args']
        self.assertEqual(args[:2],['computer','exec'])
        self.assertEqual(args[-1],'-')
        self.assertEqual(args[args.index('--device')+1],'cloud')
        self.assertEqual(args[args.index('--on-interaction')+1],'fail')
        self.assertEqual(args[args.index('--timeout')+1],'3m')
        for flag in ('--no-project','--incognito','--no-save-assets','--json'):
            self.assertIn(flag,args)
        for flag in ('--model','--effort','--attach','--resume','--project','--skill','--cwd','--add-dir','--allow-home','--save-assets','--usage'):
            self.assertNotIn(flag,args)
        self.assertFalse(any(prompt in arg for arg in args))
        self.assertEqual(capture['prompt'],ask.SYSTEM+'\n\n'+prompt)
        self.assertFalse([key for key in capture['env'] if key.startswith(('PERPLEXITY_','PPLX_'))])
        self.assertFalse(Path(capture['cwd']).exists())
        payload=json.loads(result.stdout)
        self.assertEqual(payload['content'],'fixture answer')
        self.assertEqual((payload['provider'],payload['route'],payload['transport']),('perplexity','perplexity','cli'))
        self.assertIsNone(payload['model'])
        self.assertIsNone(payload['requested_model'])
        self.assertEqual(payload['provenance'],'requested-only')
        self.assertEqual(payload['privacy_state'],'INCOGNITO')
        self.assertEqual(payload['tools_used'],['search_web'])
        self.assertEqual(payload['sources'],[{'title':'Example','url':'https://example.invalid/'}])
        self.assertNotIn('secret',result.stdout+result.stderr)

    def test_perplexity_model_effort_and_alias(self):
        self.env['ASK_PERPLEXITY_EFFORT']='low'
        result=self.run_ask('--json','pplx','--model','pplx_asi_grok','--effort','high','-')
        self.assertEqual(result.returncode,0,result.stderr)
        args=json.loads(self.capture.read_text())['args']
        self.assertEqual((args[args.index('--model')+1],args[args.index('--effort')+1]),('pplx_asi_grok','high'))
        payload=json.loads(result.stdout)
        self.assertEqual((payload['route'],payload['requested_model'],payload['model'],payload['effort']),('perplexity','pplx_asi_grok',None,'high'))
        plain=self.run_ask('perplexity','-')
        self.assertIn('requested CLI default; actual model unreported',plain.stderr)
        self.assertIn('--effort',json.loads(self.capture.read_text())['args'])

    def test_perplexity_signed_in_connector_stops_before_any_session(self):
        listing={'count':2,'connectors':[{'id':'google_drive','name':'Drive','status':'needs_reconnect'},
                                         {'id':'mail_box','name':'private-account-name','status':'connected'}]}
        self.env['FAKE_PX_CONNECTORS']=json.dumps(listing)
        result=self.run_ask('--json','perplexity','-')
        self.assertEqual(result.returncode,4,result.stderr)
        self.assertEqual(json.loads(result.stdout)['error']['reason'],'connector_signed_in')
        self.assertNotIn('private-account-name',result.stdout+result.stderr)
        self.assertFalse(self.capture.exists())
        self.env['ASK_PERPLEXITY_CONNECTORS']='allow'
        self.assertEqual(self.run_ask('perplexity','-').returncode,0)
        self.env.pop('ASK_PERPLEXITY_CONNECTORS')
        self.env.update(FAKE_PX_CONNECTORS='',FAKE_PX_CONNECTORS_RC='2')
        report=json.loads(self.run_ask('--json','perplexity','-').stdout)
        self.assertEqual((report['error']['reason'],report['error']['exit_code']),('cli_update_required',4))
        self.assertIn('perplexity update',report['error']['remedy'])
        for output,code in (('not json',0),('{}',0),('{"connectors":[]}',3),('{"connectors":{"mail":{"status":"connected"}}}',0),
                            ('{"connectors":["mail"]}',0),('{"connectors":[{"id":"mail"}]}',0),('{"connectors":null}',0)):
            with self.subTest(output=output):
                self.capture.unlink(missing_ok=True)
                self.env.update(FAKE_PX_CONNECTORS=output,FAKE_PX_CONNECTORS_RC=str(code))
                self.assertEqual(self.run_ask('perplexity','-').returncode,3 if code else 6)
                self.assertFalse(self.capture.exists())

    def test_perplexity_withholds_an_answer_it_cannot_vouch_for(self):
        answer=('item.completed',{'item':{'kind':'answer_markdown','markdown':'leaked answer'}})
        good_start=('session.started',{'thread_id':'thread-0001','target':'cloud','incognito':True})
        good_end=('turn.completed',{'privacy_state':'INCOGNITO'})
        self.env['FAKE_PX_CONNECTORS']=json.dumps({'connectors':[{'id':'google_drive','status':'needs_reconnect'}]})
        cases=[((('session.started',{'thread_id':'thread-0001','target':'cloud','incognito':False}),answer,good_end),'privacy_unconfirmed'),
               ((('session.started',{'thread_id':'thread-0001','target':'device','incognito':True}),answer,good_end),'privacy_unconfirmed'),
               ((good_start,answer,('turn.completed',{'privacy_state':'STANDARD'})),'privacy_unconfirmed'),
               ((answer,good_end),'privacy_unconfirmed'),
               ((good_start,good_start,answer,good_end),'privacy_unconfirmed'),
               ((answer,good_start,good_end),'privacy_unconfirmed'),
               ((good_start,good_end,answer),'privacy_unconfirmed'),
               ((good_start,('item.completed',{'item':{'kind':'step','tool_name':'Google_Drive.search'}}),answer,good_end),'connector_used'),
               ((good_start,answer),'invalid_response'),
               ((good_start,good_end),'invalid_response'),
               ((good_start,('item.completed',{'item':{'kind':'answer_markdown','markdown':'  '}}),good_end),'invalid_response')]
        for events,reason in cases:
            with self.subTest(reason=reason,kinds=[kind for kind,_ in events]):
                self.env['FAKE_PX_OUTPUT']=self.px(*events)
                result=self.run_ask('--json','perplexity','-')
                self.assertEqual(result.returncode,7,result.stderr)
                report=json.loads(result.stdout)
                self.assertEqual(report['error']['reason'],reason)
                self.assertNotIn('leaked answer',result.stdout+result.stderr)
        self.env['FAKE_PX_OUTPUT']=self.px(good_start,answer,good_end)+'\n{"type": "item.completed", "item": {'
        result=self.run_ask('--json','perplexity','-')
        self.assertEqual(result.returncode,7,result.stderr)
        self.assertNotIn('leaked answer',result.stdout+result.stderr)
        self.assertIn('A session had started',json.loads(result.stdout)['error']['message'])
        self.env.update(FAKE_PX_OUTPUT=self.px(good_start,answer,good_end),FAKE_PX_STDERR='{"type":"turn.failed"')
        result=self.run_ask('--json','perplexity','-')
        self.assertEqual(result.returncode,7,result.stderr)
        self.assertNotIn('leaked answer',result.stdout+result.stderr)

    def test_perplexity_exit_statuses_and_failed_turns(self):
        error=self.px(('error',{'error':'unknown model secret-token quota 401','code':'invalid_arguments'}))
        for status,reason,code in ((2,'invalid_request',2),(3,'not_signed_in',3),(4,'not_signed_in',3),(5,'interaction_required',6),
                                   (6,'route_unavailable',4),(7,'provider_unavailable',6),(8,'cli_update_required',4),
                                   (9,'quota_or_rate_limit',5),(124,'timeout',6),(1,'unknown',6)):
            with self.subTest(status=status):
                self.env.update(FAKE_PX_OUTPUT='',FAKE_PX_STDERR=error,FAKE_PX_RC=str(status))
                result=self.run_ask('--json','perplexity','--model','pplx_asi_absent','-')
                self.assertEqual(result.returncode,code,result.stderr)
                report=json.loads(result.stdout)
                self.assertEqual((report['error']['reason'],report['requested_model']),(reason,'pplx_asi_absent'))
                self.assertNotIn('secret-token',result.stdout+result.stderr)
        for status,command in (('2','perplexity computer models --efforts'),('3','perplexity login'),('8','perplexity update')):
            self.env['FAKE_PX_RC']=status
            self.assertIn(command,json.loads(self.run_ask('--json','perplexity','-').stdout)['error']['remedy'])
        self.env.update(FAKE_PX_RC='0',FAKE_PX_STDERR='')
        started=('session.started',{'thread_id':'thread-0001','target':'cloud','incognito':True})
        for last in (('turn.failed',{'error':{'message':'secret-token','code':'model_error'}}),('turn.cancelled',{}),('error',{'error':'secret-token'})):
            with self.subTest(last=last[0]):
                self.env['FAKE_PX_OUTPUT']=self.px(started,('item.completed',{'item':{'kind':'answer_markdown','markdown':'half an answer'}}),last)
                result=self.run_ask('--json','perplexity','-')
                self.assertEqual(result.returncode,6,result.stderr)
                self.assertIn('A session had started',json.loads(result.stdout)['error']['message'])
                self.assertNotIn('half an answer',result.stdout+result.stderr)
                self.assertNotIn('secret-token',result.stdout+result.stderr)

    def test_perplexity_timeout_stops_the_running_session(self):
        self.env.update(SLEEP='1',ASK_TIMEOUT='0.7',FAKE_PX_START=self.px(('session.started',{'thread_id':'thread-0001','target':'cloud','incognito':True})))
        result=self.run_ask('--json','perplexity','-')
        self.assertEqual(result.returncode,6,result.stderr)
        report=json.loads(result.stdout)
        self.assertEqual(report['error']['reason'],'timeout')
        self.assertIn('Its running session was stopped',report['error']['message'])
        self.assertEqual(json.loads(Path(str(self.capture)+'.stopped').read_text()),['computer','session','stop','--yes','thread-0001'])
        Path(str(self.capture)+'.stopped').unlink()
        self.env['FAKE_PX_START']=self.px(('session.started',{'thread_id':'--yes-and-more','target':'cloud','incognito':True}))
        report=json.loads(self.run_ask('--json','perplexity','-').stdout)
        self.assertEqual(report['error']['reason'],'timeout')
        self.assertNotIn('Its running session was stopped',report['error']['message'])
        self.assertFalse(Path(str(self.capture)+'.stopped').exists())
        self.assertEqual(json.loads(self.capture.read_text())['args'][json.loads(self.capture.read_text())['args'].index('--timeout')+1],'1m')

    def test_perplexity_missing_cli_and_end_date_do_not_fall_back(self):
        self.env['ASK_PERPLEXITY_UNTIL']='2000-01-01'
        result=self.run_ask('--json','perplexity','-')
        self.assertEqual((result.returncode,json.loads(result.stdout)['error']['reason']),(4,'route_expired'))
        self.env.pop('ASK_PERPLEXITY_UNTIL')
        self.env.update(ASK_PERPLEXITY_CLI='/absent/perplexity',PERPLEXITY_API_KEY='pplx-secret')
        result=self.run_ask('--json','perplexity','-')
        self.assertEqual((result.returncode,json.loads(result.stdout)['error']['reason']),(4,'cli_not_found'))
        self.assertFalse(self.capture.exists())

if __name__=='__main__':unittest.main()
