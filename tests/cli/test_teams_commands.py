"""Integration tests for team CLI commands with mocked HTTP."""

import re

import pytest


class TestCreateTeam:
    def test_create_team(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.post.return_value = mock_response(200, {"success": True, "team_id": 1})
        args = parse_argv(["create", "team", "--team-name", "my-team"])
        args.func(args)
        patch_get_client.post.assert_called_once()
        call_args = patch_get_client.post.call_args
        assert "/team/" in call_args[0][0]
        assert call_args[1]["json_data"]["team_name"] == "my-team"


class TestDestroyTeam:
    def test_destroy_team(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.delete.return_value = mock_response(200, {"success": True})
        args = parse_argv(["destroy", "team"])
        args.func(args)
        patch_get_client.delete.assert_called_once()
        call_args = patch_get_client.delete.call_args
        assert "/team/" in call_args[0][0]


class TestShowMembers:
    def test_show_members_raw(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.get.return_value = mock_response(200, {
            "members": [{"id": 1, "email": "user@test.com", "role": "admin"}]
        })
        args = parse_argv(["show", "members", "--raw"])
        result = args.func(args)
        patch_get_client.get.assert_called_once()
        call_args = patch_get_client.get.call_args
        assert "/team/members/" in call_args[0][0]


MEMBERS = [
    {"id": 42, "email": "alice@example.com", "username": "alice", "roles": ["member"],
     "spend_limit_usd": 500.0, "spend_limit_usd_per_day": 20.0, "spend_usd": 12.5, "spend_since": 1765843200},
    {"id": 43, "email": "bob@example.com", "username": "bob", "roles": ["manager"],
     "spend_limit_usd": None, "spend_limit_usd_per_day": None, "spend_usd": None, "spend_since": None},
]


class TestShowMembersTable:
    def test_limits_and_spend_are_columns(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.get.return_value = mock_response(200, MEMBERS)
        args = parse_argv(["show", "members"])
        args.func(args)
        out = re.sub(r"\x1b\[[0-9;]*m", "", capsys.readouterr().out)
        assert "Limit $" in out and "Spent $" in out
        alice = next(line for line in out.splitlines() if "alice@example.com" in line).split()
        assert alice[1:7] == ["42", "alice@example.com", "member", "500.00", "20.00", "12.50"]
        assert alice[7] == "2025-12-16"   # column 0 is the row number
        bob = next(line for line in out.splitlines() if "bob@example.com" in line).split()
        assert bob[4:] == ["-", "-", "-", "-"]


class TestSetMemberSpendLimit:
    def test_by_email_puts_the_limit_on_the_members_id(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.get.return_value = mock_response(200, MEMBERS)
        patch_get_client.put.return_value = mock_response(200, {
            "success": True, "id": 42, "spend_limit_usd": 300.0, "spend_limit_usd_per_day": 10.0,
            "spend_usd": 12.5, "spend_since": 1765843200})
        args = parse_argv(["set", "member-spend-limit", "alice@example.com", "--limit", "300", "--per-day", "10"])
        args.func(args)
        call = patch_get_client.put.call_args
        assert call[0][0] == "/team/members/42/spend_limit/"
        assert call[1]["json_data"] == {"limit_usd": 300.0, "limit_usd_per_day": 10.0}
        assert "$300.00 plus $10.00 a day" in capsys.readouterr().out

    def test_by_id(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.get.return_value = mock_response(200, MEMBERS)
        patch_get_client.put.return_value = mock_response(200, {"success": True, "spend_limit_usd": 5.0})
        args = parse_argv(["set", "member-spend-limit", "43", "--limit", "5"])
        args.func(args)
        call = patch_get_client.put.call_args
        assert call[0][0] == "/team/members/43/spend_limit/"
        assert call[1]["json_data"] == {"limit_usd": 5.0, "limit_usd_per_day": 0.0}

    def test_remove_sends_a_null_limit(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.get.return_value = mock_response(200, MEMBERS)
        patch_get_client.put.return_value = mock_response(200, {"success": True, "spend_limit_usd": None})
        args = parse_argv(["set", "member-spend-limit", "alice", "--remove"])
        args.func(args)
        assert patch_get_client.put.call_args[1]["json_data"] == {"limit_usd": None}
        assert "Removed the spend limit of alice@example.com" in capsys.readouterr().out

    def test_an_unknown_member_sends_nothing(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.get.return_value = mock_response(200, MEMBERS)
        args = parse_argv(["set", "member-spend-limit", "carol@example.com", "--limit", "5"])
        args.func(args)
        patch_get_client.put.assert_not_called()
        assert "no team member matches" in capsys.readouterr().out

    @pytest.mark.parametrize("argv", [["--limit", "5", "--remove"], [], ["--remove", "--per-day", "3"]],
                             ids=["both", "neither", "per-day-without-limit"])
    def test_bad_flags_send_nothing(self, parse_argv, patch_get_client, argv, capsys):
        args = parse_argv(["set", "member-spend-limit", "alice", *argv])
        args.func(args)
        patch_get_client.get.assert_not_called()
        patch_get_client.put.assert_not_called()
        assert capsys.readouterr().out.startswith("Error:")


class TestShowTeamRoles:
    def test_show_team_roles_raw(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.get.return_value = mock_response(200, [
            {"name": "admin", "permissions": {"all": True}}
        ])
        args = parse_argv(["show", "team-roles", "--raw"])
        result = args.func(args)
        patch_get_client.get.assert_called_once()
        call_args = patch_get_client.get.call_args
        assert "/team/roles-full/" in call_args[0][0]
