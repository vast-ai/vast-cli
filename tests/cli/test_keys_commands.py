"""Integration tests for SSH/API key CLI commands with mocked HTTP."""

import pytest
from requests.exceptions import HTTPError


class TestShowSshKeys:
    def test_show_ssh_keys_raw(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.get.return_value = mock_response(200, {
            "ssh_keys": [{"id": 1, "ssh_key": "ssh-rsa AAAA..."}]
        })
        args = parse_argv(["show", "ssh-keys", "--raw"])
        result = args.func(args)
        patch_get_client.get.assert_called_once()
        call_args = patch_get_client.get.call_args
        assert "/ssh/" in call_args[0][0]


class TestShowApiKeys:
    def test_show_api_keys_raw(self, parse_argv, patch_get_client, mock_response):
        # Backend returns {"apikeys": [...]} (no underscore), not "api_keys".
        patch_get_client.get.return_value = mock_response(200, {
            "apikeys": [{"id": 1, "name": "test-key"}]
        })
        args = parse_argv(["show", "api-keys", "--raw"])
        result = args.func(args)
        patch_get_client.get.assert_called_once()
        call_args = patch_get_client.get.call_args
        assert "/auth/apikeys/" in call_args[0][0]


class TestShowApiKey:
    def test_show_api_key(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.get.return_value = mock_response(200, {"id": 1, "name": "my-key"})
        args = parse_argv(["show", "api-key", "1"])
        args.func(args)
        patch_get_client.get.assert_called_once()
        call_args = patch_get_client.get.call_args
        assert "/auth/apikeys/1/" in call_args[0][0]


class TestCreateSshKey:
    def test_create_ssh_key(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.post.return_value = mock_response(200, {"id": 1, "success": True})
        args = parse_argv(["create", "ssh-key", "ssh-rsa AAAA... user@host"])
        args.func(args)
        patch_get_client.post.assert_called_once()
        call_args = patch_get_client.post.call_args
        assert "/ssh/" in call_args[0][0]
        assert "ssh_key" in call_args[1]["json_data"]


class TestDeleteSshKey:
    def test_delete_ssh_key(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.delete.return_value = mock_response(200, {"success": True})
        args = parse_argv(["delete", "ssh-key", "1"])
        args.func(args)
        patch_get_client.delete.assert_called_once()
        call_args = patch_get_client.delete.call_args
        assert "/ssh/1/" in call_args[0][0]


class TestDeleteApiKey:
    def test_delete_api_key(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.delete.return_value = mock_response(200, {"success": True})
        args = parse_argv(["delete", "api-key", "1"])
        args.func(args)
        patch_get_client.delete.assert_called_once()
        call_args = patch_get_client.delete.call_args
        assert "/auth/apikeys/1/" in call_args[0][0]


class TestCreateApiKey:
    def test_denied_mint_propagates_server_error(self, parse_argv, patch_get_client, mock_response, tmp_path):
        """A rejected mint must reach the CLI error handler, which prints the server's reason."""
        perms = tmp_path / "perms.json"
        perms.write_text('{"api": {"user_write": {"api.team": {"POST": {}}}}}')
        patch_get_client.post.return_value = mock_response(403, {"error": "delegation_exceeds_issuer", "msg": "no explicit grant"})
        args = parse_argv(["create", "api-key", "--name", "c", "--permission_file", str(perms)])
        with pytest.raises(HTTPError):
            args.func(args)


class TestCreateApiKeyLifetime:
    def test_lifetime_is_sent_as_lifetime_sec(self, parse_argv, patch_get_client, mock_response, tmp_path):
        perms = tmp_path / "perms.json"
        perms.write_text('{"api": {"user_read": {}}}')
        patch_get_client.post.return_value = mock_response(200, {"success": True, "id": 7, "key": "k", "expires_at": 1.0})
        args = parse_argv(["create", "api-key", "--name", "ci", "--permission_file", str(perms), "--lifetime", "3600"])
        args.func(args)
        path, = patch_get_client.post.call_args[0]
        assert "/auth/apikeys/" in path
        assert patch_get_client.post.call_args.kwargs["json_data"] == {"name": "ci", "permissions": {"api": {"user_read": {}}}, "lifetime_sec": 3600}

    def test_no_lifetime_sends_none(self, parse_argv, patch_get_client, mock_response, tmp_path):
        perms = tmp_path / "perms.json"
        perms.write_text('{"api": {}}')
        patch_get_client.post.return_value = mock_response(200, {"success": True, "id": 7, "key": "k", "expires_at": None})
        args = parse_argv(["create", "api-key", "--name", "ci", "--permission_file", str(perms)])
        args.func(args)
        assert "lifetime_sec" not in patch_get_client.post.call_args.kwargs["json_data"]
