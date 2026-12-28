"""Integration tests for machine CLI commands with mocked HTTP."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests

from vastai.cli.self_test.port_range import PortRange


class TestShowMachines:
    def test_show_machines_raw(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.get.return_value = mock_response(200, {
            "machines": [
                {"id": 1, "gpu_name": "RTX_3090", "num_gpus": 4, "hostname": "host1"}
            ]
        })
        args = parse_argv(["show", "machines", "--raw"])
        result = args.func(args)
        patch_get_client.get.assert_called_once()
        call_args = patch_get_client.get.call_args
        assert "/machines" in call_args[0][0]

    def test_show_machines_display(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.get.return_value = mock_response(200, {
            "machines": [
                {"id": 1, "gpu_name": "RTX_3090", "num_gpus": 4, "hostname": "host1",
                 "disk_space": 100, "driver_version": "535.0", "reliability2": 0.99,
                 "verification": "verified", "public_ipaddr": "1.2.3.4",
                 "geolocation": "US", "num_reports": 0, "listed_gpu_cost": 0.5,
                 "min_bid_price": 0.3, "credit_discount_max": 0.1,
                 "listed_inet_up_cost": 0.01, "listed_inet_down_cost": 0.01,
                 "gpu_occupancy": "2/4"}
            ]
        })
        args = parse_argv(["show", "machines"])
        args.func(args)
        captured = capsys.readouterr()
        assert "ID" in captured.out


class TestShowMachine:
    def test_show_machine_raw(self, parse_argv, patch_get_client, mock_response):
        # Backend returns a bare one-element list for GET /machines/{id}
        patch_get_client.get.return_value = mock_response(200, [{"id": 1, "gpu_name": "RTX_3090"}])
        args = parse_argv(["show", "machine", "1", "--raw"])
        result = args.func(args)
        patch_get_client.get.assert_called_once()
        call_args = patch_get_client.get.call_args
        assert "/machines/" in call_args[0][0]
        assert result == [{"id": 1, "gpu_name": "RTX_3090"}]


class TestShowMachineContracts:
    CONTRACT = {
        "contract_id": 555, "machine_id": 1, "rental_type": "ondemand", "ask_duration": None,
        "state": "running", "start_date": 1767225600, "end_date": None,
        "charge_types": ["gpu", "disk"], "earn_hour": 0.5, "earn_day": 12.0,
        "auto_renew": False, "gpu_price_dph": 0.25, "num_gpus": 2, "gpu_slots": [0, 1],
        "disk_size_gb": 50.0, "disk_price_dpgbm": 0.1,
        "inet_up_cost": 2.0, "inet_down_cost": 1.0,
    }

    def envelope(self, **overrides):
        body = {"contracts": [self.CONTRACT], "truncated": False, "omitted_count": 0,
                "omitted_contract_ids": [], "billing_degraded": False, "aggregation_degraded": False}
        body.update(overrides)
        return body

    def test_raw_returns_envelope_from_machine_contracts_route(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.get.return_value = mock_response(200, self.envelope())
        args = parse_argv(["show", "machine-contracts", "1", "--raw"])
        result = args.func(args)
        patch_get_client.get.assert_called_once()
        assert patch_get_client.get.call_args[0][0] == "/machines/1/contracts"
        assert result == self.envelope()

    def test_display_table(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.get.return_value = mock_response(200, self.envelope())
        args = parse_argv(["show", "machine-contracts", "1"])
        args.func(args)
        captured = capsys.readouterr()
        assert "555" in captured.out
        assert "gpu,disk" in captured.out
        assert "2026-01-01/00:00" in captured.out
        assert captured.err == ""

    def test_quiet_prints_contract_ids(self, parse_argv, patch_get_client, mock_response, capsys):
        second = dict(self.CONTRACT, contract_id=556)
        patch_get_client.get.return_value = mock_response(200, self.envelope(contracts=[self.CONTRACT, second]))
        args = parse_argv(["show", "machine-contracts", "1", "-q"])
        args.func(args)
        captured = capsys.readouterr()
        assert captured.out.strip() == "555 556"
        assert captured.err == ""

    def test_quiet_still_warns_on_incomplete_response(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.get.return_value = mock_response(200, self.envelope(
            truncated=True, omitted_count=1, omitted_contract_ids=[999],
        ))
        args = parse_argv(["show", "machine-contracts", "1", "-q"])
        args.func(args)
        captured = capsys.readouterr()
        assert captured.out.strip() == "555"
        assert "truncated" in captured.err
        assert "999" in captured.err

    def test_warns_on_incomplete_response(self, parse_argv, patch_get_client, mock_response, capsys):
        patch_get_client.get.return_value = mock_response(200, self.envelope(
            truncated=True, omitted_count=1, omitted_contract_ids=[999],
            billing_degraded=True, aggregation_degraded=True,
        ))
        args = parse_argv(["show", "machine-contracts", "1"])
        args.func(args)
        err = capsys.readouterr().err
        assert "truncated" in err
        assert "999" in err
        assert "billing data" in err
        assert "GPU details" in err


class TestListMachineMinChunkDefault:
    # Backend web/views/machines.py:53 does `int(params.get("min_chunk", 1))` — if the
    # key is present but null, int(None) raises and is caught as HTTPBadRequest
    # ("Invalid machine id or min_chunk"). The CLI must send 1 when --min_chunk is
    # omitted, matching the backend's implicit default.
    def test_list_machine_defaults_min_chunk_to_one(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.put.return_value = mock_response(200, {"success": True})
        args = parse_argv(["list", "machine", "42", "-g", "0.5"])
        args.func(args)
        patch_get_client.put.assert_called_once()
        body = patch_get_client.put.call_args[1]["json_data"]
        assert body["min_chunk"] == 1, f"min_chunk={body['min_chunk']!r} would trigger backend 400"

    def test_list_machines_defaults_min_chunk_to_one(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.put.return_value = mock_response(200, {"success": True})
        args = parse_argv(["list", "machines", "11", "22", "-g", "0.5"])
        args.func(args)
        assert patch_get_client.put.call_count == 2
        for call in patch_get_client.put.call_args_list:
            assert call[1]["json_data"]["min_chunk"] == 1

    def test_list_machine_explicit_min_chunk_wins(self, parse_argv, patch_get_client, mock_response):
        patch_get_client.put.return_value = mock_response(200, {"success": True})
        args = parse_argv(["list", "machine", "42", "-g", "0.5", "-m", "4"])
        args.func(args)
        body = patch_get_client.put.call_args[1]["json_data"]
        assert body["min_chunk"] == 4


class TestSelfTestMachineCleanup:
    def test_successful_destroy_does_not_warn_when_instance_is_already_gone(
        self, parse_argv, monkeypatch, capsys
    ):
        from vastai.cli.commands import machines

        offer = {
            "id": 777,
            "cuda_max_good": "13.0",
            "compute_cap": 860,
            "dlperf": 1,
            "reliability": 0.99,
            "direct_port_count": 5,
            "pcie_bw": 3.0,
            "gpu_total_ram": 12288,
            "inet_down": 500,
            "inet_up": 500,
            "gpu_ram": 8,
            "cpu_ram": 16000,
            "cpu_cores": 4,
            "num_gpus": 1,
        }
        running_instance = {
            "id": 123,
            "actual_status": "running",
            "intended_status": "running",
            "public_ipaddr": "127.0.0.1",
            "ports": {"5000/tcp": [{"HostPort": "5000"}]},
            "status_msg": "",
        }

        monkeypatch.setattr(machines.offers_api, "search_offers", Mock(return_value=[offer]))
        monkeypatch.setattr(machines.instances_api, "create_instance", Mock(return_value={"new_contract": 123}))
        monkeypatch.setattr(machines.instances_api, "show_instance", Mock(side_effect=[
            running_instance,
            running_instance,
            None,
        ]))
        destroy_instance = Mock(return_value={"success": True})
        monkeypatch.setattr(machines.instances_api, "destroy_instance", destroy_instance)
        monkeypatch.setattr(machines.requests, "get", lambda *_, **__: SimpleNamespace(status_code=200, text="DONE"))
        monkeypatch.setattr(machines.time, "sleep", lambda *_: None)

        args = parse_argv(["self-test", "machine", "46368"])
        with pytest.raises(SystemExit) as exit_info:
            args.func(args)

        assert exit_info.value.code == 0
        assert destroy_instance.call_count == 1
        captured = capsys.readouterr()
        assert "Instance 123 destroyed successfully on attempt 1." in captured.out
        assert "WARNING: failed to destroy test instance 123" not in captured.out


class TestListMachineEpilogDoesNotPromiseEmail:
    """Regression: epilogs must not reference the email that no longer carries details."""

    def _epilog_lower(self, cli_parser, command):
        # The two-word command name keys into the registered subparser tree.
        sp = cli_parser.subparsers().choices[command]
        return (sp.epilog or "").lower()

    def test_list_machine_epilog_no_email(self, cli_parser):
        assert "email" not in self._epilog_lower(cli_parser, "list machine")

    def test_list_machines_epilog_no_email(self, cli_parser):
        assert "email" not in self._epilog_lower(cli_parser, "list machines")


class TestSelfTestMachineIgnoreRequirements:
    def test_ignore_requirements_warns_on_success(self, parse_argv, monkeypatch, capsys):
        from vastai.cli.commands import machines

        offer = {
            "id": 202,
            "dlperf": 1.0,
            "cuda_max_good": 13.0,
            "compute_cap": 1200,
            "reliability": 0.99,
            "direct_port_count": 10,
            "pcie_bw": 4.0,
            "gpu_total_ram": 32 * 1024,
            "inet_down": 200.0,
            "inet_up": 200.0,
            "gpu_ram": 32,
            "cpu_ram": 64 * 1024,
            "cpu_cores": 8,
            "num_gpus": 1,
        }
        instance = {
            "intended_status": "running",
            "actual_status": "running",
            "public_ipaddr": "203.0.113.10",
            "ports": {"5000/tcp": [{"HostPort": "5000"}]},
        }

        monkeypatch.setattr(machines.offers_api, "search_offers", Mock(return_value=[offer]))
        monkeypatch.setattr(machines.instances_api, "create_instance", Mock(return_value={"new_contract": 303}))
        monkeypatch.setattr(machines.instances_api, "show_instance", Mock(return_value=instance))
        monkeypatch.setattr(machines.instances_api, "destroy_instance", Mock(return_value={"success": True}))
        monkeypatch.setattr(machines.requests, "get", lambda *_, **__: SimpleNamespace(status_code=200, text="DONE"))
        monkeypatch.setattr(machines.time, "sleep", lambda *_: None)

        args = parse_argv(["self-test", "machine", "123", "--ignore-requirements"])
        with pytest.raises(SystemExit) as exc_info:
            args.func(args)

        assert exc_info.value.code == 0
        out = capsys.readouterr().out
        assert "WARNING: --ignore-requirements is set." in out
        assert "Requirement checks are skipped as a pass/fail gate" in out
        assert "does not qualify this machine for verification" in out
        assert out.count("does not qualify this machine for verification") >= 2
        assert "Test passed." in out

    def test_ignore_requirements_warning_in_raw_summary(self, parse_argv, monkeypatch, capsys):
        from vastai.cli.commands import machines

        monkeypatch.setattr(machines.offers_api, "search_offers", Mock(return_value=[]))

        args = parse_argv(["--raw", "self-test", "machine", "0", "--ignore-requirements"])
        result = args.func(args)

        assert result["success"] is False
        assert capsys.readouterr().out == ""
        raw = result
        assert raw["success"] is False
        assert "warning" in raw
        assert "Requirement checks are skipped as a pass/fail gate" in raw["warning"]
        assert "does not qualify this machine for verification" in raw["warning"]


def _self_test_offer(**overrides):
    offer = {
        "id": 1001,
        "machine_id": "42",
        "gpu_name": "RTX_4090",
        "num_gpus": 1,
        "dph_total": 0.5,
        "dlperf": 100,
        "cuda_max_good": 12.8,
        "compute_cap": 890,
        "reliability": 0.99,
        "direct_port_count": 5,
        "pcie_bw": 3.2,
        "inet_down": 200,
        "inet_up": 200,
        "gpu_ram": 24,
        "gpu_total_ram": 24 * 1024,
        "cpu_ram": 32 * 1024,
        "cpu_cores": 4,
    }
    offer.update(overrides)
    return offer


def _http_error(status_code, message=None):
    response = Mock(status_code=status_code)
    error = requests.exceptions.HTTPError(
        message or f"{status_code} Client Error for url: https://console.vast.ai/api/v0/bundles/?api_key=secret"
    )
    error.response = response
    return error


def _run_self_test_until_create(parse_argv, monkeypatch, offer, extra_args=()):
    monkeypatch.delenv("VAST_SELF_TEST_IMAGE", raising=False)
    monkeypatch.delenv("VAST_SELF_TEST_LABEL", raising=False)
    monkeypatch.delenv("VAST_SELF_TEST_OFFER_ID", raising=False)
    monkeypatch.delenv("VAST_SELF_TEST_CREATED_INSTANCE_ID_FILE", raising=False)
    monkeypatch.setattr(
        "vastai.cli.commands.machines.offers_api.search_offers",
        Mock(return_value=[offer]),
    )
    create = Mock(side_effect=RuntimeError("stop before live rental"))
    monkeypatch.setattr("vastai.cli.commands.machines.instances_api.create_instance", create)

    args = parse_argv(["self-test", "machine", "42", "--raw", *extra_args])
    result = args.func(args)
    return result, create


CUDA_ERROR_CONTAINED_MARKER = (
    "ERROR 2: Contained CUDA device fault in all-GPU ResNet18 "
    "(possible peer-memory/NVLink access or hardware fault); not CUDA "
    "out-of-memory/VRAM exhaustion. SELF_TEST_FAILURE[cuda_error_contained]: "
    "Cause: AcceleratorError: CUDA error: Invalid access of peer GPU memory over "
    "nvlink or a hardware error cudaErrorContained. Restart the failed "
    "process/container; then check GPU topology and all-pairs CUDA P2P, "
    "NVLink/NVSwitch, Fabric Manager/NVLSM, and Xid/ECC/driver logs."
)


def _patch_cuda_error_contained_runtime(monkeypatch):
    monkeypatch.delenv("VAST_SELF_TEST_CREATED_INSTANCE_ID_FILE", raising=False)
    offer = _self_test_offer(
        gpu_name="A100 SXM4",
        num_gpus=4,
        gpu_ram=40,
        gpu_total_ram=4 * 40 * 1024,
        cpu_ram=160 * 1024,
        cpu_cores=16,
        inet_down=1000,
        inet_up=1000,
    )
    running_instance = {
        "id": 123,
        "actual_status": "running",
        "intended_status": "running",
        "public_ipaddr": "127.0.0.1",
        "ports": {"5000/tcp": [{"HostPort": "45000"}]},
        "status_msg": "",
    }
    destroyed = set()

    def show_instance(client, id):
        if id in destroyed:
            return {"id": id, "actual_status": "destroyed", "intended_status": "destroyed"}
        return running_instance

    def destroy_instance(client, id):
        destroyed.add(id)
        return {"success": True}

    monkeypatch.setattr(
        "vastai.cli.commands.machines.offers_api.search_offers",
        Mock(return_value=[offer]),
    )
    create = Mock(return_value={"new_contract": 123})
    monkeypatch.setattr(
        "vastai.cli.commands.machines.instances_api.create_instance",
        create,
    )
    monkeypatch.setattr(
        "vastai.cli.commands.machines.instances_api.show_instance",
        show_instance,
    )
    monkeypatch.setattr(
        "vastai.cli.commands.machines.instances_api.destroy_instance",
        destroy_instance,
    )
    monkeypatch.setattr("vastai.cli.commands.machines.time.sleep", lambda *_: None)
    monkeypatch.setattr(
        "vastai.cli.commands.machines.requests.get",
        Mock(
            return_value=SimpleNamespace(
                status_code=200,
                text="\n".join(
                    (
                        "Starting tests...",
                        "Running system requirements test...",
                        "TESTED : System requirements test passed.",
                        "Running ResNet18 test on all GPUs...",
                        CUDA_ERROR_CONTAINED_MARKER,
                    )
                ),
            )
        ),
    )
    return destroyed, create


class TestSelfTestMachineDiagnostics:
    def test_no_offer_raw_returns_structured_failure(
        self, parse_argv, patch_get_client, monkeypatch, capsys
    ):
        search = Mock(side_effect=[[], []])
        monkeypatch.setattr("vastai.cli.commands.machines.offers_api.search_offers", search)

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        captured = capsys.readouterr()
        assert captured.out == ""
        assert result["success"] is False
        assert result["reason"] == "No on-demand offer found for machine 42."
        assert result["failure_code"] == "no_offer"
        assert result["phase"] == "preflight"
        assert result["machine_id"] == "42"
        assert result["checks"][0]["id"] == "offer.available"
        assert result["failure"]["likely_causes"]
        assert result["failure"]["root_state"] == "offline_or_not_listed"
        assert result["failure"]["confidence"] == "low"
        assert search.call_count == 2

    def test_no_offer_with_visible_machine_reports_zero_active_offers(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        search = Mock(side_effect=[[], []])
        monkeypatch.setattr("vastai.cli.commands.machines.offers_api.search_offers", search)
        monkeypatch.setattr(
            "vastai.cli.commands.machines.machines_api.show_machine",
            Mock(return_value=[{"id": 42, "hostname": "host-42"}]),
        )

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        assert result["failure_code"] == "no_offer"
        assert result["failure"]["root_state"] == "zero_active_offers"
        assert result["failure"]["confidence"] == "medium"
        assert "Machine lookup returned a visible machine record." in result["failure"]["evidence"]
        assert result["diagnostics"]["offer_search"]["machine_lookup"]["row_count"] == 1

    def test_offer_search_permission_error_reports_api_permission_failed(
        self, parse_argv, patch_get_client, monkeypatch, capsys
    ):
        search = Mock(side_effect=_http_error(401))
        monkeypatch.setattr("vastai.cli.commands.machines.offers_api.search_offers", search)

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        captured = capsys.readouterr()
        assert captured.out == ""
        assert result["failure_code"] == "api_permission_failed"
        assert result["failure"]["root_state"] == "api_permission_failed"
        assert result["failure"]["confidence"] == "high"
        assert result["diagnostics"]["offer_search"]["search_error"]["status_code"] == 401
        assert "api_key=secret" not in str(result)
        assert search.call_count == 1

    def test_machine_lookup_permission_error_reports_api_permission_failed(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        search = Mock(side_effect=[[], []])
        monkeypatch.setattr("vastai.cli.commands.machines.offers_api.search_offers", search)
        monkeypatch.setattr(
            "vastai.cli.commands.machines.machines_api.show_machine",
            Mock(side_effect=_http_error(403)),
        )

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        assert result["failure_code"] == "api_permission_failed"
        assert result["failure"]["root_state"] == "api_permission_failed"
        assert result["diagnostics"]["offer_search"]["machine_lookup"]["status_code"] == 403

    def test_machine_lookup_transport_error_is_recorded_without_aborting(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        search = Mock(side_effect=[[], []])
        monkeypatch.setattr("vastai.cli.commands.machines.offers_api.search_offers", search)
        monkeypatch.setattr(
            "vastai.cli.commands.machines.machines_api.show_machine",
            Mock(
                side_effect=requests.exceptions.Timeout(
                    "timeout for url: https://console.vast.ai/api/v0/machines/42/?api_key=secret"
                )
            ),
        )

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        lookup = result["diagnostics"]["offer_search"]["machine_lookup"]
        assert result["failure_code"] == "no_offer"
        assert result["failure"]["root_state"] == "offline_or_not_listed"
        assert lookup["status"] == "lookup_error"
        assert lookup["status_code"] is None
        assert "api_key=REDACTED" in lookup["error"]
        assert "api_key=secret" not in str(result)

    def test_no_rentable_offer_reports_currently_rented_state(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        broader_offer = _self_test_offer(rentable=False, rented=True)
        search = Mock(side_effect=[[], [broader_offer]])
        monkeypatch.setattr("vastai.cli.commands.machines.offers_api.search_offers", search)

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        assert result["failure_code"] == "no_rentable_offer"
        assert result["failure"]["root_state"] == "currently_rented"
        assert result["failure"]["confidence"] == "medium"
        assert any("rented=true" in item for item in result["failure"]["evidence"])

    def test_no_rentable_offer_reports_deverified_or_below_threshold(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        broader_offer = _self_test_offer(
            rentable=False,
            rented=False,
            reliability=0.89,
            vericode=8,
            verified=False,
            error_description="direct port verification failed",
        )
        search = Mock(side_effect=[[], [broader_offer]])
        monkeypatch.setattr("vastai.cli.commands.machines.offers_api.search_offers", search)

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        assert result["failure_code"] == "no_rentable_offer"
        assert result["failure"]["root_state"] == "deverified_or_below_threshold"
        assert result["diagnostics"]["offer_search"]["broader_offers"][0]["vericode"] == 8
        assert result["diagnostics"]["offer_search"]["broader_offers"][0]["verified"] is False
        assert any("vericode=8" in item for item in result["failure"]["evidence"])

    def test_no_offer_non_raw_renders_once_without_stale_placeholders(
        self, parse_argv, patch_get_client, monkeypatch, capsys
    ):
        broader_offer = _self_test_offer(rentable=False, rented=True)
        search = Mock(side_effect=[[], [broader_offer]])
        monkeypatch.setattr("vastai.cli.commands.machines.offers_api.search_offers", search)

        args = parse_argv(["self-test", "machine", "42"])
        with pytest.raises(SystemExit) as exc_info:
            args.func(args)

        captured = capsys.readouterr()
        assert exc_info.value.code == 1
        assert captured.out.count("Preflight diagnostics for machine 42 failed:") == 1
        assert "actual: 0 offers" in captured.out
        assert "required: >= 1 offers" in captured.out
        assert "vastai search offers 'machine_id=42 rentable=any rented=any'" in captured.out
        assert "Root state: currently_rented" in captured.out
        assert "Suggested steps:" in captured.out
        assert "{machine_id}" not in captured.out
        assert "--filter" not in captured.out

    def test_preflight_outputs_actual_required_once(
        self, parse_argv, patch_get_client, monkeypatch, capsys
    ):
        bad_offer = _self_test_offer(cuda_max_good=11.7, reliability=0.9)
        search = Mock(return_value=[bad_offer])
        monkeypatch.setattr("vastai.cli.commands.machines.offers_api.search_offers", search)

        args = parse_argv(["self-test", "machine", "42"])
        with pytest.raises(SystemExit) as exc_info:
            args.func(args)

        captured = capsys.readouterr()
        assert exc_info.value.code == 1
        assert captured.out.count("Preflight diagnostics for machine 42 failed:") == 1
        assert "- CUDA version" in captured.out
        assert "actual: 11.7 CUDA" in captured.out
        assert "required: >= 11.8 CUDA" in captured.out
        assert "{machine_id}" not in captured.out
        assert "--filter" not in captured.out
        assert search.call_count == 1

    def test_selected_offer_is_reused_for_rental(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        monkeypatch.delenv("VAST_SELF_TEST_OFFER_ID", raising=False)
        lower_offer = _self_test_offer(id=1001, dlperf=10)
        selected_offer = _self_test_offer(id=2002, dlperf=50)
        search = Mock(return_value=[lower_offer, selected_offer])
        create = Mock(side_effect=RuntimeError("stop before live rental"))
        monkeypatch.setattr("vastai.cli.commands.machines.offers_api.search_offers", search)
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.create_instance", create)

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        assert result["failure_code"] == "instance_create_failed"
        assert search.call_count == 1
        create.assert_called_once()
        assert create.call_args.kwargs["id"] == 2002
        assert create.call_args.kwargs["runtype"] == "ssh_direc ssh_proxy"
        assert create.call_args.kwargs["jupyter_lab"] is False
        assert result["diagnostics"]["launch"]["runtype"] == "ssh_direc ssh_proxy"

    def test_default_offer_selection_still_prefers_highest_dlperf(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        monkeypatch.delenv("VAST_SELF_TEST_OFFER_ID", raising=False)
        lower_offer = _self_test_offer(id=1001, dlperf=10)
        higher_offer = _self_test_offer(id=2002, dlperf=50)
        search = Mock(return_value=[lower_offer, higher_offer])
        create = Mock(side_effect=RuntimeError("stop before live rental"))
        monkeypatch.setattr("vastai.cli.commands.machines.offers_api.search_offers", search)
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.create_instance", create)

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        assert result["failure_code"] == "instance_create_failed"
        assert search.call_count == 1
        assert create.call_args.kwargs["id"] == 2002

    def test_valid_environment_offer_pin_overrides_dlperf_selection(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        pinned_offer = _self_test_offer(id="1001", dlperf=10)
        higher_offer = _self_test_offer(id=2002, dlperf=50)
        search = Mock(return_value=[pinned_offer, higher_offer])
        create = Mock(side_effect=RuntimeError("stop before live rental"))
        monkeypatch.setenv("VAST_SELF_TEST_OFFER_ID", "001001")
        monkeypatch.setattr("vastai.cli.commands.machines.offers_api.search_offers", search)
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.create_instance", create)

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        assert result["failure_code"] == "instance_create_failed"
        assert search.call_count == 1
        create.assert_called_once()
        assert create.call_args.kwargs["id"] == 1001
        assert create.call_args.kwargs["price"] is None
        assert result["offer"]["id"] == "1001"
        assert result["diagnostics"]["offer_search"]["requested_offer_id"] == 1001
        search_kwargs = search.call_args.kwargs
        assert search_kwargs["query"]["machine_id"] == {"eq": "42"}
        assert search_kwargs["query"]["rentable"] == {"eq": True}
        assert search_kwargs["offer_type"] == "on-demand"
        assert search_kwargs["storage"] == 5.0
        assert search_kwargs["no_default"] is True

    @pytest.mark.parametrize("invalid_offer_id", ["", "0", "-1", "+1", "1.5", "abc", " 1"])
    def test_invalid_environment_offer_pin_is_rejected_before_client_and_search(
        self, parse_argv, monkeypatch, invalid_offer_id
    ):
        from vastai.cli.commands import machines

        get_client = Mock()
        search = Mock()
        create = Mock()
        monkeypatch.setenv("VAST_SELF_TEST_OFFER_ID", invalid_offer_id)
        monkeypatch.setattr(machines, "get_client", get_client)
        monkeypatch.setattr(machines.offers_api, "search_offers", search)
        monkeypatch.setattr(machines.instances_api, "create_instance", create)

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        assert result["success"] is False
        assert result["stage"] == "validate_offer_id"
        assert result["failure_code"] == "invalid_offer_id"
        assert result["failure"]["code"] == "invalid_offer_id"
        assert "VAST_SELF_TEST_OFFER_ID" in result["reason"]
        get_client.assert_not_called()
        search.assert_not_called()
        create.assert_not_called()

    def test_invalid_environment_offer_pin_non_raw_exits_one_before_client(
        self, parse_argv, monkeypatch, capsys
    ):
        from vastai.cli.commands import machines

        get_client = Mock()
        search = Mock()
        monkeypatch.setenv("VAST_SELF_TEST_OFFER_ID", "not-an-id")
        monkeypatch.setattr(machines, "get_client", get_client)
        monkeypatch.setattr(machines.offers_api, "search_offers", search)

        args = parse_argv(["self-test", "machine", "42"])
        with pytest.raises(SystemExit) as exc_info:
            args.func(args)

        assert exc_info.value.code == 1
        assert "VAST_SELF_TEST_OFFER_ID must be a positive integer" in capsys.readouterr().out
        get_client.assert_not_called()
        search.assert_not_called()

    def test_absent_environment_offer_pin_fails_before_create(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offers = [
            _self_test_offer(id=1001, dlperf=10),
            _self_test_offer(id=2002, dlperf=50),
        ]
        search = Mock(return_value=offers)
        create = Mock()
        monkeypatch.setenv("VAST_SELF_TEST_OFFER_ID", "3003")
        monkeypatch.setattr("vastai.cli.commands.machines.offers_api.search_offers", search)
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.create_instance", create)

        args = parse_argv(
            ["self-test", "machine", "42", "--raw", "--no-support-bundle"]
        )
        result = args.func(args)

        assert result["success"] is False
        assert result["stage"] == "select_offer"
        assert result["failure_code"] == "pinned_offer_not_available"
        assert result["diagnostics"]["offer_search"]["requested_offer_id"] == 3003
        assert result["diagnostics"]["offer_search"]["strict_offer_ids"] == [1001, 2002]
        assert search.call_count == 1
        create.assert_not_called()

    def test_preflight_normalizes_api_gpu_ram_units(
        self, parse_argv, patch_get_client, monkeypatch, capsys
    ):
        bad_offer = _self_test_offer(gpu_ram=6 * 1024, gpu_total_ram=0)
        search = Mock(return_value=[bad_offer])
        monkeypatch.setattr("vastai.cli.commands.machines.offers_api.search_offers", search)

        args = parse_argv(["self-test", "machine", "42"])
        with pytest.raises(SystemExit) as exc_info:
            args.func(args)

        captured = capsys.readouterr()
        assert exc_info.value.code == 1
        assert "- GPU RAM" in captured.out
        assert "actual: 6.0 GiB" in captured.out
        assert "required: > 7 GiB" in captured.out

    def test_preflight_uses_canonical_vram_for_b300(
        self, parse_argv, patch_get_client, monkeypatch, capsys
    ):
        offer = _self_test_offer(
            gpu_name="B300",
            gpu_ram=288,
            gpu_total_ram=288 * 1024,
            num_gpus=1,
            reliability=0.9,
            cpu_ram=320 * 1024,
        )
        search = Mock(return_value=[offer])
        monkeypatch.setattr("vastai.cli.commands.machines.offers_api.search_offers", search)

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        captured = capsys.readouterr()
        gpu_ram_check = next(check for check in result["checks"] if check["id"] == "gpu.ram")
        raw = json.dumps(result)
        assert result["failure_code"] == "preflight_requirements_failed"
        assert gpu_ram_check["status"] == "pass"
        assert gpu_ram_check["actual"] == 288
        assert "0.28" not in captured.out
        assert "0.28125" not in captured.out
        assert "0.28" not in raw
        assert "0.28125" not in raw

    def test_preflight_uses_canonical_total_ram_per_gpu(self):
        from vastai.cli.self_test.machine_diagnostics import preflight_requirement_checks

        offer = _self_test_offer(
            gpu_ram=288,
            gpu_total_ram=8 * 80 * 1024,
            num_gpus=8,
            cpu_ram=700 * 1024,
            cpu_cores=24,
        )

        checks = preflight_requirement_checks(offer)
        gpu_ram_check = next(check for check in checks if check["id"] == "gpu.ram")
        assert gpu_ram_check["status"] == "pass"
        assert gpu_ram_check["actual"] == 80

    def test_preflight_direct_port_recommendation_is_advisory_not_gate(self):
        from vastai.cli.self_test.machine_diagnostics import (
            failed_checks,
            informational_checks,
            preflight_requirement_checks,
        )

        offer = _self_test_offer(
            num_gpus=8,
            gpu_ram=24 * 1024,
            gpu_total_ram=8 * 24 * 1024,
            cpu_ram=256 * 1024,
            cpu_cores=32,
            direct_port_count=600,
            inet_down=600,
            inet_up=600,
        )

        checks = preflight_requirement_checks(offer)
        direct_ports = next(check for check in checks if check["id"] == "network.direct_ports")
        advisory = next(
            check
            for check in informational_checks(checks)
            if check["id"] == "network.direct_ports.recommended"
        )

        assert direct_ports["status"] == "pass"
        assert advisory["status"] == "info"
        assert advisory["actual"] == 600
        assert advisory["required"] == 800
        assert advisory["operator"] == ">="
        assert "100 direct ports per listed GPU" in advisory["purpose"]
        assert advisory not in failed_checks(checks)

    def test_preflight_has_no_direct_port_advisory_at_recommendation(self):
        from vastai.cli.self_test.machine_diagnostics import (
            informational_checks,
            preflight_requirement_checks,
        )

        offer = _self_test_offer(
            num_gpus=8,
            gpu_ram=24 * 1024,
            gpu_total_ram=8 * 24 * 1024,
            cpu_ram=256 * 1024,
            cpu_cores=32,
            direct_port_count=800,
            inet_down=600,
            inet_up=600,
        )

        checks = preflight_requirement_checks(offer)

        assert all(
            check["id"] != "network.direct_ports.recommended"
            for check in informational_checks(checks)
        )

    def test_preflight_direct_port_minimum_is_four_per_host(self):
        from vastai.cli.self_test.machine_diagnostics import preflight_requirement_checks

        offer = _self_test_offer(
            num_gpus=8,
            gpu_ram=24 * 1024,
            gpu_total_ram=8 * 24 * 1024,
            cpu_ram=256 * 1024,
            cpu_cores=32,
            direct_port_count=3,
            inet_down=600,
            inet_up=600,
        )

        checks = preflight_requirement_checks(offer)
        direct_ports = next(check for check in checks if check["id"] == "network.direct_ports")

        assert direct_ports["status"] == "fail"
        assert direct_ports["actual"] == 3
        assert direct_ports["required"] == 4
        assert direct_ports["operator"] == ">="
        assert "at least 4 directly mapped ports on the host" in direct_ports["purpose"]

    def test_preflight_direct_port_minimum_does_not_scale_by_gpu_count(self):
        from vastai.cli.self_test.machine_diagnostics import preflight_requirement_checks

        offer = _self_test_offer(
            num_gpus=8,
            gpu_ram=24 * 1024,
            gpu_total_ram=8 * 24 * 1024,
            cpu_ram=256 * 1024,
            cpu_cores=32,
            direct_port_count=4,
            inet_down=600,
            inet_up=600,
        )

        checks = preflight_requirement_checks(offer)
        direct_ports = next(check for check in checks if check["id"] == "network.direct_ports")

        assert direct_ports["status"] == "pass"
        assert direct_ports["required"] == 4

    def test_preflight_direct_port_recommendation_renders_advisory(
        self, parse_argv, patch_get_client, monkeypatch, capsys
    ):
        offer = _self_test_offer(
            num_gpus=8,
            gpu_ram=24 * 1024,
            gpu_total_ram=8 * 24 * 1024,
            cpu_ram=256 * 1024,
            cpu_cores=32,
            direct_port_count=600,
            inet_down=600,
            inet_up=600,
            reliability=0.9,
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )

        args = parse_argv(["self-test", "machine", "42"])
        with pytest.raises(SystemExit) as exc_info:
            args.func(args)

        captured = capsys.readouterr()
        assert exc_info.value.code == 1
        assert "Preflight advisory for machine 42:" in captured.out
        assert "Direct port count recommendation" in captured.out
        assert "actual: 600.0 ports" in captured.out
        assert "recommended: >= 800 ports" in captured.out
        assert "This is advisory only, not a self-test gate." in captured.out

    def test_preflight_caps_system_ram_requirement_for_huge_vram_hosts(self):
        from vastai.cli.self_test.machine_diagnostics import preflight_requirement_checks

        offer = _self_test_offer(
            gpu_name="B300 SXM6 AC",
            num_gpus=8,
            gpu_ram=275040,
            gpu_total_ram=2200320,
            cpu_ram=2063831,
            cpu_cores=192,
            direct_port_count=998,
            inet_down=600,
            inet_up=600,
        )

        checks = preflight_requirement_checks(offer)
        system_ram = next(check for check in checks if check["id"] == "system.ram")

        assert system_ram["status"] == "pass"
        assert system_ram["actual"] == 2063831
        assert system_ram["required"] == 2000000
        assert "2 TB" in system_ram["purpose"]

    def test_preflight_system_ram_cap_still_fails_below_two_tb(self):
        from vastai.cli.self_test.machine_diagnostics import preflight_requirement_checks

        offer = _self_test_offer(
            gpu_name="B300 SXM6 AC",
            num_gpus=8,
            gpu_ram=275040,
            gpu_total_ram=2200320,
            cpu_ram=1900000,
            cpu_cores=192,
            direct_port_count=998,
            inet_down=600,
            inet_up=600,
        )

        checks = preflight_requirement_checks(offer)
        system_ram = next(check for check in checks if check["id"] == "system.ram")

        assert system_ram["status"] == "fail"
        assert system_ram["actual"] == 1900000
        assert system_ram["required"] == 2000000

    def test_ignore_requirements_includes_failed_checks_and_continues(
        self, parse_argv, patch_get_client, monkeypatch, capsys
    ):
        bad_offer = _self_test_offer(reliability=0.9)
        search = Mock(return_value=[bad_offer])
        create = Mock(side_effect=RuntimeError("stop before live rental"))
        monkeypatch.setattr("vastai.cli.commands.machines.offers_api.search_offers", search)
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.create_instance", create)

        args = parse_argv(["self-test", "machine", "42", "--ignore-requirements"])
        with pytest.raises(SystemExit) as exc_info:
            args.func(args)

        captured = capsys.readouterr()
        assert exc_info.value.code == 1
        assert "Continuing despite unmet requirements because --ignore-requirements is set." in captured.out
        assert "WARNING: --ignore-requirements is set." in captured.out
        assert "does not qualify this machine for verification" in captured.out
        create.assert_called_once()
        assert search.call_count == 1

    def test_ignore_requirements_runtime_success_preserves_preflight_as_metadata(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        from vastai.cli.commands import machines

        bad_offer = _self_test_offer(gpu_ram=6 * 1024, gpu_total_ram=6 * 1024, inet_up=98)
        running_instance = {
            "id": 123,
            "actual_status": "running",
            "intended_status": "running",
            "public_ipaddr": "127.0.0.1",
            "ports": {"5000/tcp": [{"HostPort": "5000"}]},
            "status_msg": "",
        }
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[bad_offer]),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            Mock(return_value={"new_contract": 123}),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.show_instance",
            Mock(side_effect=[running_instance, running_instance, None]),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.destroy_instance",
            Mock(return_value={"success": True}),
        )
        monkeypatch.setattr(machines.requests, "get", lambda *_, **__: SimpleNamespace(status_code=200, text="DONE"))
        monkeypatch.setattr(machines.time, "sleep", lambda *_: None)

        args = parse_argv(["self-test", "machine", "42", "--ignore-requirements", "--raw"])
        result = args.func(args)

        assert result["success"] is True
        assert result["failure_code"] is None
        assert result["failure"] is None
        assert result["warning"]
        assert result["diagnostics"]["requirements_ignored"] is True
        assert result["diagnostics"]["preflight_failure"]["code"] == "preflight_requirements_failed"
        assert result["diagnostics"].get("runtime_failure") is None
        assert {check["id"] for check in result["checks"] if check["status"] == "fail"} == {
            "network.upload",
            "gpu.ram",
        }

    def test_ignore_reliability_continues_only_past_reliability_gate(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer(reliability=0.9)

        result, create = _run_self_test_until_create(
            parse_argv,
            monkeypatch,
            offer,
            ["--ignore-reliability"],
        )

        create.assert_called_once()
        reliability = next(check for check in result["checks"] if check["id"] == "reliability")
        assert reliability["status"] == "fail"
        assert reliability["ignored"] is True
        assert reliability["ignored_by"] == "--ignore-reliability"
        assert result["diagnostics"]["reliability_ignored"] is True
        assert result["diagnostics"]["ignored_preflight_check_ids"] == ["reliability"]
        assert "preflight_failure" not in result["diagnostics"]
        assert "--ignore-reliability is set" in result["warning"]
        env = create.call_args.kwargs["env"]
        assert env["VAST_SELF_TEST_IGNORE_RELIABILITY"] == "1"

    def test_reliability_still_blocks_without_ignore_reliability(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer(reliability=0.9)

        result, create = _run_self_test_until_create(
            parse_argv,
            monkeypatch,
            offer,
        )

        create.assert_not_called()
        assert result["failure_code"] == "preflight_requirements_failed"
        assert result["diagnostics"]["preflight_failure"]["failed_check_ids"] == [
            "reliability"
        ]
        reliability = next(check for check in result["checks"] if check["id"] == "reliability")
        assert reliability["status"] == "fail"
        assert "ignored" not in reliability

    def test_ignore_reliability_can_be_combined_with_ignore_requirements(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer(inet_up=98, reliability=0.9)

        result, create = _run_self_test_until_create(
            parse_argv,
            monkeypatch,
            offer,
            ["--ignore-reliability", "--ignore-requirements"],
        )

        create.assert_called_once()
        assert result["diagnostics"]["requirements_ignored"] is True
        assert result["diagnostics"]["reliability_ignored"] is True
        assert set(
            result["diagnostics"]["preflight_failure"]["failed_check_ids"]
        ) == {"network.upload", "reliability"}
        assert "--ignore-requirements is set" in result["warning"]
        assert create.call_args.kwargs["env"]["VAST_SELF_TEST_IGNORE_RELIABILITY"] == "1"

    def test_ignore_reliability_does_not_bypass_other_requirements(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer(cuda_max_good=11.7, reliability=0.9)

        result, create = _run_self_test_until_create(
            parse_argv,
            monkeypatch,
            offer,
            ["--ignore-reliability"],
        )

        create.assert_not_called()
        assert result["failure_code"] == "preflight_requirements_failed"
        assert result["diagnostics"]["preflight_failure"]["failed_check_ids"] == [
            "cuda.version"
        ]
        reliability = next(check for check in result["checks"] if check["id"] == "reliability")
        assert reliability["status"] == "fail"
        assert reliability["ignored"] is True

    def test_ignore_reliability_help_describes_narrow_scope(self):
        from vastai.cli.commands import machines

        action = machines.self_test__machine.mysignature._option_string_actions[
            "--ignore-reliability"
        ]

        assert "only the reliability preflight requirement" in action.help

    def test_test_image_option_overrides_default_mapping(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        candidate = "vastai/test@sha256:" + ("a" * 64)
        offer = _self_test_offer()
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        create = Mock(side_effect=RuntimeError("stop before live rental"))
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.create_instance", create)

        args = parse_argv(
            ["self-test", "machine", "42", "--test-image", candidate, "--raw"]
        )
        result = args.func(args)

        assert result["diagnostics"]["image"]["override"] is True
        assert create.call_args.kwargs["image"] == candidate
        assert create.call_args.kwargs["runtype"] == "ssh_direc ssh_proxy"

    def test_test_image_help_recommends_an_immutable_digest(self):
        from vastai.cli.commands import machines

        action = machines.self_test__machine.mysignature._option_string_actions[
            "--test-image"
        ]

        assert "exact candidate image reference" in action.help
        assert "repository@sha256:digest" in action.help
        assert "production CUDA mapping" in action.help

    def test_env_test_image_overrides_default_mapping(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer()
        monkeypatch.setenv("VAST_SELF_TEST_IMAGE", "vastai/test:p3-env")
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        create = Mock(side_effect=RuntimeError("stop before live rental"))
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.create_instance", create)

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        assert result["diagnostics"]["image"]["override"] is True
        assert create.call_args.kwargs["image"] == "vastai/test:p3-env"
        assert create.call_args.kwargs["runtype"] == "ssh_direc ssh_proxy"

    def test_default_cuda_mapping_still_selects_official_image(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer(cuda_max_good=12.8, compute_cap=890)
        result, create = _run_self_test_until_create(parse_argv, monkeypatch, offer)

        assert result["diagnostics"]["image"]["override"] is False
        assert create.call_args.kwargs["image"] == "vastai/test:self-test-cli-1.2.4-cuda-12.8"
        assert create.call_args.kwargs["runtype"] == "ssh_direc ssh_proxy"
        assert create.call_args.kwargs["label"] == "vast-self-test-machine-42"
        assert result["diagnostics"]["launch"]["label"] == "vast-self-test-machine-42"
        assert result["diagnostics"]["cli"]["self_test_min_cli_version"] == "1.2.4"
        assert result["diagnostics"]["cli"]["self_test_contract_version"] == "1.2.4"
        assert (
            result["diagnostics"]["cli"]["self_test_image_tag_prefix"]
            == "self-test-cli-1.2.4-cuda"
        )
        env = create.call_args.kwargs["env"]
        assert env["VAST_SELF_TEST_CLI_VERSION"]
        assert env["VAST_SELF_TEST_CLI_CONTRACT_VERSION"] == "1.2.4"
        assert env["VAST_SELF_TEST_IGNORE_RELIABILITY"] == "0"
        assert "-p 1234:1234" not in env

    def test_environment_self_test_label_reaches_launch_and_exact_id_cleanup(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        label = "vast-self-test-pr458.41526-a1_b2"
        monkeypatch.setenv("VAST_SELF_TEST_LABEL", label)
        destroyed, create = _patch_cuda_error_contained_runtime(monkeypatch)

        args = parse_argv(
            ["self-test", "machine", "42", "--raw", "--no-support-bundle"]
        )
        result = args.func(args)

        assert result["failure_code"] == "cuda_error_contained"
        assert result["diagnostics"]["launch"]["label"] == label
        assert create.call_args.kwargs["label"] == label
        assert create.call_args.kwargs["price"] is None
        assert destroyed == {123}

    def test_created_instance_id_handoff_is_published_before_status_polling(
        self, parse_argv, patch_get_client, monkeypatch, tmp_path
    ):
        from vastai.cli.commands import machines

        handoff_path = tmp_path / "created-instance-id"
        handoff_path.touch(mode=0o600)
        if machines.os.name == "posix":
            handoff_path.chmod(0o600)
        monkeypatch.setenv(
            "VAST_SELF_TEST_CREATED_INSTANCE_ID_FILE", str(handoff_path)
        )
        destroyed, _create = _patch_cuda_error_contained_runtime(monkeypatch)
        # The setup intentionally clears opt-in environment state for isolation.
        monkeypatch.setenv(
            "VAST_SELF_TEST_CREATED_INSTANCE_ID_FILE", str(handoff_path)
        )
        original_show = machines.instances_api.show_instance
        handoff_contents_at_status = []

        def show_after_handoff(*args, **kwargs):
            handoff_contents_at_status.append(
                handoff_path.read_bytes() if handoff_path.exists() else None
            )
            return original_show(*args, **kwargs)

        monkeypatch.setattr(
            machines.instances_api, "show_instance", show_after_handoff
        )

        args = parse_argv(
            ["self-test", "machine", "42", "--raw", "--no-support-bundle"]
        )
        result = args.func(args)

        assert result["failure_code"] == "cuda_error_contained"
        assert handoff_contents_at_status
        assert handoff_contents_at_status[0] == b"123\n"
        assert handoff_path.read_bytes() == b"123\n"
        if machines.os.name == "posix":
            assert handoff_path.stat().st_mode & 0o777 == 0o600
        assert destroyed == {123}

    def test_created_instance_id_handoff_failure_is_typed_and_cleans_exact_id(
        self, parse_argv, patch_get_client, monkeypatch, tmp_path
    ):
        from vastai.cli.commands import machines

        handoff_path = tmp_path / "created-instance-id"
        handoff_path.touch(mode=0o600)
        if machines.os.name == "posix":
            handoff_path.chmod(0o600)
        destroyed, _create = _patch_cuda_error_contained_runtime(monkeypatch)
        monkeypatch.setenv(
            "VAST_SELF_TEST_CREATED_INSTANCE_ID_FILE", str(handoff_path)
        )
        monkeypatch.setattr(
            machines.os,
            "replace",
            Mock(side_effect=OSError("simulated durable replace failure")),
        )
        original_show = machines.instances_api.show_instance
        show = Mock(side_effect=original_show)
        monkeypatch.setattr(machines.instances_api, "show_instance", show)

        args = parse_argv(
            ["self-test", "machine", "42", "--raw", "--no-support-bundle"]
        )
        result = args.func(args)

        assert result["success"] is False
        assert result["failure_code"] == "instance_id_handoff_failed"
        assert result["stage"] == "instance_id_handoff_failed"
        assert result["failure"] == result["diagnostics"]["runtime_failure"]
        assert "publish" in result["failure"]["summary"].lower()
        assert machines.requests.get.call_count == 0
        # The only status lookup belongs to finally cleanup; normal polling did not start.
        assert show.call_count == 1
        assert destroyed == {123}
        assert handoff_path.read_bytes() == b""
        assert list(tmp_path.glob(".created-instance-id.*.tmp")) == []

    @pytest.mark.parametrize(
        ("destroy_result", "cleanup_success"),
        [
            ({"success": True}, True),
            ({"success": False, "msg": "simulated destroy refusal"}, False),
        ],
    )
    def test_created_instance_id_handoff_cleanup_destroys_exact_id_after_status_lookup_error(
        self,
        parse_argv,
        patch_get_client,
        monkeypatch,
        tmp_path,
        destroy_result,
        cleanup_success,
    ):
        from vastai.cli.commands import machines

        handoff_path = tmp_path / "created-instance-id"
        handoff_path.touch(mode=0o600)
        if machines.os.name == "posix":
            handoff_path.chmod(0o600)
        _destroyed, _create = _patch_cuda_error_contained_runtime(monkeypatch)
        monkeypatch.setenv(
            "VAST_SELF_TEST_CREATED_INSTANCE_ID_FILE", str(handoff_path)
        )
        monkeypatch.setattr(
            machines.os,
            "replace",
            Mock(side_effect=OSError("simulated durable replace failure")),
        )
        show = Mock(side_effect=RuntimeError("simulated transient status failure"))
        destroy = Mock(return_value=destroy_result)
        monkeypatch.setattr(machines.instances_api, "show_instance", show)
        monkeypatch.setattr(machines.instances_api, "destroy_instance", destroy)

        args = parse_argv(
            ["self-test", "machine", "42", "--raw", "--no-support-bundle"]
        )
        result = args.func(args)

        assert result["failure_code"] == "instance_id_handoff_failed"
        show.assert_called_once_with(patch_get_client, id=123)
        destroy.assert_called_once_with(patch_get_client, id=123)
        assert result["diagnostics"]["cleanup"]["instance_id"] == 123
        assert result["diagnostics"]["cleanup"]["success"] is cleanup_success
        if cleanup_success:
            assert "error" not in result["diagnostics"]["cleanup"]
        else:
            assert "simulated destroy refusal" in result["diagnostics"]["cleanup"]["error"]

    def test_created_instance_id_handoff_failure_non_raw_exits_one_and_cleans(
        self, parse_argv, patch_get_client, monkeypatch, tmp_path
    ):
        handoff_path = tmp_path / "not-a-file"
        handoff_path.mkdir()
        destroyed, _create = _patch_cuda_error_contained_runtime(monkeypatch)
        monkeypatch.setenv(
            "VAST_SELF_TEST_CREATED_INSTANCE_ID_FILE", str(handoff_path)
        )

        args = parse_argv(
            ["self-test", "machine", "42", "--no-support-bundle"]
        )
        with pytest.raises(SystemExit) as exc_info:
            args.func(args)

        assert exc_info.value.code == 1
        assert destroyed == {123}

    def test_successful_runtime_with_destroy_refusal_is_typed_cleanup_failure(
        self, parse_argv, patch_get_client, monkeypatch, capsys
    ):
        from vastai.cli.commands import machines

        _destroyed, _create = _patch_cuda_error_contained_runtime(monkeypatch)
        running_instance = {
            "id": 123,
            "actual_status": "running",
            "intended_status": "running",
            "public_ipaddr": "127.0.0.1",
            "ports": {"5000/tcp": [{"HostPort": "45000"}]},
            "status_msg": "",
        }
        monkeypatch.setattr(
            machines.instances_api,
            "show_instance",
            Mock(return_value=running_instance),
        )
        monkeypatch.setattr(
            machines.requests,
            "get",
            Mock(return_value=SimpleNamespace(status_code=200, text="DONE")),
        )
        destroy = Mock(
            return_value={
                "success": False,
                "msg": "simulated destroy refusal",
            }
        )
        monkeypatch.setattr(machines.instances_api, "destroy_instance", destroy)

        args = parse_argv(
            ["self-test", "machine", "42", "--no-support-bundle"]
        )
        with pytest.raises(SystemExit) as exc_info:
            args.func(args)

        output = capsys.readouterr().out
        assert exc_info.value.code == 1
        assert destroy.call_count >= 10
        assert "Test completed successfully." not in output
        assert "Test passed." not in output
        assert "Exact created test instance 123 destroyed." not in output
        assert "- code: cleanup_failed" in output
        assert "Test failed." in output

    @pytest.mark.parametrize(
        "invalid_contract",
        [None, 0, -1, True, 1.0, "+123", "-1", "not-an-id"],
    )
    def test_invalid_created_contract_does_not_publish_or_poll(
        self,
        parse_argv,
        patch_get_client,
        monkeypatch,
        tmp_path,
        invalid_contract,
    ):
        from vastai.cli.commands import machines

        handoff_path = tmp_path / "created-instance-id"
        monkeypatch.setenv(
            "VAST_SELF_TEST_CREATED_INSTANCE_ID_FILE", str(handoff_path)
        )
        monkeypatch.setattr(
            machines.offers_api,
            "search_offers",
            Mock(return_value=[_self_test_offer()]),
        )
        monkeypatch.setattr(
            machines.instances_api,
            "create_instance",
            Mock(return_value={"new_contract": invalid_contract}),
        )
        show = Mock()
        destroy = Mock()
        monkeypatch.setattr(machines.instances_api, "show_instance", show)
        monkeypatch.setattr(machines.instances_api, "destroy_instance", destroy)

        args = parse_argv(
            ["self-test", "machine", "42", "--raw", "--no-support-bundle"]
        )
        result = args.func(args)

        assert result["success"] is False
        assert result["failure_code"] == "instance_create_missing_contract"
        assert result["stage"] == "create_instance"
        assert not handoff_path.exists()
        show.assert_not_called()
        destroy.assert_not_called()

    @pytest.mark.parametrize(
        "invalid_label",
        [
            "",
            "self-test-missing-prefix",
            "vast-self-test-has space",
            "vast-self-test-has/slash",
            "vast-self-test-non-ascii-é",
            "vast-self-test-" + ("a" * 50),
        ],
    )
    def test_invalid_environment_self_test_label_is_rejected_before_search(
        self, parse_argv, patch_get_client, monkeypatch, invalid_label
    ):
        search = Mock(return_value=[])
        create = Mock()
        monkeypatch.setenv("VAST_SELF_TEST_LABEL", invalid_label)
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers", search
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance", create
        )

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        assert result["success"] is False
        assert result["stage"] == "validate_label"
        assert "VAST_SELF_TEST_LABEL" in result["reason"]
        search.assert_not_called()
        create.assert_not_called()

    def test_configured_hundred_port_range_is_preserved_and_capacity_is_honest(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer(direct_port_count=103)
        monkeypatch.setattr(
            "vastai.cli.commands.machines.resolve_port_range",
            Mock(return_value=(PortRange(40000, 40099), "host_port_range")),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        create = Mock(side_effect=RuntimeError("stop before live rental"))
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            create,
        )

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        env = create.call_args.kwargs["env"]
        assert env["-p 40000-40099:40000-40099/tcp"] == "1"
        assert env["-p 40000-40099:40000-40099/udp"] == "1"
        assert "-p 1234:1234" not in env
        assert result["port_scan"]["expected_ports"] == 100
        assert result["port_scan"]["required_direct_ports"] == 103
        assert result["port_scan"]["available_direct_ports"] == 103

    def test_configured_range_dedupes_overlapping_fixed_port_mappings(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer(direct_port_count=5)
        monkeypatch.setattr(
            "vastai.cli.commands.machines.resolve_port_range",
            Mock(return_value=(PortRange(5000, 5001), "host_port_range")),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        create = Mock(side_effect=RuntimeError("stop before live rental"))
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            create,
        )

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        env = create.call_args.kwargs["env"]
        assert env["-p 5000-5001:5000-5001/tcp"] == "1"
        assert env["-p 5000-5001:5000-5001/udp"] == "1"
        assert "-p 5000:5000" not in env
        assert "-p 5001:5001/udp" not in env
        assert result["port_scan"]["required_direct_ports"] == 3

    @pytest.mark.parametrize(
        "flag",
        ["--port-scan-timeout", "--port-scan-deadline", "--port-ready-timeout"],
    )
    @pytest.mark.parametrize("value", ["0", "-1", "nan", "inf"])
    def test_port_timeout_options_reject_invalid_values(
        self, parse_argv, flag, value
    ):
        with pytest.raises(SystemExit) as exc_info:
            parse_argv(["self-test", "machine", "42", flag, value])

        assert exc_info.value.code == 2

    def test_responder_readiness_failure_cleans_up_without_scanning(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        from vastai.cli.commands import machines

        offer = _self_test_offer(direct_port_count=10)
        running_instance = {
            "id": 123,
            "actual_status": "running",
            "intended_status": "running",
            "public_ipaddr": "203.0.113.10",
            "ports": {
                "5000/tcp": [{"HostPort": "45000"}],
                "40000/tcp": [{"HostPort": "45001"}],
                "40000/udp": [{"HostPort": "45002"}],
            },
            "status_msg": "",
        }
        destroyed = False

        def show_instance(_client, id):
            assert id == 123
            if destroyed:
                return {
                    "id": 123,
                    "actual_status": "destroyed",
                    "intended_status": "destroyed",
                }
            return running_instance

        def destroy_instance(_client, id):
            nonlocal destroyed
            assert id == 123
            destroyed = True
            return {"success": True}

        monkeypatch.setattr(
            machines,
            "resolve_port_range",
            Mock(return_value=(PortRange(40000, 40000), "host_port_range")),
        )
        monkeypatch.setattr(
            machines.offers_api,
            "search_offers",
            Mock(return_value=[offer]),
        )
        monkeypatch.setattr(
            machines.instances_api,
            "create_instance",
            Mock(return_value={"new_contract": 123}),
        )
        monkeypatch.setattr(machines.instances_api, "show_instance", show_instance)
        destroy = Mock(side_effect=destroy_instance)
        monkeypatch.setattr(machines.instances_api, "destroy_instance", destroy)
        monkeypatch.setattr(
            machines,
            "wait_for_port_responder_readiness",
            Mock(return_value={
                "ready": False,
                "reason": "responders still starting",
                "attempts": 3,
            }),
        )
        scan = Mock()
        monkeypatch.setattr(machines, "scan_mapped_port_range", scan)

        args = parse_argv([
            "self-test",
            "machine",
            "42",
            "--raw",
            "--no-support-bundle",
        ])
        result = args.func(args)

        assert result["success"] is False
        assert result["port_scan"]["status"] == "failed"
        assert result["port_scan"]["readiness"]["attempts"] == 3
        assert result["reason"] == "responders still starting"
        scan.assert_not_called()
        destroy.assert_called_once()

    def test_cuda_mapping_selects_cuda_133_exact_match(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer(cuda_max_good=13.3, compute_cap=890)
        result, create = _run_self_test_until_create(parse_argv, monkeypatch, offer)

        assert result["diagnostics"]["image"]["override"] is False
        assert create.call_args.kwargs["image"] == "vastai/test:self-test-cli-1.2.4-cuda-13.3"
        assert "exact match" in result["diagnostics"]["image"]["reason"]

    def test_cuda_mapping_steps_down_to_newest_compatible_image(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer(cuda_max_good=13.2, compute_cap=890)
        result, create = _run_self_test_until_create(parse_argv, monkeypatch, offer)

        assert result["diagnostics"]["image"]["override"] is False
        assert create.call_args.kwargs["image"] == "vastai/test:self-test-cli-1.2.4-cuda-13.0"
        assert "selected newest image <= host CUDA (13.0)" in result["diagnostics"]["image"]["reason"]

    def test_cuda_mapping_uses_cuda_133_for_newer_cuda_hosts(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer(cuda_max_good=13.4, compute_cap=890)
        result, create = _run_self_test_until_create(parse_argv, monkeypatch, offer)

        assert result["diagnostics"]["image"]["override"] is False
        assert create.call_args.kwargs["image"] == "vastai/test:self-test-cli-1.2.4-cuda-13.3"
        assert "selected newest image <= host CUDA (13.3)" in result["diagnostics"]["image"]["reason"]

    def test_cuda_mapping_still_clamps_volta_to_cuda_128(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer(cuda_max_good=13.3, compute_cap=700)
        result, create = _run_self_test_until_create(parse_argv, monkeypatch, offer)

        assert result["diagnostics"]["image"]["override"] is False
        assert create.call_args.kwargs["image"] == "vastai/test:self-test-cli-1.2.4-cuda-12.8"
        assert "clamped to 12.8" in result["diagnostics"]["image"]["reason"]

    def test_startup_status_msg_is_classified_in_raw_output(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer()
        status_msg = "Error response from daemon: manifest for vastai/test:self-test-cli-1.2.4-cuda-99 not found"
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            Mock(return_value={"new_contract": 123}),
        )
        show = Mock(
            side_effect=[
                {
                    "id": 123,
                    "status_msg": status_msg,
                    "actual_status": "created",
                    "intended_status": "running",
                },
                {"id": 123, "actual_status": "running", "intended_status": "running"},
                {"id": 123, "actual_status": "destroyed", "intended_status": "destroyed"},
            ]
        )
        destroy = Mock(return_value={"success": True})
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.show_instance", show)
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.destroy_instance", destroy)

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        assert result["success"] is False
        assert result["failure_code"] == "docker_pull_failed"
        assert result["failure"]["underlying_error"] == status_msg
        assert result["diagnostics"]["runtime_failure"]["code"] == "docker_pull_failed"
        destroy.assert_called_once()

    def test_stopped_startup_status_is_classified_without_waiting_for_timeout(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer()
        status_msg = "docker_build() error writing dockerfile"
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            Mock(return_value={"new_contract": 123}),
        )
        stopped_instance = {
            "id": 123,
            "status_msg": status_msg,
            "actual_status": "loading",
            "intended_status": "stopped",
        }
        show = Mock(side_effect=[stopped_instance, stopped_instance, None])
        destroy = Mock(return_value={"success": True})
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.show_instance", show)
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.destroy_instance", destroy)

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        assert result["success"] is False
        assert result["failure_code"] == "daemon_startup_failed"
        assert result["failure"]["underlying_error"] == status_msg
        assert result["diagnostics"]["runtime_failure"]["code"] == "daemon_startup_failed"
        assert show.call_count == 3
        destroy.assert_called_once()

    def test_cleanup_404_after_destroy_is_not_reported_as_leak(
        self, parse_argv, patch_get_client, monkeypatch, capsys
    ):
        offer = _self_test_offer()
        status_msg = "Error: container failed to start: OCI runtime create failed"
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            Mock(return_value={"new_contract": 123}),
        )
        response = Mock(status_code=404)
        gone = requests.exceptions.HTTPError("404 Client Error: Not Found for url: https://example.test/?api_key=secret")
        gone.response = response
        show = Mock(
            side_effect=[
                {
                    "id": 123,
                    "status_msg": status_msg,
                    "actual_status": "created",
                    "intended_status": "running",
                },
                {"id": 123, "actual_status": "running", "intended_status": "running"},
                gone,
            ]
        )
        destroy = Mock(return_value={"success": True})
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.show_instance", show)
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.destroy_instance", destroy)

        args = parse_argv(["self-test", "machine", "42"])
        with pytest.raises(SystemExit) as exc_info:
            args.func(args)

        captured = capsys.readouterr()
        assert exc_info.value.code == 1
        assert "Runtime failure diagnostics:" in captured.out
        assert "- code: daemon_startup_failed" in captured.out
        assert "- remediation: Inspect docker daemon, OCI runtime, and container startup logs." in captured.out
        assert "WARNING: failed to destroy test instance" not in captured.out
        assert "api_key=secret" not in captured.out
        destroy.assert_called_once()

    def test_create_instance_error_redacts_api_key(
        self, parse_argv, patch_get_client, monkeypatch, capsys
    ):
        offer = _self_test_offer()
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        create = Mock(
            side_effect=RuntimeError(
                "404 Client Error: Not Found for url: https://console.vast.ai/api/v0/instances/?api_key=secret"
            )
        )
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.create_instance", create)

        args = parse_argv(["self-test", "machine", "42"])
        with pytest.raises(SystemExit) as exc_info:
            args.func(args)

        captured = capsys.readouterr()
        assert exc_info.value.code == 1
        assert "api_key=secret" not in captured.out
        assert "api_key=REDACTED" in captured.out

    def test_missing_progress_port_reports_available_ports(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer()
        running_instance = {
            "id": 123,
            "actual_status": "running",
            "intended_status": "running",
            "public_ipaddr": "127.0.0.1",
            "ports": {"22/tcp": [{"HostPort": "40022"}]},
            "status_msg": "",
        }
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            Mock(return_value={"new_contract": 123}),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.show_instance",
            Mock(return_value=running_instance),
        )
        destroy = Mock(return_value={"success": True})
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.destroy_instance", destroy)
        monkeypatch.setattr("vastai.cli.commands.machines.time.sleep", lambda *_: None)

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        endpoint = result["diagnostics"]["progress_endpoint"]
        assert result["failure_code"] == "progress_port_not_mapped"
        assert endpoint["container_port"] == "5000/tcp"
        assert endpoint["external_port"] is None
        assert endpoint["host_port"] is None
        assert endpoint["mapped_ports"] == ["22/tcp"]
        assert result["diagnostics"]["runtime_failure"]["progress_endpoint"] == endpoint
        assert destroy.call_count >= 1

    def test_loading_build_progress_with_liberror_package_is_not_startup_failure(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer()
        loading_instance = {
            "id": 123,
            "actual_status": "loading",
            "intended_status": "running",
            "status_msg": (
                "#7 4.226 Get:70 http://archive.ubuntu.com/ubuntu noble/main "
                "amd64 liberror-perl all 0.17029-2 [25.6 kB]"
            ),
        }
        running_instance = {
            "id": 123,
            "actual_status": "running",
            "intended_status": "running",
            "public_ipaddr": "127.0.0.1",
            "ports": {"22/tcp": [{"HostPort": "40022"}]},
            "status_msg": "",
        }
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            Mock(return_value={"new_contract": 123}),
        )
        show = Mock()
        show.side_effect = lambda *args, **kwargs: (
            loading_instance if show.call_count == 1 else running_instance
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.show_instance",
            show,
        )
        destroy = Mock(return_value={"success": True})
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.destroy_instance",
            destroy,
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.time.sleep",
            lambda *_: None,
        )

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        assert result["failure_code"] == "progress_port_not_mapped"
        assert result["failure_code"] != "instance_status_error"
        assert show.call_count >= 2
        assert destroy.call_count >= 1

    def test_running_state_ignores_stale_startup_error_text(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer()
        running_instance = {
            "id": 123,
            "actual_status": "running",
            "intended_status": "running",
            "public_ipaddr": "127.0.0.1",
            "ports": {"22/tcp": [{"HostPort": "40022"}]},
            "status_msg": "Error response from daemon: stale build status",
        }
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            Mock(return_value={"new_contract": 123}),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.show_instance",
            Mock(return_value=running_instance),
        )
        destroy = Mock(return_value={"success": True})
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.destroy_instance",
            destroy,
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.time.sleep",
            lambda *_: None,
        )

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        assert result["failure_code"] == "progress_port_not_mapped"
        assert result["failure_code"] != "docker_pull_failed"
        assert destroy.call_count >= 1

    def test_terminal_status_fails_even_when_status_text_is_normal_build_progress(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer()
        status_msg = (
            "#7 4.226 Get:70 http://archive.ubuntu.com/ubuntu noble/main "
            "amd64 liberror-perl all 0.17029-2 [25.6 kB]"
        )
        terminal_instance = {
            "id": 123,
            "actual_status": "error",
            "intended_status": "running",
            "status_msg": status_msg,
        }
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            Mock(return_value={"new_contract": 123}),
        )
        show = Mock(side_effect=[terminal_instance, terminal_instance, None])
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.show_instance",
            show,
        )
        destroy = Mock(return_value={"success": True})
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.destroy_instance",
            destroy,
        )

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        assert result["failure_code"] == "instance_status_error"
        assert result["failure"]["underlying_error"] == status_msg
        assert destroy.call_count == 1

    def test_paid_image_failure_marker_is_preserved_in_structured_result(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer()
        running_instance = {
            "id": 123,
            "actual_status": "running",
            "intended_status": "running",
            "public_ipaddr": "127.0.0.1",
            "ports": {"5000/tcp": [{"HostPort": "45000"}]},
            "status_msg": "",
        }
        marker = (
            "ERROR 2: Test All GPU ResNet18 failed. "
            "SELF_TEST_FAILURE[cuda_error_too_many_peers]: "
            "All-GPU ResNet18 failed on all 10 visible GPUs."
        )
        destroyed = set()

        def show_instance(client, id):
            if id in destroyed:
                return {"id": id, "actual_status": "destroyed", "intended_status": "destroyed"}
            return running_instance

        def destroy_instance(client, id):
            destroyed.add(id)
            return {"success": True}

        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            Mock(return_value={"new_contract": 123}),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.show_instance",
            show_instance,
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.destroy_instance",
            destroy_instance,
        )
        monkeypatch.setattr("vastai.cli.commands.machines.time.sleep", lambda *_: None)
        monkeypatch.setattr(
            "vastai.cli.commands.machines.requests.get",
            Mock(
                return_value=SimpleNamespace(
                    status_code=200,
                    text="\n".join(
                        (
                            "Starting tests...",
                            "Running system requirements test...",
                            "TESTED : System requirements test passed.",
                            "Running ResNet18 test on all GPUs...",
                            marker,
                        )
                    ),
                )
            ),
        )

        args = parse_argv(["self-test", "machine", "42", "--raw", "--no-support-bundle"])
        result = args.func(args)

        assert result["failure_code"] == "cuda_error_too_many_peers"
        assert result["stage"] == "resnet"
        assert result["reason"] == marker
        assert result["diagnostics"]["runtime_failure"]["underlying_error"] == marker
        assert destroyed == {123}

    def test_paid_image_failure_marker_is_printed_once(
        self, parse_argv, patch_get_client, monkeypatch, capsys
    ):
        offer = _self_test_offer()
        running_instance = {
            "id": 123,
            "actual_status": "running",
            "intended_status": "running",
            "public_ipaddr": "127.0.0.1",
            "ports": {"5000/tcp": [{"HostPort": "45000"}]},
            "status_msg": "",
        }
        marker = (
            "ERROR 2: Test All GPU ResNet18 failed. "
            "SELF_TEST_FAILURE[cuda_error_too_many_peers]: "
            "All-GPU ResNet18 failed on all 10 visible GPUs."
        )
        destroyed = set()

        def show_instance(client, id):
            if id in destroyed:
                return {"id": id, "actual_status": "destroyed", "intended_status": "destroyed"}
            return running_instance

        def destroy_instance(client, id):
            destroyed.add(id)
            return {"success": True}

        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            Mock(return_value={"new_contract": 123}),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.show_instance",
            show_instance,
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.destroy_instance",
            destroy_instance,
        )
        monkeypatch.setattr("vastai.cli.commands.machines.time.sleep", lambda *_: None)
        monkeypatch.setattr(
            "vastai.cli.commands.machines.requests.get",
            Mock(
                return_value=SimpleNamespace(
                    status_code=200,
                    text="\n".join(
                        (
                            "Starting tests...",
                            "Running system requirements test...",
                            "TESTED : System requirements test passed.",
                            "Running ResNet18 test on all GPUs...",
                            marker,
                        )
                    ),
                )
            ),
        )

        args = parse_argv(["self-test", "machine", "42", "--no-support-bundle"])
        with pytest.raises(SystemExit) as exc_info:
            args.func(args)

        captured = capsys.readouterr()
        assert exc_info.value.code == 1
        assert captured.out.count(marker) == 1
        assert "- code: cuda_error_too_many_peers" in captured.out
        assert "Test failed with error:" not in captured.out
        assert "Done with testing remote.py" not in captured.out
        assert "- underlying error:" not in captured.out
        assert destroyed == {123}

    def test_cuda_error_contained_marker_is_preserved_in_structured_result_and_cleans_up(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        destroyed, _create = _patch_cuda_error_contained_runtime(monkeypatch)

        args = parse_argv(["self-test", "machine", "42", "--raw", "--no-support-bundle"])
        result = args.func(args)

        diagnostic = result["diagnostics"]["runtime_failure"]
        assert result["success"] is False
        assert result["failure_code"] == "cuda_error_contained"
        assert result["stage"] == "resnet"
        assert result["reason"] == CUDA_ERROR_CONTAINED_MARKER
        assert result["failure"] == diagnostic
        assert diagnostic["error"] == CUDA_ERROR_CONTAINED_MARKER
        assert diagnostic["underlying_error"] == CUDA_ERROR_CONTAINED_MARKER
        assert "not CUDA out-of-memory or VRAM exhaustion" in diagnostic["summary"]
        assert "tenant VRAM" in diagnostic["remediation"]
        assert destroyed == {123}

    def test_cuda_error_contained_marker_prints_once_exits_failure_and_cleans_up(
        self, parse_argv, patch_get_client, monkeypatch, capsys
    ):
        destroyed, _create = _patch_cuda_error_contained_runtime(monkeypatch)

        args = parse_argv(["self-test", "machine", "42", "--no-support-bundle"])
        with pytest.raises(SystemExit) as exc_info:
            args.func(args)

        captured = capsys.readouterr()
        assert exc_info.value.code == 1
        assert captured.out.count(CUDA_ERROR_CONTAINED_MARKER) == 1
        assert "- code: cuda_error_contained" in captured.out
        assert "not CUDA out-of-memory or VRAM exhaustion" in captured.out
        assert "tenant VRAM" in captured.out
        assert "all-pairs P2P" in captured.out
        assert "Fabric Manager/NVLSM" in captured.out
        assert "Xid/ECC" in captured.out
        assert "- underlying error:" not in captured.out
        assert destroyed == {123}

    def test_progress_endpoint_never_reachable_records_endpoint_diagnostic(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer()
        running_instance = {
            "id": 123,
            "actual_status": "running",
            "intended_status": "running",
            "public_ipaddr": "127.0.0.1",
            "ports": {"5000/tcp": [{"HostPort": "45000"}], "22/tcp": [{"HostPort": "40022"}]},
            "status_msg": "",
        }
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            Mock(return_value={"new_contract": 123}),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.show_instance",
            Mock(return_value=running_instance),
        )
        destroy = Mock(return_value={"success": True})
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.destroy_instance", destroy)
        monkeypatch.setattr("vastai.cli.commands.machines.time.sleep", lambda *_: None)
        monkeypatch.setattr(
            "vastai.cli.commands.machines.requests.get",
            Mock(side_effect=requests.exceptions.ConnectTimeout("timed out for ?api_key=secret")),
        )

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        endpoint = result["diagnostics"]["progress_endpoint"]
        assert result["failure_code"] == "progress_endpoint_unreachable"
        assert endpoint["url"] == "https://127.0.0.1:45000/progress"
        assert endpoint["public_ip"] == "127.0.0.1"
        assert endpoint["external_port"] == "45000"
        assert endpoint["host_port"] == "45000"
        assert endpoint["attempt_count"] >= 6
        assert endpoint["first_connection_established"] is False
        assert endpoint["last_error_type"] == "ConnectTimeout"
        assert "api_key=secret" not in endpoint["last_error"]
        assert "api_key=REDACTED" in endpoint["last_error"]
        assert endpoint["mapped_ports"] == ["22/tcp", "5000/tcp"]
        assert result["diagnostics"]["runtime_failure"]["progress_endpoint"] == endpoint
        assert destroy.call_count >= 1

    def test_progress_endpoint_failure_prints_external_port(
        self, parse_argv, patch_get_client, monkeypatch, capsys
    ):
        offer = _self_test_offer()
        running_instance = {
            "id": 123,
            "actual_status": "running",
            "intended_status": "running",
            "public_ipaddr": "127.0.0.1",
            "ports": {"5000/tcp": [{"HostPort": "45000"}], "22/tcp": [{"HostPort": "40022"}]},
            "status_msg": "",
        }
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            Mock(return_value={"new_contract": 123}),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.show_instance",
            Mock(return_value=running_instance),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.destroy_instance",
            Mock(return_value={"success": True}),
        )
        monkeypatch.setattr("vastai.cli.commands.machines.time.sleep", lambda *_: None)
        monkeypatch.setattr(
            "vastai.cli.commands.machines.requests.get",
            Mock(side_effect=requests.exceptions.ConnectTimeout("timed out")),
        )

        args = parse_argv(["self-test", "machine", "42"])
        with pytest.raises(SystemExit) as exc_info:
            args.func(args)

        captured = capsys.readouterr()
        assert exc_info.value.code == 1
        assert "External port tested: 45000" in captured.out
        assert "- external port tested: 45000" in captured.out
        assert "- mapped container ports: 22/tcp, 5000/tcp" in captured.out

    def test_progress_endpoint_lost_after_success_records_different_failure(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer()
        running_instance = {
            "id": 123,
            "actual_status": "running",
            "intended_status": "running",
            "public_ipaddr": "127.0.0.1",
            "ports": {"5000/tcp": [{"HostPort": "45000"}]},
            "status_msg": "",
        }
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            Mock(return_value={"new_contract": 123}),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.show_instance",
            Mock(return_value=running_instance),
        )
        destroy = Mock(return_value={"success": True})
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.destroy_instance", destroy)
        monkeypatch.setattr("vastai.cli.commands.machines.time.sleep", lambda *_: None)
        get = Mock(
            side_effect=[
                SimpleNamespace(status_code=200, text="Starting tests..."),
                requests.exceptions.ConnectionError("connection refused"),
                requests.exceptions.ConnectionError("connection refused"),
                requests.exceptions.ConnectionError("connection refused"),
                requests.exceptions.ConnectionError("connection refused"),
                requests.exceptions.ConnectionError("connection refused"),
                requests.exceptions.ConnectionError("connection refused"),
            ]
        )
        monkeypatch.setattr("vastai.cli.commands.machines.requests.get", get)

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        endpoint = result["diagnostics"]["progress_endpoint"]
        assert result["failure_code"] == "progress_endpoint_lost"
        assert endpoint["first_connection_established"] is True
        assert endpoint["last_error_type"] == "ConnectionError"
        assert endpoint["attempt_count"] >= 7
        assert result["diagnostics"]["runtime_failure"]["progress_endpoint"] == endpoint
        assert destroy.call_count >= 1

    def test_progress_endpoint_http_non_200_records_status_code(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer()
        running_instance = {
            "id": 123,
            "actual_status": "running",
            "intended_status": "running",
            "public_ipaddr": "127.0.0.1",
            "ports": {"5000/tcp": [{"HostPort": "45000"}]},
            "status_msg": "",
        }
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            Mock(return_value={"new_contract": 123}),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.show_instance",
            Mock(return_value=running_instance),
        )
        destroy = Mock(return_value={"success": True})
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.destroy_instance", destroy)
        monkeypatch.setattr("vastai.cli.commands.machines.time.sleep", lambda *_: None)
        monkeypatch.setattr(
            "vastai.cli.commands.machines.requests.get",
            Mock(return_value=SimpleNamespace(status_code=500, text="server error")),
        )

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        endpoint = result["diagnostics"]["progress_endpoint"]
        assert result["failure_code"] == "progress_endpoint_unreachable"
        assert endpoint["last_status_code"] == 500
        assert endpoint["last_error_type"] == "HTTPStatus"
        assert endpoint["last_error"] == "HTTP 500 from progress endpoint"
        assert result["diagnostics"]["runtime_failure"]["progress_endpoint"] == endpoint
        assert destroy.call_count >= 1

    def test_progress_endpoint_empty_200_records_empty_timeout(
        self, parse_argv, patch_get_client, monkeypatch
    ):
        offer = _self_test_offer()
        running_instance = {
            "id": 123,
            "actual_status": "running",
            "intended_status": "running",
            "public_ipaddr": "127.0.0.1",
            "ports": {"5000/tcp": [{"HostPort": "45000"}]},
            "status_msg": "",
        }
        monkeypatch.setattr(
            "vastai.cli.commands.machines.offers_api.search_offers",
            Mock(return_value=[offer]),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.create_instance",
            Mock(return_value={"new_contract": 123}),
        )
        monkeypatch.setattr(
            "vastai.cli.commands.machines.instances_api.show_instance",
            Mock(return_value=running_instance),
        )
        destroy = Mock(return_value={"success": True})
        monkeypatch.setattr("vastai.cli.commands.machines.instances_api.destroy_instance", destroy)
        monkeypatch.setattr("vastai.cli.commands.machines.time.sleep", lambda *_: None)
        monkeypatch.setattr(
            "vastai.cli.commands.machines.requests.get",
            Mock(return_value=SimpleNamespace(status_code=200, text="")),
        )

        args = parse_argv(["self-test", "machine", "42", "--raw"])
        result = args.func(args)

        endpoint = result["diagnostics"]["progress_endpoint"]
        assert result["failure_code"] == "progress_empty_timeout"
        assert endpoint["first_connection_established"] is True
        assert endpoint["last_status_code"] == 200
        assert endpoint["last_error_type"] is None
        assert result["diagnostics"]["runtime_failure"]["progress_endpoint"] == endpoint
        assert destroy.call_count >= 1
