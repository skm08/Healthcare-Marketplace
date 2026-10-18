"""Executable tests for the production container's fail-closed entrypoint."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class EntrypointTests(unittest.TestCase):
    def run_entrypoint(self, overrides=None):
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("DJANGO_", "MYSQL_", "EMAIL_"))
        }
        environment.update({
            "DJANGO_DEBUG": "False",
            "DJANGO_SECRET_KEY": "synthetic-test-key-" + "x" * 60,
            "MYSQL_PASSWORD": "synthetic-database-password",
            "DJANGO_ALLOWED_HOSTS": "healthcare.example.org",
        })
        environment.update(overrides or {})
        return subprocess.run(
            [sys.executable, str(Path(__file__).with_name("entrypoint.py")),
             sys.executable, "-c", "pass"],
            check=False, env=environment, capture_output=True, text=True, timeout=20,
        )

    def test_valid_configuration_executes_command(self):
        self.assertEqual(self.run_entrypoint().returncode, 0)

    def test_missing_secrets_and_hosts_are_rejected(self):
        for variable in ("DJANGO_SECRET_KEY", "MYSQL_PASSWORD", "DJANGO_ALLOWED_HOSTS"):
            with self.subTest(variable=variable):
                result = self.run_entrypoint({variable: ""})
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(variable, result.stderr)

    def test_placeholder_and_short_secret_are_rejected_without_disclosure(self):
        for secret in ("REPLACE_WITH_A_RANDOM_SECRET", "short-private-test-value"):
            with self.subTest(secret_length=len(secret)):
                result = self.run_entrypoint({"DJANGO_SECRET_KEY": secret})
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn(secret, result.stdout + result.stderr)

    def test_numeric_debug_does_not_bypass_production_validation(self):
        result = self.run_entrypoint({"DJANGO_DEBUG": "1", "DJANGO_SECRET_KEY": ""})
        self.assertNotEqual(result.returncode, 0)

    def test_file_secret_is_supported(self):
        with tempfile.TemporaryDirectory() as folder:
            secret = Path(folder) / "secret"
            secret.write_text("synthetic-file-key-" + "x" * 60)
            result = self.run_entrypoint({
                "DJANGO_SECRET_KEY": "", "DJANGO_SECRET_KEY_FILE": str(secret),
            })
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
