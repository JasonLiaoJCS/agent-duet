"""4.0.1: a handoff that asked for a wake is never simply forgotten, and the sender can see what it waits for."""
import isolate  # noqa: F401  (must come first)
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'agent-duet/scripts'
sys.path.insert(0, str(SCRIPTS))
import duet, native, steer  # noqa: E402

QUEUED = type('R', (), dict(returncode=0, stdout='Queued', stderr=''))()


class Pair(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        env = patch.dict(os.environ, {'AGENT_DUET_HOME': self.home.name})
        env.start()
        self.addCleanup(env.stop)
        boot = patch.object(steer, 'boot_time', return_value=None)   # the tests move the clock; the machine did not restart
        boot.start()
        self.addCleanup(boot.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.base = {'root': str(self.root)}
        self.ids = {'c': str(uuid.uuid4()), 'a': str(uuid.uuid4())}
        self.call('join', name='c', provider='codex', session=self.ids['c'], project_name='P', goal='G')
        self.call('join', name='a', provider='claude', session=self.ids['a'], address='p [1]', title='p', project_name='P', goal='G')
        native._PROBED.clear()

    def call(self, op, **kw):
        return duet.dispatch(op, self.base | kw)

    def hook(self, who, event, **extra):
        return steer.run_hook('codex' if who == 'c' else 'claude', dict(session_id=self.ids[who], hook_event_name=event, cwd=str(self.root), **extra))

    def codex_cli(self):
        return patch.object(duet, 'cli', return_value=['codex'])

    def transport(self):
        return patch.object(native.subprocess, 'run', return_value=QUEUED)

    def attempt(self, message_id):
        root, state, db = duet.connect(str(self.root))
        try:
            row = db.execute('SELECT state FROM native_attempts WHERE message_id=?', (message_id,)).fetchone()
            return row['state'] if row else None
        finally:
            db.close()

    def due(self, name, later=0):
        root, state, db = duet.connect(str(self.root))
        try:
            with db:
                self.claim = native.recheck_due(db, duet.own_names(db, name), time.time() + later)
                return self.claim.get('ids', [])
        finally:
            db.close()

    def look(self, message_id, **changed):
        root, state, db = duet.connect(str(self.root))
        try:
            claim = {'project_id': db.execute('SELECT id FROM project').fetchone()[0],
                     'run_id': db.execute('SELECT id FROM native_run').fetchone()[0], 'ids': [message_id]}
        finally:
            db.close()
        return native.recheck_run(duet, str(self.root), claim | changed)

    def tables(self):
        root, state, db = duet.connect(str(self.root))
        try:
            return {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            db.close()


class DeferredTests(Pair):
    def test_a_wake_that_was_put_off_is_remembered_free_and_tried_again(self):
        self.hook('c', 'Stop')                                              # idle: a wake means a real queue entry
        with self.codex_cli(), self.transport() as run:
            first = self.call('send', sender='a', recipient='c', body='one', kind='task')
            second = self.call('send', sender='a', recipient='c', body='two', kind='task')
            self.assertEqual((first['wake']['status'], second['wake']['status']), ('queued', 'cooldown'))
            self.assertEqual(self.attempt(second['message_id']), 'deferred')
            self.assertEqual(self.call('native_status')['usage']['wakes_in_window'], 1)   # the put-off one costs nothing
            self.assertEqual(self.call('status')['overview']['pairing']['wakes_used'], 1)
            self.assertTrue(os.path.exists(steer._path('signal', 'codex', self.ids['c'], '')))   # and its hook is told meanwhile
            sent = sum('--thread' in c.args[0] for c in run.call_args_list)
            later = time.time() + 30
            with patch.object(native.time, 'time', return_value=later):
                self.assertEqual(self.call('native_wake', name='a', message_id=second['message_id'])['status'], 'queued')
            self.assertEqual(sum('--thread' in c.args[0] for c in run.call_args_list), sent + 1)
            self.assertEqual(self.call('native_wake', name='a', message_id=second['message_id'])['status'], 'queued')   # and only once
            self.assertEqual(sum('--thread' in c.args[0] for c in run.call_args_list), sent + 1)

    def test_a_put_off_wake_does_not_lengthen_the_cooldown_or_fill_the_limit(self):
        self.hook('c', 'Stop')
        self.call('native_start', name='a', peer='c', max_wakes=2, max_hours=1)
        clock = [time.time()]
        with self.codex_cli(), self.transport(), patch.object(native.time, 'time', side_effect=lambda: clock[0]):
            self.assertEqual(self.call('send', sender='a', recipient='c', body='1', kind='task')['wake']['status'], 'queued')
            for _ in range(4):
                clock[0] += 3
                self.assertEqual(self.call('send', sender='a', recipient='c', body='x', kind='task')['wake']['status'], 'cooldown')
            clock[0] += 21                                                   # measured from the last real wake, not the last refusal
            self.assertEqual(self.call('send', sender='a', recipient='c', body='2', kind='task')['wake']['status'], 'queued')
            self.assertEqual(self.call('native_status')['usage']['wakes_in_window'], 2)


class RecheckTests(Pair):
    def test_only_an_unread_handoff_that_asked_for_a_wake_and_never_left_is_looked_at_again(self):
        self.hook('c', 'UserPromptSubmit', prompt='work')                   # busy: wakes become steering
        with self.codex_cli(), self.transport():
            steering = self.call('send', sender='a', recipient='c', body='x', kind='task')['message_id']
            held = self.call('send', sender='a', recipient='c', body='x', kind='task', wake=False)['message_id']
            plain = self.call('send', sender='a', recipient='c', body='fyi')['message_id']
            read = self.call('send', sender='a', recipient='c', body='x', kind='task', dedupe='r')['message_id']
        self.assertEqual(self.due('a'), [])                                 # nothing is looked at again right away
        root, state, db = duet.connect(str(self.root))
        with db:
            db.execute('UPDATE messages SET seen=? WHERE id=?', (time.time(), read))
            run = db.execute('SELECT id FROM native_run').fetchone()['id']
            for state_name in ('queued', 'attempted', 'unknown', 'failed', 'sending', 'steered'):
                number = db.execute("INSERT INTO messages(sender,recipient,kind,body,dedupe,created) VALUES('a','c','task','x',?,?)",
                                    (state_name, time.time())).lastrowid
                db.execute('INSERT INTO native_attempts VALUES(?,?,?,?,?)', (run, number, state_name, time.time(), '{}'))
        db.close()
        later = native.RECHECK_GAP + 5
        self.assertEqual(self.due('a', later), [steering])                  # not the held one, the FYI, the read one or anything that may have left
        self.assertNotIn(held, self.due('a', 3 * later))
        self.assertEqual(self.due('c', 3 * later), [])                      # and only the sender's own

    def test_it_is_spaced_out_and_gives_up_after_a_few_looks(self):
        self.hook('c', 'UserPromptSubmit', prompt='work')
        with self.codex_cli(), self.transport():
            m = self.call('send', sender='a', recipient='c', body='x', kind='task')['message_id']
        gap, looks = native.RECHECK_GAP + 5, 0
        self.assertEqual(self.due('a', gap), [m])
        self.assertEqual(self.due('a', gap + 10), [])                       # claimed: a second caller does not repeat it
        for step in range(2, 20):
            looks += self.due('a', step * gap) == [m]
        self.assertEqual(looks, native.RECHECK_TRIES - 1)

    def test_nothing_is_looked_at_on_a_paused_or_finished_pairing_and_a_peek_changes_nothing(self):
        self.hook('c', 'UserPromptSubmit', prompt='work')
        with self.codex_cli(), self.transport():
            self.call('send', sender='a', recipient='c', body='x', kind='task')
        self.call('inbox', name='a', peek=True)
        self.assertNotIn('native_rechecks', self.tables())                  # reading without a trace stays without a trace
        self.call('finish', name='a', pause_only=True)
        self.assertEqual(self.due('a', 10 * native.RECHECK_GAP), [])
        self.call('native_start', name='a', peer='c')
        self.assertEqual(len(self.due('a', 10 * native.RECHECK_GAP)), 1)
        self.call('finish', name='a', summary='done')
        self.assertEqual(self.due('a', 30 * native.RECHECK_GAP), [])

    def test_reading_the_mailbox_starts_the_look_without_waiting_for_it(self):
        self.hook('c', 'UserPromptSubmit', prompt='work')
        with self.codex_cli(), self.transport():
            m = self.call('send', sender='a', recipient='c', body='x', kind='task')['message_id']
        self.assertNotIn('rechecking', self.call('inbox', name='a'))
        later = time.time() + native.RECHECK_GAP + 5
        with patch.object(duet.time, 'time', return_value=later), patch.object(duet, 'popen') as spawn, \
             patch.dict(os.environ, {'AGENT_DUET_NO_SCHEDULER': '0'}):
            result = self.call('inbox', name='a')
        self.assertEqual(result['rechecking']['message_ids'], [m])
        command = spawn.call_args.args[0]
        self.assertEqual(command[command.index('recheck'):-1], ['recheck', '--root', str(self.root), '--json'])
        claim = json.loads(command[-1])
        self.assertEqual((claim['ids'], claim['project_id']), ([m], self.call('status')['project']['id']))
        self.assertTrue(claim['run_id'])
        self.assertNotIn('_recheck', result)

    def test_an_interrupted_claude_conversation_is_woken_when_the_sender_looks_again(self):
        self.hook('a', 'UserPromptSubmit', prompt='work', permission_mode='auto')
        m = self.call('send', sender='c', recipient='a', body='x', kind='critique')['message_id']
        self.assertEqual(self.attempt(m), 'steering')                       # its turn then died: a usage limit, an interrupt
        idle = type('R', (), dict(returncode=0, stderr='', stdout=json.dumps([dict(sessionId=self.ids['a'], cwd='x', name='p', status='idle')])))()
        later = time.time() + native.RECHECK_GAP + 5
        with patch.object(duet, 'cli', return_value=['claude']), patch.object(native.time, 'time', return_value=later), \
             patch.object(native.subprocess, 'run', return_value=idle), \
             patch.object(native, 'relay_claude', return_value={'status': 'attempted', 'reported_cost_usd': 0.001}) as relay:
            self.assertEqual(self.look(m), {m: 'attempted'})
        relay.assert_called_once()
        self.assertEqual(self.attempt(m), 'attempted')
        self.assertEqual(self.due('c', 10 * native.RECHECK_GAP), [])        # handed to a transport: never looked at again

    def test_a_codex_conversation_that_is_still_working_is_never_queued_by_a_second_look(self):
        self.hook('c', 'UserPromptSubmit', prompt='work')
        with self.codex_cli(), self.transport() as run:
            m = self.call('send', sender='a', recipient='c', body='x', kind='task')['message_id']
            later = time.time() + 3600                                      # an hour inside one tool call
            with patch.object(native.time, 'time', return_value=later):
                self.assertEqual(self.look(m), {m: 'steering'})
            self.assertFalse(any('--thread' in c.args[0] for c in run.call_args_list))
        self.assertEqual(self.attempt(m), 'steering')

    def test_a_message_read_meanwhile_is_left_alone(self):
        self.hook('c', 'UserPromptSubmit', prompt='work')
        with self.codex_cli(), self.transport() as run:
            m = self.call('send', sender='a', recipient='c', body='x', kind='task')['message_id']
            self.call('inbox', name='c')
            self.assertEqual(self.attempt(m), 'steered')                    # reading the mailbox settles the delivery
            before = run.call_count
            self.assertIn('skipped', self.look(m)[m])
            self.assertEqual(run.call_count, before)

    def test_a_look_is_bound_to_the_project_and_pairing_it_was_claimed_for(self):
        self.hook('c', 'UserPromptSubmit', prompt='work')
        with self.codex_cli(), self.transport() as run:
            waiting = self.call('send', sender='a', recipient='c', body='x', kind='task')['message_id']
            held = self.call('send', sender='a', recipient='c', body='x', kind='task', wake=False)['message_id']
            before = run.call_count
            self.assertIn('skipped', self.look(held)[held])                 # asking by hand cannot wake what was held back
            self.assertIn('pairing changed', self.look(waiting, project_id='0' * 32)[waiting])   # the folder holds another project now
            self.assertIn('pairing changed', self.look(waiting, run_id='an earlier pairing')[waiting])
            self.call('finish', name='a', pause_only=True)
            self.assertIn('pairing changed', self.look(waiting)[waiting])   # paused after the claim: the pause wins
            self.assertEqual(native.recheck_run(duet, str(self.root), [waiting]), {})   # a bare list is not a claim
            self.assertEqual(run.call_count, before)
        self.assertEqual(self.attempt(held), None)

    def test_two_callers_at_the_same_moment_claim_a_message_once(self):
        self.hook('c', 'UserPromptSubmit', prompt='work')
        with self.codex_cli(), self.transport():
            m = self.call('send', sender='a', recipient='c', body='x', kind='task')['message_id']
        now = time.time() + native.RECHECK_GAP + 5
        first, second = duet.connect(str(self.root))[2], duet.connect(str(self.root))[2]
        try:
            names = duet.own_names(first, 'a')
            a = native.recheck_due(first, names, now)
            first.commit()
            b = native.recheck_due(second, names, now)
            second.commit()
            # And when both picked it before either wrote, the claim itself lets only one through.
            late = second.execute('INSERT INTO native_rechecks VALUES(?,?,1) ON CONFLICT(message_id) DO UPDATE SET at=excluded.at,tries=tries+1 '
                                  'WHERE native_rechecks.at<=? AND native_rechecks.tries<?', (m, now, now - native.RECHECK_GAP, native.RECHECK_TRIES))
            second.commit()
            self.assertEqual(late.rowcount, 0)
        finally:
            first.close()
            second.close()
        self.assertEqual((a.get('ids'), b), ([m], {}))

    def test_the_look_runs_as_its_own_program(self):
        claim = json.dumps({'project_id': self.call('status')['project']['id'], 'run_id': 'none', 'ids': [99999]})
        done = subprocess.run([sys.executable, '-X', 'utf8', str(SCRIPTS / 'duet.py'), 'recheck', '--root', str(self.root), '--json', claim],
                              capture_output=True, text=True, encoding='utf-8', timeout=60)
        self.assertIn('skipped', json.loads(done.stdout)['99999'], done.stderr)


class WaitingHintTests(Pair):
    def test_the_sender_sees_what_a_stuck_handoff_waits_for(self):
        self.hook('c', 'UserPromptSubmit', prompt='work')
        with self.codex_cli(), self.transport():
            m = self.call('send', sender='a', recipient='c', body='x', kind='task')['message_id']
        entry = self.call('inbox', name='a')['awaiting_peer'][0]
        self.assertEqual((entry['message_id'], entry['wake']), (m, 'steering'))
        self.assertNotIn('next', entry)                                     # on its ordinary course: nothing to say
        with patch.object(duet.time, 'time', return_value=time.time() + 15 * 60):
            entry = self.call('inbox', name='a', peek=True)['awaiting_peer'][0]
        self.assertGreaterEqual(entry['waiting_minutes'], 14)
        self.assertIn(entry['peer_now'], ('busy', 'busy_stale'))
        self.assertIn('interrupted', entry['next'])
        self.assertIn('Never send it again', entry['next'])
        self.call('inbox', name='c')
        with patch.object(duet.time, 'time', return_value=time.time() + 15 * 60):
            entry = self.call('inbox', name='a', peek=True)['awaiting_peer'][0]
        self.assertEqual((entry['read_by_peer'], entry['wake']), (True, 'steered'))
        self.assertNotIn('next', entry)                                     # read: it is the peer's turn now

    def test_a_notice_the_peer_did_not_act_on_is_pointed_out(self):
        self.hook('c', 'UserPromptSubmit', prompt='work')
        with self.codex_cli(), self.transport():
            m = self.call('send', sender='a', recipient='c', body='x', kind='task')['message_id']
        self.assertIsNotNone(self.hook('c', 'PostToolUse'))                 # told inside its turn, but it never opens the mailbox
        self.assertEqual(self.attempt(m), 'steered')
        with patch.object(duet.time, 'time', return_value=time.time() + 20 * 60):
            entry = self.call('inbox', name='a', peek=True)['awaiting_peer'][0]
        self.assertEqual((entry['wake'], entry['read_by_peer']), ('steered', False))
        self.assertIn('has not opened it', entry['next'])
        self.assertEqual(self.due('a', 20 * 60), [])                        # announced is delivered: no second delivery is attempted

    def test_a_hold_back_or_a_plain_message_carries_no_hint(self):
        self.hook('c', 'UserPromptSubmit', prompt='work')
        self.call('send', sender='a', recipient='c', body='x', kind='task', wake=False)
        self.call('send', sender='a', recipient='c', body='fyi')
        with patch.object(duet.time, 'time', return_value=time.time() + 3600):
            for entry in self.call('inbox', name='a', peek=True)['awaiting_peer']:
                self.assertEqual(entry['wake'], 'not woken')
                self.assertNotIn('next', entry)

    def test_the_hook_signal_is_never_raised_before_the_delivery_record_exists(self):
        self.hook('c', 'UserPromptSubmit', prompt='work')
        signal, order = steer._path('signal', 'codex', self.ids['c'], ''), []
        real = steer.mark

        def mark(provider, session):
            root, state, db = duet.connect(str(self.root))
            try:
                order.append(db.execute('SELECT COUNT(*) FROM native_attempts').fetchone()[0])
            finally:
                db.close()
            return real(provider, session)
        with self.codex_cli(), self.transport(), patch.object(steer, 'mark', side_effect=mark):
            self.call('send', sender='a', recipient='c', body='x', kind='task')
        self.assertTrue(order and min(order) >= 1, order)                   # every signal came after its attempt row
        self.assertTrue(os.path.exists(signal))


if __name__ == '__main__':
    unittest.main()
