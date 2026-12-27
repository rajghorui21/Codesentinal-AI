"""Verify the boundaries of optional PR context retrieval with synthetic files."""

import base64
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from backend.app.context import signatures, targets


class ImportContextTests(IsolatedAsyncioTestCase):
    async def test_only_imported_parameter_names_leave_the_module(self):
        source = (
            "def format_item(value, *, prefix='private default'):\n"
            "    return prefix + str(value)\n"
            "def unrelated(value):\n"
            "    return value\n"
        )
        metadata = {
            "type": "file",
            "size": len(source),
            "encoding": "base64",
            "content": base64.b64encode(source.encode()).decode(),
        }
        files = [("pkg/main.py", "from .helpers import format_item\n")]
        commit = "a" * 40
        fetch = AsyncMock(return_value=metadata)
        with patch("backend.app.context.github", fetch):
            result = await signatures("example/project", commit, files)
        fetch.assert_awaited_once_with(
            "/repos/example/project/contents/pkg/helpers.py",
            params={"ref": commit},
        )
        self.assertEqual(
            result,
            [
                {
                    "path": "pkg/helpers.py",
                    "symbol": "format_item",
                    "parameters": ["value", "prefix"],
                }
            ],
        )

    def test_imports_do_not_duplicate_included_source_or_exceed_budget(self):
        files = [
            ("local.py", "def run(): pass\n"),
            (
                "app.py",
                "from local import run\n"
                + "".join(f"from lib{i} import process\n" for i in range(12)),
            ),
        ]
        paths = [path for path, _ in targets(files)]
        self.assertNotIn("local.py", paths)
        self.assertEqual(len(paths), 5)
