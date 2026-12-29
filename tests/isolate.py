"""Imported first by every test module: keeps per-user state (~/.agent-duet) out of the tests."""
import atexit
import os
import shutil
import tempfile

# The suite creates throwaway, offline Git repositories. Do not inherit host
# credential helpers: on Windows patch.dict can drop their empty VALUE_n while
# leaving COUNT set, making even git init fail with "missing config value".
os.environ["GIT_CONFIG_COUNT"] = "0"

_home = tempfile.mkdtemp(prefix='agent-duet-test-home-')
os.environ['AGENT_DUET_HOME'] = _home
# doctor(fix=True) can register hooks. Never repair the developer's live clients.
os.environ['CODEX_HOME'] = os.path.join(_home, 'codex')
os.environ['CLAUDE_CONFIG_DIR'] = os.path.join(_home, 'claude')
os.environ.pop('AGENT_DUET_CODEX_SOCKET', None)
os.environ.pop('AGENT_DUET_DEFAULT_MODE', None)
os.environ.pop('AGENT_DUET_DEPTH', None)  # the suite may itself be run by a bridge worker
# No test may depend on a codex or claude CLI being installed; every external call is mocked.
# These stand-ins are never executed; they only let the bridge resolve a CLI path.
for _name in ('codex', 'claude'):
    _double = os.path.join(_home, _name + '-test-double')
    open(_double, 'w').close()
    os.environ['AGENT_DUET_%s_BIN' % _name.upper()] = _double
# The stand-ins cannot answer "are you signed in?"; tests about sign-in patch duet.logged_in.
os.environ['AGENT_DUET_ASSUME_LOGIN'] = '1'
os.environ['AGENT_DUET_NO_LOGIN_PROMPT'] = '1'  # a test must never open a window or a notification
os.environ['AGENT_DUET_NO_SCHEDULER'] = '1'     # tests drive the timer by hand; no background process is started
os.environ['AGENT_DUET_OFFLINE'] = '1'          # no test reaches the network; lookups are mocked where needed
atexit.register(shutil.rmtree, _home, ignore_errors=True)
