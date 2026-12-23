import atexit
import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path

SANDBOX = tempfile.TemporaryDirectory(prefix='companion-tests-')
atexit.register(SANDBOX.cleanup)
os.environ['ANTIGRAVITY_COMPANION_HOME'] = SANDBOX.name
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import runtime

class Case(unittest.TestCase):
    def setUp(self):
        runtime.save_config(copy.deepcopy(runtime.DEFAULTS))
        self.temporary = tempfile.TemporaryDirectory(prefix='companion-fixture-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
