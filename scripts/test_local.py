#!/usr/bin/env python3
"""Offline unit tests. No API calls, no Docker, no real site requests."""
import importlib.util, json, os, shutil, subprocess, tempfile, unittest
from unittest.mock import patch
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('configure', ROOT/'scripts/configure.py')
configure = importlib.util.module_from_spec(spec); spec.loader.exec_module(configure)

class Tests(unittest.TestCase):
    def test_configure_offline(self):
        models = {'data': [{'id':'deepseek-flash','context_length':64000}]}
        probe = {'choices':[{'message':{'tool_calls':[{'function':{
            'name':'probe','arguments':'{"value":"ITMO"}'}}]}}], 'usage':{'total_tokens':5}}
        with tempfile.TemporaryDirectory() as t:
            data = Path(t)/'data'
            with patch.object(configure, 'DATA', data), \
                 patch.object(configure, 'request', side_effect=[(200,models),(200,probe)]) as req, \
                 patch('builtins.input', side_effect=['','yes','','deepseek-flash','12345']), \
                 patch.object(configure.getpass,'getpass', side_effect=['test-api-key','12345:ABCDEFGHIJKLMNOPQRST','http://proxy.example:8080']):
                configure.main()
            self.assertEqual(req.call_count,2)
            c=json.loads((data/'config.json').read_text())
            telegram=c['channel_list']['telegram']
            self.assertEqual(telegram['allow_from'],['12345'])
            self.assertEqual(telegram['settings']['proxy'],'http://proxy.example:8080')
            self.assertIn('token',telegram['settings'])
            self.assertNotIn('token',telegram)
            self.assertFalse(c['tools']['cron']['enabled'])
            self.assertFalse(c['heartbeat']['enabled'])
            self.assertEqual((data/'config.json').stat().st_mode & 0o777, 0o600)
    def test_monitor(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t); skill=p/'skills/site-monitor'; skill.mkdir(parents=True)
            shutil.copy(ROOT/'workspace/skills/site-monitor/check.sh',skill/'check.sh')
            mock=p/'bin'; mock.mkdir(); curl=mock/'curl'; curl.write_text('#!/bin/sh\nprintf "%s" "$MOCK_METRICS"\nexit "$MOCK_RC"\n'); curl.chmod(0o755)
            cases=[('200 0.250 100',0,'UP'),('200 2.001 100',0,'SLOW'),('200 0.100 0',0,'EMPTY'),('429 0.100 25',0,'RATE_LIMIT'),('503 0.400 20',0,'HTTP_ERROR'),('000 8.000 0',28,'NETWORK_ERROR'),('',6,'NETWORK_ERROR')]
            for metrics,rc,status in cases:
                env=dict(os.environ,PATH=str(mock)+':'+os.environ['PATH'],MOCK_METRICS=metrics,MOCK_RC=str(rc))
                result=subprocess.check_output(['sh',str(skill/'check.sh')],env=env,text=True,cwd=p)
                self.assertEqual(json.loads(result)['status'],status)
            self.assertEqual(len((p/'monitor-results.jsonl').read_text().splitlines()),len(cases))
if __name__=='__main__': unittest.main()
