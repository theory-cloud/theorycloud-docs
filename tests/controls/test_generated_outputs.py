"""The machine-readable outputs: generated, deterministic, and checked against their sources.

The negative case is the one that matters: change a source document without regenerating and
the check must fail, naming the file that is stale.
"""

from __future__ import annotations

import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, load_module

generate = load_module("scripts/docs/generate.py")

yamlish = load_module("scripts/docs/yamlish.py")
CORPUS = tuple(
    yamlish.load(REPO_ROOT / "docs" / "_contract.yaml")["fixed_ingestible"]
)


def run(argv: list[str]) -> tuple[int, str]:
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = generate.main(argv)
    return code, buffer.getvalue()


class TestGeneratedOutputs(unittest.TestCase):
    def test_repository_outputs_are_current(self) -> None:
        code, output = run(["--check", "--root", str(REPO_ROOT)])
        self.assertEqual(0, code, output)

    def test_generation_is_deterministic(self) -> None:
        first = generate.render(REPO_ROOT)
        second = generate.render(REPO_ROOT)
        self.assertEqual(first, second)
        self.assertEqual(sorted(generate.GENERATED), sorted(first))

    def test_negative_stale_output_fails_the_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            shutil.copy(REPO_ROOT / "docs" / "_contract.yaml", root / "docs" / "_contract.yaml")
            for relative in CORPUS:
                (root / relative).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(REPO_ROOT / relative, root / relative)

            code, output = run(["--write", "--root", str(root)])
            self.assertEqual(0, code, output)

            readme = root / "README.md"
            readme.write_text(
                readme.read_text(encoding="utf-8") + "\nAn added paragraph.\n", encoding="utf-8"
            )

            code, output = run(["--check", "--root", str(root)])
            self.assertEqual(1, code, "a changed source must fail the generation check")
            self.assertIn("llms-full.txt", output)
            self.assertIn("search.json", output)

    def test_negative_missing_output_fails_the_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            shutil.copy(REPO_ROOT / "docs" / "_contract.yaml", root / "docs" / "_contract.yaml")
            for relative in CORPUS:
                (root / relative).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(REPO_ROOT / relative, root / relative)
            code, output = run(["--check", "--root", str(root)])
            self.assertEqual(1, code, "an absent output must fail the generation check")
            self.assertIn("missing", output)


if __name__ == "__main__":
    unittest.main()
