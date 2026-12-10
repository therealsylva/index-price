import argparse
import fcntl
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import update


class UpdateLockTests(unittest.TestCase):
    def test_update_holds_the_checkout_lock_until_it_exits(self):
        with tempfile.TemporaryDirectory() as root:
            other = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            try:
                for dry_run in (False, True):
                    with self.subTest(dry_run=dry_run):
                        args = argparse.Namespace(dry_run=dry_run)

                        def check_lock(received):
                            self.assertIs(received, args)
                            with self.assertRaises(BlockingIOError):
                                fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
                            if dry_run:
                                fcntl.flock(other, fcntl.LOCK_SH | fcntl.LOCK_NB)
                                fcntl.flock(other, fcntl.LOCK_UN)
                            raise RuntimeError("interrupted update")

                        with (patch.object(update, "REPO_ROOT", Path(root)),
                              patch.object(update, "parse_args", return_value=args),
                              patch.object(update, "update", side_effect=check_lock)):
                            with self.assertRaisesRegex(RuntimeError, "interrupted update"):
                                update.main()
                        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        fcntl.flock(other, fcntl.LOCK_UN)
            finally:
                os.close(other)
