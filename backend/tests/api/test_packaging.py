import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from scripts.package_backend import package


class PackagingTests(unittest.TestCase):
    def test_zip_layout_excludes_labs_tests_and_hidden_dependency_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            dependencies = root / "dependencies"
            (dependencies / "jsonschema").mkdir(parents=True)
            # Only tests ZIP layout; this is not a runnable dependency bundle.
            (dependencies / "jsonschema" / "__init__.py").write_text("# layout fixture\n")
            (dependencies / ".env").write_text("must not be packaged\n")
            output = root / "finflow.zip"
            package(output, dependencies)
            with ZipFile(output) as archive:
                names = archive.namelist()
                self.assertIn("backend/api/lambda_handler.py", names)
                self.assertIn("contracts/schemas/finflow.schema.json", names)
                self.assertIn("jsonschema/__init__.py", names)
                self.assertFalse(any("tests/" in name or "lambda_lab/" in name or ".env" in name or "__pycache__" in name for name in names))

    def test_missing_dependency_bundle_fails_before_creating_archive(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaises(ValueError):
                package(root / "out.zip", root)
            self.assertFalse((root / "out.zip").exists())
