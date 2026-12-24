import subprocess
import sys
import unittest
from pathlib import Path


class WorkspaceTests(unittest.TestCase):
    def test_frontend_checkout(self):
        frontend = Path(__file__).resolve().parents[1] / "frontend"
        self.assertTrue((frontend / "README.md").is_file())
        if (frontend / "package.json").is_file():
            for source in ("index.html", "src/main.tsx", "vite.config.ts", "package-lock.json"):
                self.assertTrue((frontend / source).is_file(), f"Missing frontend/{source}")

    def test_submodules_import_from_checkout(self):
        root = Path(__file__).resolve().parents[1]
        services = {
            "backend": (root, ["backend.api", "backend.io", "backend.service",
                               "backend.jobs", "backend.db"]),
            "ai-service": (root / "ai-service", [
                "ai_service.api", "ai_service.translate", "ai_service.context",
                "ai_service.candidates", "ai_service.features", "ai_service.rank",
                "ai_service.evaluation",
            ]),
        }
        for service, (directory, packages) in services.items():
            with self.subTest(service=service):
                self.assertTrue((root / service / "requirements.txt").is_file())
                for package in packages:
                    path = directory.joinpath(*package.split("."), "__init__.py")
                    self.assertTrue(path.is_file(), f"Missing {path}")
                subprocess.run(
                    [sys.executable, "-c", "import " + ", ".join(packages)],
                    cwd=directory, check=True,
                )
