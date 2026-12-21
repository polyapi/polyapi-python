import sys
import unittest
from typing import cast
from unittest.mock import mock_open, patch

from polyapi.cli import execute_from_cli
from polyapi.deployables import SyncDeployment
from polyapi.function_cli import function_add_or_update
from polyapi.sync import sync_function_and_get_id

CODE = """from polyapi.typedefs import PolyServerFunction

polyConfig: PolyServerFunction = {"name": "bar", "context": "demo"%s}

def bar() -> str:
    return "ok"
"""


class CachePolyLibraryTest(unittest.TestCase):
    def _payload(self, config="", server=True, flag=None):
        with patch("polyapi.function_cli._func_already_exists", return_value=False), \
             patch("polyapi.function_cli.get_api_key_and_url", return_value=("key", "https://example.com")), \
             patch("polyapi.function_cli.http_client.post") as post, \
             patch("builtins.open", mock_open(read_data=CODE % config)):
            post.return_value.status_code = 201
            post.return_value.json.return_value = {"id": "fn-1"}
            function_add_or_update(
                name="bar", file="foo.py", context="demo", description="", client=not server, server=server,
                logs_enabled=None, generate_contexts=None, visibility=None, image=None, generate=False,
                cache_poly_library=flag,
            )
            return post.call_args.kwargs["json"]

    def test_server_payload(self):
        self.assertNotIn("cachePolyLibrary", self._payload())
        self.assertIs(self._payload(', "cache_poly_library": True')["cachePolyLibrary"], True)
        self.assertIs(self._payload(', "cache_poly_library": True', flag=False)["cachePolyLibrary"], False)
        self.assertNotIn("cachePolyLibrary", self._payload(', "cache_poly_library": True', server=False))

    def test_cli_flag(self):
        for extra, expected in (([], None), (["--cache-poly-library"], True), (["--cache-poly-library=False"], False)):
            argv = ["polyapi", "function", "add", "bar", "foo.py", "--server", *extra]
            with patch.object(sys, "argv", argv), patch("polyapi.cli.initialize_config"), \
                 patch("polyapi.cli.function_add_or_update") as add:
                execute_from_cli()
            self.assertIs(add.call_args.kwargs["cache_poly_library"], expected)

    def test_sync_sends_api_field_name(self):
        # only the fields sync_function_and_get_id reads
        deployable = cast(SyncDeployment, {
            "type": "server-function", "instance": "https://example.com", "context": "demo", "name": "bar",
            "description": "", "config": {"cache_poly_library": True},
            "types": {"returns": {"type": "str", "typeSchema": None}, "params": []},
        })
        with patch("polyapi.sync.get_api_key_and_url", return_value=("key", "https://example.com")), \
             patch("polyapi.sync.http_client.post") as post:
            sync_function_and_get_id(deployable, "code")
        payload = post.call_args.kwargs["json"]
        self.assertIs(payload["cachePolyLibrary"], True)
        self.assertNotIn("cache_poly_library", payload)
