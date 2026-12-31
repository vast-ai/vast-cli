"""Integration tests for billing CLI commands with mocked HTTP."""

import pytest
from requests.exceptions import HTTPError


class TestShowUser:
    def test_show_user_raw(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.get.return_value = mock_response(200, {
            "email": "test@test.com", "id": 1, "balance": 10.0, "api_key": "secret"
        })
        args = parse_argv(["show", "user", "--raw"])
        result = args.func(args)
        patch_get_client.get.assert_called_once()
        call_args = patch_get_client.get.call_args
        assert "/users/current" in call_args[0][0]

    def test_show_user_display(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.get.return_value = mock_response(200, {
            "email": "test@test.com", "id": 1, "balance": 10.0,
        })
        args = parse_argv(["show", "user"])
        args.func(args)
        captured = capsys.readouterr()
        assert "Email" in captured.out or "test@test.com" in captured.out


class TestShowInvoices:
    def test_show_invoices_raw(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.get.return_value = mock_response(200, {
            "invoices": [{"id": 1, "amount": 5.0, "type": "charge", "timestamp": 1700000000}],
            "current": {"total": 5.0},
        })
        args = parse_argv(["show", "invoices", "--raw"])
        result = args.func(args)
        patch_get_client.get.assert_called_once()
        call_args = patch_get_client.get.call_args
        assert "/users/me/invoices" in call_args[0][0]


class TestShowEarnings:
    def test_show_earnings_raw(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.get.return_value = mock_response(200, {"earnings": []})
        args = parse_argv(["show", "earnings", "--raw"])
        result = args.func(args)
        patch_get_client.get.assert_called_once()
        call_args = patch_get_client.get.call_args
        assert "/users/me/machine-earnings" in call_args[0][0]


class TestShowDeposit:
    def test_show_deposit(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.get.return_value = mock_response(200, {"balance": 100.0})
        args = parse_argv(["show", "deposit", "123"])
        args.func(args)
        patch_get_client.get.assert_called_once()
        call_args = patch_get_client.get.call_args
        assert "123" in call_args[0][0]


class TestShowSubaccounts:
    def test_show_subaccounts_raw(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.get.return_value = mock_response(200, {
            "users": [{"id": 2, "email": "sub@test.com"}]
        })
        args = parse_argv(["show", "subaccounts", "--raw"])
        result = args.func(args)
        patch_get_client.get.assert_called_once()
        call_args = patch_get_client.get.call_args
        assert "/subaccounts" in call_args[0][0]


class TestShowIpaddrs:
    def test_show_ipaddrs_raw(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.get.return_value = mock_response(200, {
            "results": [{"ip": "1.2.3.4", "first_seen": "2024-01-01"}]
        })
        args = parse_argv(["show", "ipaddrs", "--raw"])
        result = args.func(args)
        patch_get_client.get.assert_called_once()
        call_args = patch_get_client.get.call_args
        assert "/users/me/ipaddrs" in call_args[0][0]


class TestShowScheduledJobs:
    def test_show_scheduled_jobs_display(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.get.return_value = mock_response(200, [
            {
                "id": 1, "instance_id": 100, "api_endpoint": "/api/v0/instances/reboot/100/",
                "start_time": 1700000000, "end_time": 1700100000,
                "day_of_the_week": None, "hour_of_the_day": None,
                "min_of_the_hour": None, "frequency": "HOURLY",
            }
        ])
        args = parse_argv(["show", "scheduled-jobs"])
        args.func(args)
        captured = capsys.readouterr()
        assert "Scheduled Job ID" in captured.out or "HOURLY" in captured.out or "Everyday" in captured.out


class TestHttpErrors:
    def test_401_raises(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.get.return_value = mock_response(401, {"msg": "Unauthorized"})
        args = parse_argv(["show", "user", "--raw"])
        with pytest.raises(HTTPError):
            args.func(args)

    def test_500_raises(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.get.return_value = mock_response(500, {"msg": "Server error"})
        args = parse_argv(["show", "user", "--raw"])
        with pytest.raises(HTTPError):
            args.func(args)


class TestTransferCredit:
    def _sent(self, patch_get_client):
        call = patch_get_client.put.call_args
        assert "/commands/transfer_credit/" in call[0][0]
        return call.kwargs["json_data"]

    def test_a_plain_transfer_sends_from_me_with_no_key(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.put.return_value = mock_response(200, {"success": True})
        args = parse_argv(["transfer", "credit", "-r", "user@test.com", "-a", "5", "--skip"])
        args.func(args)
        assert self._sent(patch_get_client) == {"sender": "me", "recipient": "user@test.com", "amount": 5.0}
        assert "Sent 5.0 to user@test.com" in capsys.readouterr().out

    def test_from_moves_credit_back_from_a_subaccount(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.put.return_value = mock_response(200, {"success": True})
        args = parse_argv(["transfer", "credit", "--from", "123456", "-r", "me", "-a", "2.5", "--skip"])
        args.func(args)
        assert self._sent(patch_get_client) == {"sender": "123456", "recipient": "me", "amount": 2.5}
        assert "Moved 2.5 from 123456 to me" in capsys.readouterr().out

    def test_the_idempotency_key_is_sent_when_given(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.put.return_value = mock_response(200, {"success": True})
        args = parse_argv(["transfer", "credit", "-r", "user@test.com", "-a", "5", "--idempotency-key", "payroll-1", "--skip"])
        args.func(args)
        assert self._sent(patch_get_client)["idempotency_key"] == "payroll-1"

    def test_a_refusal_prints_the_servers_error(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.put.return_value = mock_response(403, {"success": False, "error": "not_your_subaccount",
                                                                "msg": "sender must be one of your sub-accounts"})
        args = parse_argv(["transfer", "credit", "--from", "123", "-r", "me", "-a", "1", "--skip"])
        args.func(args)
        assert "not_your_subaccount: sender must be one of your sub-accounts" in capsys.readouterr().out

    @pytest.mark.parametrize("msg", [
        "You can send $10 now and the full $50 in 3 hours. Verify your identity to raise your limit.",
        None,
    ])
    def test_transfer_limit_omits_raw_code(self, parse_argv, patch_get_client, mock_response, capsys, msg):
        body = {"success": False, "error": "transfer_limit_reached", "msg": msg}
        patch_get_client.put.return_value = mock_response(400, body)
        args = parse_argv(["transfer", "credit", "-r", "user@test.com", "-a", "50", "--skip"])
        args.func(args)
        assert capsys.readouterr().out == f"Failed with error: {msg or 'Transfer limit reached'}\n"


class TestSubaccountSpend:
    def test_show_subaccounts_shows_total_spend(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.get.return_value = mock_response(200, {
            "users": [{"id": 2, "email": "sub@test.com", "balance": 0.0, "credit": 12.5, "total_spend": -40.25}]
        })
        args = parse_argv(["show", "subaccounts"])
        args.func(args)
        out = capsys.readouterr().out
        assert "Total Spend" in out and "-40.25" in out


def test_the_sdk_passes_sender_and_key_through():
    from unittest.mock import MagicMock
    from vastai.api import teams
    client = MagicMock()
    client.put.return_value.json.return_value = {"success": True}
    teams.transfer_credit(client, recipient="me", amount=1.0, sender="7", idempotency_key="k-1")
    assert client.put.call_args.kwargs["json_data"] == {"sender": "7", "recipient": "me", "amount": 1.0, "idempotency_key": "k-1"}
