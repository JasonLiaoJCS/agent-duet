"""4.0.1: defects an independent review reproduced in the bridge itself (duet.py)."""
import isolate  # noqa: F401  (must come first)
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'agent-duet/scripts'
sys.path.insert(0, str(SCRIPTS))
import duet, native, steer  # noqa: E402
from channels import ChannelWatch  # noqa: E402


class Pair(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        env = patch.dict(os.environ, {'AGENT_DUET_HOME': self.home.name})
        env.start()
        self.addCleanup(env.stop)
        boot = patch.object(steer, 'boot_time', return_value=None)
        boot.start()
        self.addCleanup(boot.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.base = {'root': str(self.root)}
        self.ids = {'c': str(uuid.uuid4()), 'a': str(uuid.uuid4())}
        self.pid = self.call('join', name='c', provider='codex', session=self.ids['c'], project_name='P', goal='G')['project']['id']
        self.call('join', name='a', provider='claude', session=self.ids['a'], address='p [1]', title='p', project_name='P', goal='G')
        native._PROBED.clear()

    def call(self, op, **kw):
        return duet.dispatch(op, self.base | kw)

    def waiters(self):
        root, state, db = duet.connect(str(self.root))
        try:
            return db.execute('SELECT COUNT(*) FROM inbox_waiters WHERE expires>?', (time.time(),)).fetchone()[0]
        finally:
            db.close()


class AbandonedWaitTests(Pair):
    def test_a_wait_its_caller_gave_up_stops_at_once_and_reads_nothing(self):
        given_up = threading.Event()
        box = {}
        thread = threading.Thread(target=lambda: box.update(result=self.call('wait', name='c', seconds=60, _cancelled=given_up)))
        thread.start()
        for _ in range(40):
            if self.waiters():
                break
            time.sleep(0.1)
        self.assertEqual(self.waiters(), 1)
        started = time.monotonic()
        given_up.set()
        thread.join(10)
        self.assertFalse(thread.is_alive())
        self.assertLess(time.monotonic() - started, 5)                      # not after another 540 seconds
        self.assertTrue(box['result']['cancelled'])
        self.assertEqual(self.waiters(), 0)                                 # nothing keeps saying "it is listening"
        with patch.object(duet, 'cli', return_value=['codex']), \
             patch.object(native.subprocess, 'run', return_value=type('R', (), dict(returncode=0, stdout='Queued', stderr=''))()):
            sent = self.call('send', sender='a', recipient='c', body='after the interrupt', kind='task')
        self.assertNotEqual(sent['wake']['status'], 'receiving')             # so the next handoff is really delivered
        self.assertEqual(self.call('inbox', name='c', peek=True)['unread_before_fetch'], 1)

    def test_mail_that_arrived_as_the_wait_was_given_up_stays_unread_and_is_announced(self):
        m = self.call('send', sender='a', recipient='c', body='x', kind='task', wake=False)['message_id']
        signal = steer._path('signal', 'codex', self.ids['c'], '')
        os.remove(signal)
        given_up = threading.Event()
        given_up.set()
        result = self.call('wait', name='c', seconds=30, _cancelled=given_up)
        self.assertEqual((result['cancelled'], result['messages']), (True, []))
        entry = self.call('inbox', name='a', peek=True)['awaiting_peer'][0]
        self.assertEqual((entry['message_id'], entry['read_by_peer']), (m, False))   # the sender is not told a lie
        self.assertTrue(os.path.exists(signal))                             # and the hook will point the conversation at it
        steer.run_hook('codex', dict(session_id=self.ids['c'], hook_event_name='UserPromptSubmit', prompt='go on'))
        told = steer.run_hook('codex', dict(session_id=self.ids['c'], hook_event_name='PostToolUse'))
        seen = json.dumps([told, self.call('inbox', name='c', peek=True)['unread_before_fetch']])
        self.assertIn('1', seen)

    def test_an_ordinary_wait_is_unchanged(self):
        threading.Timer(0.8, lambda: self.call('send', sender='a', recipient='c', body='done', wake=False)).start()
        got = self.call('wait', name='c', seconds=20)
        self.assertTrue(got['new_mail'])
        self.assertNotIn('cancelled', got)
        self.assertEqual([x['body'] for x in got['messages']], ['done'])

    def test_the_command_line_cannot_pass_the_internal_switch(self):
        with self.assertRaisesRegex(ValueError, 'unknown: _cancelled'):
            duet.check_arguments('wait', dict(self.base, name='c', _cancelled=True))

    def test_the_server_honours_a_cancelled_request(self):
        """Against a real `duet.py mcp` process: wait, cancel it, then send. Nothing may answer the cancelled call."""
        env = dict(os.environ, AGENT_DUET_HOME=self.home.name)
        proc = subprocess.Popen([sys.executable, '-X', 'utf8', str(SCRIPTS / 'duet.py'), 'mcp'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True, encoding='utf-8', env=env)
        lines = []
        threading.Thread(target=lambda: [lines.append(json.loads(x)) for x in proc.stdout if x.strip()], daemon=True).start()

        def write(message):
            proc.stdin.write(json.dumps(message) + '\n')
            proc.stdin.flush()

        def reply(number, seconds=30):
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                for item in lines:
                    if item.get('id') == number:
                        return item
                time.sleep(0.05)
            return None
        try:
            write({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18'}})
            self.assertIsNotNone(reply(1))
            write({'jsonrpc': '2.0', 'id': 10, 'method': 'tools/call', 'params': {'name': 'duet_wait', 'arguments': dict(self.base, name='c', seconds=120)}})
            for _ in range(100):
                if self.waiters():
                    break
                time.sleep(0.1)
            self.assertEqual(self.waiters(), 1)
            write({'jsonrpc': '2.0', 'method': 'notifications/cancelled', 'params': {'requestId': 10, 'reason': 'user interrupted'}})
            for _ in range(100):
                if not self.waiters():
                    break
                time.sleep(0.1)
            self.assertEqual(self.waiters(), 0)
            write({'jsonrpc': '2.0', 'id': 11, 'method': 'tools/call', 'params': {
                'name': 'duet_send', 'arguments': dict(self.base, sender='a', recipient='c', body='late', kind='task', wake=False)}})
            sent = reply(11)
            self.assertFalse(sent['result'].get('isError'), sent)
            write({'jsonrpc': '2.0', 'id': 12, 'method': 'tools/call', 'params': {'name': 'duet_inbox', 'arguments': dict(self.base, name='c', peek=True)}})
            box = json.loads(reply(12)['result']['content'][0]['text'])
            self.assertEqual(box['unread_before_fetch'], 1)                 # the cancelled wait did not swallow it
            self.assertIsNone(reply(10, seconds=1.5))                       # and the cancelled call is never answered
        finally:
            proc.stdin.close()
            proc.wait(timeout=15)
            proc.stdout.close()


    def test_a_wait_ends_with_its_connection_and_leaves_no_lease_behind(self):
        env = dict(os.environ, AGENT_DUET_HOME=self.home.name)
        proc = subprocess.Popen([sys.executable, '-X', 'utf8', str(SCRIPTS / 'duet.py'), 'mcp'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True, encoding='utf-8', env=env)
        try:
            for message in ({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {}},
                            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call', 'params': {'name': 'duet_wait', 'arguments': dict(self.base, name='c', seconds=300)}}):
                proc.stdin.write(json.dumps(message) + '\n')
                proc.stdin.flush()
            for _ in range(100):
                if self.waiters():
                    break
                time.sleep(0.1)
            self.assertEqual(self.waiters(), 1)
            proc.stdin.close()                                              # the conversation closed
            proc.wait(timeout=20)
            root, state, db = duet.connect(str(self.root))
            try:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM inbox_waiters').fetchone()[0], 0)   # removed, not left to expire
            finally:
                db.close()
        finally:
            proc.stdout.close()
            if proc.poll() is None:
                proc.kill()


class MessageNumberTests(Pair):
    def test_text_is_never_walked_character_by_character(self):
        for _ in range(12):
            self.call('send', sender='a', recipient='c', body='x', wake=False)
        args = dict(self.base, name='c', ids='12')
        duet.check_arguments('ack', args)
        self.assertEqual(args['ids'], [12])
        self.assertEqual(duet.dispatch('ack', args)['acknowledged'], 1)
        open_ids = [m['id'] for m in self.call('inbox', name='c', peek=True, limit=100)['messages']]
        self.assertEqual(sorted(open_ids), list(range(1, 12)))              # 1 and 2 are still open
        args = dict(self.base, name='c', message_id='11')                   # the alias other tools use
        duet.check_arguments('ack', args)
        self.assertEqual(args['ids'], [11])
        self.assertEqual(self.call('ack', name='c', ids='3, 4')['acknowledged'], 2)   # even past the argument check
        self.assertEqual(duet.message_numbers([5, '6']), [5, 6])
        for wrong in ('abc', '1a', '', [1, 'x'], [True], None, 1.5, {'id': 1}, True):
            with self.assertRaisesRegex(ValueError, 'message numbers'):
                duet.message_numbers(wrong)

    def test_a_number_typed_as_text_is_the_same_number(self):
        m = self.call('send', sender='a', recipient='c', body='x', wake=False)['message_id']
        args = dict(self.base, name='a', message_id=str(m))
        duet.check_arguments('native_wake', args)
        self.assertEqual(args['message_id'], m)
        args = dict(self.base, name='c', seconds='5')
        duet.check_arguments('wait', args)
        self.assertEqual(args['seconds'], 5)


class WatchTests(Pair):
    def test_watch_works_without_a_project_id_like_every_other_tool(self):
        self.assertNotIn('project_id', duet.DEFS['watch'][2])
        events = []
        watch = ChannelWatch(duet.dispatch, events.append, interval=0.05)
        try:
            args = dict(self.base, name='c')
            duet.check_arguments('watch', args)
            self.assertEqual(watch.bind(args)['project_id'], self.pid)     # resolved from the folder
            with self.assertRaises(Exception):
                ChannelWatch(duet.dispatch, events.append, interval=5).bind({'root': str(self.root), 'name': 'nobody'})
        finally:
            watch.close()

    def test_the_server_binds_a_watch_without_a_project_id(self):
        env = dict(os.environ, AGENT_DUET_HOME=self.home.name)
        calls = [{'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {}},
                 {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call', 'params': {'name': 'duet_watch', 'arguments': dict(self.base, name='c')}}]
        done = subprocess.run([sys.executable, '-X', 'utf8', str(SCRIPTS / 'duet.py'), 'mcp'], input='\n'.join(json.dumps(c) for c in calls) + '\n',
                              capture_output=True, text=True, encoding='utf-8', timeout=60, env=env)
        answer = [json.loads(x) for x in done.stdout.splitlines() if x.strip() and json.loads(x).get('id') == 2][0]['result']
        self.assertFalse(answer.get('isError'), answer)
        self.assertEqual(json.loads(answer['content'][0]['text'])['project_id'], self.pid)


class SessionCaseTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        env = patch.dict(os.environ, {'AGENT_DUET_HOME': self.home.name})
        env.start()
        self.addCleanup(env.stop)
        boot = patch.object(steer, 'boot_time', return_value=None)
        boot.start()
        self.addCleanup(boot.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = str(Path(self.tmp.name).resolve())

    def test_a_session_typed_in_upper_case_gets_hook_delivery(self):
        session = str(uuid.uuid4())
        joined = duet.dispatch('join', {'root': self.root, 'name': 'c', 'provider': 'codex', 'session': session.upper(), 'project_name': 'P', 'goal': 'G'})
        self.assertEqual([p['session'] for p in joined['peers']], [session])            # stored the way the hooks look it up
        duet.dispatch('join', {'root': self.root, 'name': 'a', 'provider': 'claude', 'session': str(uuid.uuid4()), 'address': 'p [1]', 'project_name': 'P', 'goal': 'G'})
        steer.run_hook('codex', dict(session_id=session, hook_event_name='UserPromptSubmit', prompt='work'))
        sent = duet.dispatch('send', {'root': self.root, 'sender': 'a', 'recipient': 'c', 'body': 'x', 'kind': 'task'})
        self.assertEqual(sent['wake']['status'], 'steering')
        told = steer.run_hook('codex', dict(session_id=session, hook_event_name='PostToolUse'))
        self.assertIn('#%d' % sent['message_id'], told['hookSpecificOutput']['additionalContext'])

    def test_a_project_that_stored_it_in_upper_case_is_put_right_on_the_next_join(self):
        session = str(uuid.uuid4())
        duet.dispatch('join', {'root': self.root, 'name': 'c', 'provider': 'codex', 'session': session, 'project_name': 'P', 'goal': 'G'})
        root, state, db = duet.connect(self.root)
        with db:                                                            # as a 4.0.0 bridge left it
            db.execute('UPDATE peers SET session=?', (session.upper(),))
            db.execute('UPDATE native_bindings SET session=?,address=?', (session.upper(), session.upper()))
        db.close()
        again = duet.dispatch('join', {'root': self.root, 'name': 'c', 'provider': 'codex', 'session': session.upper(), 'project_name': 'P', 'goal': 'G'})
        self.assertEqual(again['peers'][0]['session'], session)
        self.assertEqual(again['native_binding']['bound'], 'c')
        root, state, db = duet.connect(self.root)
        try:
            self.assertEqual(tuple(db.execute('SELECT session,address FROM native_bindings').fetchone()), (session, session))
        finally:
            db.close()
        other = str(uuid.uuid4())
        with self.assertRaisesRegex(ValueError, 'another session'):         # a different conversation still cannot take the name
            duet.dispatch('join', {'root': self.root, 'name': 'c', 'provider': 'codex', 'session': other, 'project_name': 'P', 'goal': 'G'})


class HandoffTimeoutTests(unittest.TestCase):
    def test_a_hand_off_that_ran_out_of_time_is_reported_and_never_run_twice(self):
        with patch.object(duet.subprocess, 'run', side_effect=subprocess.TimeoutExpired('duet', 590)):
            with self.assertRaises(duet.BridgeTimeout) as caught:
                duet.run_installed(['call', 'doctor', '--file', '-', '--handoff'], {'fix': True})
        self.assertIn('before repeating', str(caught.exception))
        self.assertFalse(issubclass(duet.BridgeTimeout, duet.BridgeUnavailable))   # the in-process fallback must not catch it
        with patch.object(duet.subprocess, 'run', side_effect=OSError('mid-copy')):
            with self.assertRaises(duet.BridgeUnavailable):
                duet.run_installed(['tools', '--handoff'])

    def test_the_server_answers_with_the_reason_instead_of_running_the_call_here(self):
        calls = [{'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {}},
                 {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call', 'params': {'name': 'duet_guide', 'arguments': {}}}]
        ran = []
        real = duet.dispatch

        def run_installed(command, payload=None):
            if command[0] == 'tools':
                return []
            raise duet.BridgeTimeout('did not finish; check before repeating')
        out = []
        with patch.object(duet, 'disk_version', return_value='99.0.0'), patch.object(duet, 'run_installed', side_effect=run_installed), \
             patch.object(duet, 'dispatch', side_effect=lambda *a: ran.append(a) or real(*a)), \
             patch.object(duet.sys, 'stdin', [json.dumps(c) + '\n' for c in calls]), \
             patch('builtins.print', side_effect=lambda text, **kw: out.append(json.loads(text))):
            duet.mcp()
        answer = [o for o in out if o.get('id') == 2][0]['result']
        self.assertTrue(answer['isError'])
        self.assertIn('check before repeating', answer['content'][0]['text'])
        self.assertEqual(ran, [])                                           # not run a second time in this process


if __name__ == '__main__':
    unittest.main()
