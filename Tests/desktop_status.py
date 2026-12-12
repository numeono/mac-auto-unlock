"""Check agent-facing status without unlocking or changing the desktop."""
import contextlib
import io
import json
import pathlib
import runpy
from unittest.mock import Mock, patch


main = runpy.run_path(str(pathlib.Path(__file__).resolve().parents[1] / 'mac-session'))['main']
ready = dict(ok=True, eligible_session=True, locked=True, display_awake=False,
             enabled=True, credential_saved=True, accessibility=True,
             attempt_blocked=False, setup_open=False)


def run(command, response=None, error=None):
    stdout = io.StringIO()
    request = Mock(return_value=response, side_effect=error)
    with patch.dict(main.__globals__, {'request': request}), patch('sys.argv', ['mac-session', command]):
        with contextlib.redirect_stdout(stdout):
            code = main()
    request.assert_called_once_with({'command': 'status'})
    return code, json.loads(stdout.getvalue())


assert run('status', ready) == (0, ready)
for changes, state, guidance in (
    ({}, 'locked', 'mac-session begin --seconds 900'),
    ({'locked': False}, 'unlocked', 'task lease'),
    ({'locked': None}, 'unknown', 'verify the desktop state'),
    ({'eligible_session': False}, 'unavailable', 'console session'),
    ({'attempt_blocked': True}, 'locked', 'complete local Password setup'),
    ({'setup_open': True}, 'locked', 'finish or dismiss'),
    ({'enabled': False}, 'locked', 'whether unlocking is enabled'),
    ({'credential_saved': False}, 'locked', 'enrollment'),
    ({'accessibility': False}, 'locked', 'permissions'),
):
    raw = {**ready, **changes}
    code, status = run('desktop-status', raw)
    assert code == 0 and status.pop('desktop_state') == state
    next_step = status.pop('next_step')
    assert guidance in next_step
    assert ('mac-session begin' in next_step) == (not changes)
    assert status == raw

code, status = run('desktop-status', error=ConnectionRefusedError('offline'))
assert code == 1 and status['desktop_state'] == 'unavailable' and status['error'] == 'offline'
print('PASS: desktop-status reads the existing protocol and reports the lock state and next step')
