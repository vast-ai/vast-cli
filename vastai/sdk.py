"""Main VastAI SDK class that wraps all api/ module functions."""

from __future__ import annotations

import warnings
from typing import Dict, List, Optional, Union

from vastai._base import _resolve_api_key, _APIKEY_SENTINEL
from vastai.api.client import VastClient
from vastai.api.query import (parse_order, parse_query, benchmarks_fields,
                              fix_date_fields, invoices_fields,
                              offers_mult, templates_fields,
                              vol_offers_fields)
from vastai.api import instances, offers, machines, teams, keys, endpoints, billing, storage, auth, deployments


def benchmarks_query(query):
    """Parse a benchmarks query string into the filter dict the API wants."""
    if isinstance(query, str):
        query = parse_query(query, {}, benchmarks_fields)
        return fix_date_fields(query, ["last_update"])
    return query


def volume_query(query):
    """Parse a volume query string; the api layer seeds the defaults."""
    if isinstance(query, str):
        return parse_query(query, {}, vol_offers_fields, {}, offers_mult)
    return query


def template_fields(*, runtype=None, use_ssh=None, jup_direct=None,
                     ssh_direct=None, use_jupyter_lab=None,
                     docker_login_repo=None, docker_login_user=None,
                     docker_login_pass=None, extra_filters=None,
                     readme_visible=None, private=None, **flags) -> dict:
    """Friendly template flags, with the raw api fields taking precedence.

    update_template forwarded **kwargs straight to the api layer, so the raw
    field names are what every working script uses today -- the friendly ones
    all raised TypeError. Both spellings have to keep working.
    """
    fields = offers.template_fields_from_flags(**flags)
    overrides = {
        "runtype": runtype, "use_ssh": use_ssh, "jup_direct": jup_direct,
        "ssh_direct": ssh_direct, "use_jupyter_lab": use_jupyter_lab,
        "docker_login_repo": docker_login_repo,
        "docker_login_user": docker_login_user,
        "docker_login_pass": docker_login_pass, "extra_filters": extra_filters,
        "readme_visible": readme_visible, "private": private,
    }
    fields.update({k: v for k, v in overrides.items() if v is not None})
    return fields


class VastAI:
    """High-level SDK for the Vast.ai platform.

    Wraps the low-level api/ modules behind a single object with one method
    per API operation.  Every method delegates to the corresponding module
    function, passing ``self.client`` (a :class:`VastClient`) along with any
    caller-supplied arguments.

    Args:
        api_key: Vast.ai API key.  When omitted, the key is resolved from
            ``VAST_API_KEY``, then ``$XDG_CONFIG_HOME/vastai/vast_api_key``
            (falling back to ``~/.config/vastai/vast_api_key``), then the
            legacy ``~/.vast_api_key``.
        server_url: Base URL of the Vast.ai API server.
        retry: Number of retries on transient HTTP errors.
        raw: If *True*, return raw JSON dicts instead of formatted output.
        explain: If *True*, print request details for debugging.
        quiet: If *True*, suppress informational output.
        curl: If *True*, print equivalent curl commands instead of executing.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        server_url: Optional[str] = None,
        retry: int = 3,
        raw: bool = False,
        explain: bool = False,
        quiet: bool = False,
        curl: bool = False,
    ):
        resolved_key = _resolve_api_key(_APIKEY_SENTINEL if api_key is None else api_key)
        self.client = VastClient(resolved_key, server_url, retry, explain, curl)
        self.raw = raw
        self.quiet = quiet

    # ------------------------------------------------------------------
    # Instance methods
    # ------------------------------------------------------------------

    def show_instances(self) -> list[dict]:
        """Return all of the authenticated user's instances as a flat list."""
        return instances.show_instances(self.client)

    def show_instances_v1(self, params: dict) -> dict:
        """Return instances using the paginated v1 API; for filtering, sorting, and manual pagination."""
        return instances.show_instances_v1(self.client, params)

    def show_instance_filters(self) -> list:
        """Return distinct filterable values for instances."""
        return instances.show_instance_filters(self.client)

    def show_instance(self, id: int) -> Optional[dict]:
        """Return details of a single instance."""
        return instances.show_instance(self.client, id)

    def create_instance(
        self, id: int, image: Optional[str] = None, disk: float = 10,
        env: Optional[Union[str, dict]] = None, price: Optional[float] = None,
        label: Optional[str] = None, extra: Optional[str] = None,
        onstart_cmd: Optional[str] = None, login: Optional[str] = None,
        python_utf8: bool = False, lang_utf8: bool = False,
        jupyter_lab: bool = False, jupyter_dir: Optional[str] = None,
        force: bool = False, cancel_unavail: bool = False,
        template_hash: Optional[str] = None, user: Optional[str] = None,
        runtype: Optional[str] = None, args: Optional[list] = None,
        volume_info: Optional[dict] = None,
        bid_price: Optional[float] = None, ssh: bool = False,
        jupyter: bool = False, direct: bool = False,
        create_volume: Optional[int] = None, link_volume: Optional[int] = None,
        volume_size: Optional[float] = None, mount_path: Optional[str] = None,
        volume_label: Optional[str] = None,
    ) -> dict:
        """Create a new instance from a contract offer ID.

        ``runtype`` is left out of the request when neither it nor the
        ssh/jupyter/direct flags are given, so the backend picks the default.
        """
        return instances.create_instance(
            self.client, id,
            image=image, disk=disk, env=env, price=price, bid_price=bid_price,
            label=label, extra=extra, onstart_cmd=onstart_cmd, login=login,
            python_utf8=python_utf8, lang_utf8=lang_utf8, jupyter_lab=jupyter_lab,
            jupyter_dir=jupyter_dir, force=force, cancel_unavail=cancel_unavail,
            template_hash=template_hash, user=user, runtype=runtype, ssh=ssh,
            jupyter=jupyter, direct=direct, args=args, volume_info=volume_info,
            create_volume=create_volume, link_volume=link_volume,
            volume_size=volume_size, mount_path=mount_path, volume_label=volume_label,
        )

    def destroy_instance(self, id: int) -> dict:
        """Destroy an instance."""
        return instances.destroy_instance(self.client, id)

    def start_instance(self, id: int) -> dict:
        """Start a stopped instance."""
        return instances.start_instance(self.client, id)

    def stop_instance(self, id: int) -> dict:
        """Stop a running instance."""
        return instances.stop_instance(self.client, id)

    def reboot_instance(self, id: int) -> dict:
        """Reboot an instance."""
        return instances.reboot_instance(self.client, id)

    def recycle_instance(self, id: int) -> dict:
        """Recycle an instance."""
        return instances.recycle_instance(self.client, id)

    def label_instance(self, id: int, label: str) -> dict:
        """Set a label on an instance."""
        return instances.label_instance(self.client, id, label)

    def prepay_instance(self, id: int, amount: float) -> dict:
        """Prepay for an instance."""
        return instances.prepay_instance(self.client, id, amount)

    def change_bid(self, id: int, price: Optional[float] = None) -> dict:
        """Change the bid price for an instance."""
        return instances.change_bid(self.client, id, price=price)

    def show_pending_price_increases(self) -> dict:
        """Return the pending-price-increase envelope for the authenticated user.

        See ``vastai.api.price_increase.list_pending`` for the response shape.
        """
        from vastai.api import price_increase
        return price_increase.list_pending(self.client)

    def accept_price_increase(self, instance_id: int) -> dict:
        """Accept the pending price increase on ``instance_id``.

        Resolves the instance's pending row via the pending-list endpoint
        and PUTs the per-row accept. The new prices and extended end date
        apply only after the contract's current ``end_date``.

        Raises ``LookupError`` when no pending row matches the instance id.
        """
        from vastai.api import price_increase
        match = price_increase.resolve_instance_to_pending(self.client, instance_id)
        return price_increase.accept(self.client, match["pending_price_increase_id"])

    def reject_price_increase(self, instance_id: int) -> dict:
        """Reject the pending price increase on ``instance_id``.

        Tombstones the matching pending row on the backend; no cutover
        follows. Raises ``LookupError`` when no pending row matches.
        """
        from vastai.api import price_increase
        match = price_increase.resolve_instance_to_pending(self.client, instance_id)
        return price_increase.reject(self.client, match["pending_price_increase_id"])

    def execute(self, id: int, command: str) -> dict:
        """Execute a command on an instance."""
        return instances.execute(self.client, id, command)

    def logs(
        self,
        instance_id: int,
        tail: Optional[str] = None,
        filter: Optional[str] = None,
        daemon_logs: bool = False,
    ) -> str:
        """Retrieve logs for an instance."""
        return instances.logs(self.client, instance_id, tail=tail, filter=filter, daemon_logs=daemon_logs)

    def ssh_url(self, id: int) -> str:
        """Get the SSH URL for an instance."""
        inst = instances.show_instance(self.client, id)
        if isinstance(inst, list):
            inst = inst[0] if inst else {}
        if not isinstance(inst, dict):
            return ""
        port = inst.get("ssh_port") or (inst.get("ports") or {}).get("22/tcp", [{}])[0].get("HostPort")
        ip = inst.get("ssh_host") or inst.get("public_ipaddr")
        return f"ssh://root@{ip}:{port}" if port and ip else ""

    def scp_url(self, id: int) -> str:
        """Get the SCP URL for an instance."""
        inst = instances.show_instance(self.client, id)
        if isinstance(inst, list):
            inst = inst[0] if inst else {}
        if not isinstance(inst, dict):
            return ""
        port = inst.get("ssh_port") or (inst.get("ports") or {}).get("22/tcp", [{}])[0].get("HostPort")
        ip = inst.get("ssh_host") or inst.get("public_ipaddr")
        return f"scp://root@{ip}:{port}" if port and ip else ""

    def take_snapshot(self, instance_id, **kwargs) -> dict:
        """Take a container snapshot and push to a registry."""
        return instances.take_snapshot(self.client, instance_id, **kwargs)

    # ------------------------------------------------------------------
    # Deployment methods
    # ------------------------------------------------------------------

    def show_deployments(self) -> list[dict]:
        """Return all deployments for the authenticated user."""
        return deployments.show_deployments(self.client)

    def show_deployment(self, id: int) -> dict:
        """Return details of a single deployment."""
        return deployments.show_deployment(self.client, id)

    def show_deployment_versions(self, id: int) -> list:
        """Return version history for a deployment."""
        return deployments.show_deployment_versions(self.client, id)

    def delete_deployment(self, id: int) -> dict:
        """Delete a deployment."""
        return deployments.delete_deployment(self.client, id)

    # ------------------------------------------------------------------
    # Offer / search methods
    # ------------------------------------------------------------------

    def search_offers(
        self,
        query=None,
        type: str = "on-demand",
        order: str = "score-",
        limit: Optional[int] = None,
        storage: float = 5.0,
        no_default: bool = False,
    ) -> list:
        """Search for GPU offers.

        Args:
            query: Query string (e.g. "num_gpus=1 gpu_name=RTX_4090") or pre-parsed dict.
            type: One of "on-demand", "reserved", or "bid".
            order: Comma-separated sort fields, e.g. "score-" or "dph_total".
            limit: Max results.
            storage: Allocated storage in GiB for pricing.
            no_default: Skip default filters (verified, rentable, etc.).
        """
        from vastai.api.query import parse_query, offers_fields, offers_alias, offers_mult
        from vastai.utils import preprocess_search_query, postprocess_search_results

        # Expand georegion/chunked directives before parsing.
        # Seed defaults before parsing so `field=any` correctly removes them,
        # matching CLI behavior. Pass no_default=True to the helper afterward
        # so it does not reapply the same defaults.
        georegion_active, chunked = False, False
        defaults_applied = False
        if isinstance(query, str):
            georegion_active, chunked, query = preprocess_search_query(query)
            base = {} if no_default else {
                "verified": {"eq": True}, "external": {"eq": False},
                "rentable": {"eq": True},
            }
            query = parse_query(query, base, offers_fields, offers_alias, offers_mult)
            defaults_applied = True

        # Parse order string into list
        order_list = parse_order(order)

        results = offers.search_offers(
            self.client, query=query, offer_type=type, order=order_list,
            limit=limit, storage=storage,
            no_default=(no_default or defaults_applied),
        )

        if isinstance(results, list):
            results = postprocess_search_results(results, georegion_active=georegion_active, chunked=chunked)

        return results

    def search_templates(self, query: Optional[Union[str, dict]] = None) -> list[dict]:
        """Search for templates.

        ``query`` takes the same string syntax as ``vastai search templates``
        (e.g. "name=pytorch"), or an already-parsed filter dict.
        """
        if isinstance(query, str):
            query = parse_query(query, {}, templates_fields)
            query = fix_date_fields(query, ["created_at", "recent_create_date"])
        return offers.search_templates(self.client, query=query)

    def search_benchmarks(self, query: Optional[Union[str, dict]] = None,
                          order: Optional[list] = None,
                          limit: Optional[int] = None,
                          after_token: Optional[str] = None,
                          all_pages: bool = False) -> list[dict]:
        """Search for benchmarks.

        Returns a single page (the backend caps it at 200 rows) so a broad query
        doesn't scan the whole table. Pass all_pages=True to follow pagination
        and get every matching row, or use search_benchmarks_v1() to page
        manually via next_token.
        """
        query = benchmarks_query(query)
        if all_pages:
            return offers.search_benchmarks(self.client, query=query, order=order,
                                            limit=limit, after_token=after_token)
        params = offers.benchmarks_query_args(query=query, order=order,
                                              limit=limit, after_token=after_token)
        data = offers.search_benchmarks_v1(self.client, params)
        return data.get("benchmarks") or []

    def search_benchmarks_v1(self, params: dict) -> dict:
        """Return benchmarks using the paginated API; for manual pagination."""
        return offers.search_benchmarks_v1(self.client, params)

    def search_volumes(
        self, query: Optional[Union[str, dict]] = None,
        order: Optional[Union[str, list]] = None, limit: Optional[int] = None,
        storage: float = 1.0, no_default: bool = False,
    ) -> list[dict]:
        """Search for volume offers.

        ``query`` takes the same string syntax as ``vastai search volumes``,
        or an already-parsed filter dict.
        """
        return offers.search_volumes(
            self.client, query=volume_query(query),
            order=parse_order(order), limit=limit, storage=storage,
            no_default=no_default,
        )

    def search_invoices(self, query: Optional[Union[str, dict]] = None) -> list[dict]:
        """Search for invoices.

        ``query`` takes the same string syntax as ``vastai search invoices``,
        or an already-parsed filter dict.
        """
        if isinstance(query, str):
            query = parse_query(query, {}, invoices_fields)
            query = fix_date_fields(query, ["when", "paid_on", "payment_expected"])
        return offers.search_invoices(self.client, query=query)

    def search_offers_new(
        self,
        query=None,
        type: str = "on-demand",
        order: str = "score-",
        limit: Optional[int] = None,
        storage: float = 5.0,
        no_default: bool = False,
    ) -> list:
        """Search for GPU offers using the new /search/asks/ endpoint.

        Args:
            query: Query string (e.g. "num_gpus=1 gpu_name=RTX_4090") or pre-parsed dict.
            type: One of "on-demand", "reserved", or "bid".
            order: Comma-separated sort fields, e.g. "score-" or "dph_total".
            limit: Max results.
            storage: Allocated storage in GiB for pricing.
            no_default: Skip default filters (verified, rentable, etc.).
        """
        from vastai.api.query import parse_query, offers_fields, offers_alias, offers_mult
        from vastai.utils import preprocess_search_query, postprocess_search_results

        georegion_active, chunked = False, False
        defaults_applied = False
        if isinstance(query, str):
            georegion_active, chunked, query = preprocess_search_query(query)
            base = {} if no_default else {
                "verified": {"eq": True}, "external": {"eq": False},
                "rentable": {"eq": True},
            }
            query = parse_query(query, base, offers_fields, offers_alias, offers_mult)
            defaults_applied = True

        order_list = parse_order(order)

        results = offers.search_offers_new(
            self.client, query=query, offer_type=type, order=order_list,
            limit=limit, storage=storage,
            no_default=(no_default or defaults_applied),
        )

        if isinstance(results, list):
            results = postprocess_search_results(results, georegion_active=georegion_active, chunked=chunked)

        return results

    def launch_instance(
        self, gpu_name: str, num_gpus: str, image: str,
        region: Optional[str] = None, disk: float = 10, order: str = "score-",
        limit: Optional[int] = None, env: Optional[Union[str, dict]] = None,
        label: Optional[str] = None, extra: Optional[str] = None,
        onstart_cmd: Optional[str] = None, login: Optional[str] = None,
        python_utf8: bool = False, lang_utf8: bool = False,
        jupyter_lab: bool = False, jupyter_dir: Optional[str] = None,
        cancel_unavail: bool = False, template_hash: Optional[str] = None,
        runtype: Optional[str] = None, args: Optional[list] = None,
        query: Optional[dict] = None,
        ssh: bool = False, jupyter: bool = False, direct: bool = False,
    ) -> dict:
        """Launch the top instance from search offers matching the given criteria."""
        return offers.launch_instance(
            self.client, gpu_name, num_gpus, image, region=region, disk=disk,
            order=order, limit=limit, env=env, label=label, extra=extra,
            onstart_cmd=onstart_cmd, login=login, python_utf8=python_utf8,
            lang_utf8=lang_utf8, jupyter_lab=jupyter_lab, jupyter_dir=jupyter_dir,
            cancel_unavail=cancel_unavail, template_hash=template_hash,
            runtype=runtype, ssh=ssh, jupyter=jupyter, direct=direct, args=args,
            query=query,
        )

    # ------------------------------------------------------------------
    # Machine methods
    # ------------------------------------------------------------------

    def show_machines(self) -> list[dict]:
        """Return all hosted machines."""
        return machines.show_machines(self.client)

    def show_machine(self, id: int) -> dict:
        """Return details of a single machine.

        The underlying ``GET /machines/{id}`` endpoint returns a one-element
        list; this wrapper unwraps it so callers get a single machine dict.
        Raises ``ValueError`` if the backend returns zero or multiple rows.
        """
        result = machines.show_machine(self.client, id)
        if not isinstance(result, list):
            return result
        if not result:
            raise ValueError(f"Machine {id} not found")
        if len(result) > 1:
            raise ValueError(f"Expected 1 machine for id={id}, got {len(result)}")
        return result[0]

    def show_machine_contracts(self, id: int) -> dict:
        """Return the active contracts on a hosted machine.

        Returns the full response envelope: ``contracts`` plus the
        ``truncated``/``omitted_*``/``*_degraded`` completeness flags.
        """
        return machines.show_machine_contracts(self.client, id)

    def show_maints(self, ids) -> list[dict]:
        """Show maintenance information for machines."""
        return machines.show_maints(self.client, ids)

    def list_machine(self, id: int, **kwargs) -> dict:
        """List a machine for rent with optional pricing parameters."""
        return machines.list_machine(self.client, id, **kwargs)

    def list_machines(self, ids, **kwargs) -> list[dict]:
        """List multiple machines for rent."""
        results = []
        for mid in ids:
            results.append(machines.list_machine(self.client, mid, **kwargs))
        return results

    def unlist_machine(self, id: int) -> dict:
        """Unlist a machine from being available."""
        return machines.unlist_machine(self.client, id)

    def set_defjob(self, id: int, **kwargs) -> dict:
        """Set the default job on a machine."""
        return machines.set_defjob(self.client, id, **kwargs)

    def remove_defjob(self, id: int) -> dict:
        """Remove the default job from a machine."""
        return machines.remove_defjob(self.client, id)

    def set_min_bid(self, id: int, price: Optional[float] = None) -> dict:
        """Set the minimum bid price for a machine."""
        return machines.set_min_bid(self.client, id, price=price)

    def set_machine_override(self, field: str, value, machine_ids: Optional[List[int]] = None,
                             host_id: Optional[int] = None, reason: Optional[str] = None) -> dict:
        """Pin a machine field (geolocation, inet_up, inet_down) to a manual value until cleared."""
        return machines.set_machine_override(self.client, field, value, machine_ids=machine_ids,
                                             host_id=host_id, reason=reason)

    def clear_machine_override(self, field: str, machine_ids: Optional[List[int]] = None,
                               host_id: Optional[int] = None, reason: Optional[str] = None) -> dict:
        """Remove a manual machine field value so automatic detection takes over again."""
        return machines.clear_machine_override(self.client, field, machine_ids=machine_ids,
                                               host_id=host_id, reason=reason)

    def schedule_maint(self, id: int, sdate, duration, category: str = "not provided") -> dict:
        """Schedule maintenance for a machine."""
        return machines.schedule_maint(self.client, id, sdate, duration, maintenance_category=category)

    def cancel_maint(self, id: int) -> dict:
        """Cancel scheduled maintenance for a machine."""
        return machines.cancel_maint(self.client, id)

    def cleanup_machine(self, id: int) -> dict:
        """Clean up a machine's configuration and resources."""
        return machines.cleanup_machine(self.client, id)

    def defrag_machines(self, ids) -> dict:
        """Defragment machines."""
        return machines.defrag_machines(self.client, ids)

    def delete_machine(self, id: int) -> dict:
        """Delete a machine if not being used by clients."""
        return machines.delete_machine(self.client, id)

    def reports(self, id: int) -> list[dict]:
        """Generate reports for a machine."""
        return machines.reports(self.client, id)

    # ------------------------------------------------------------------
    # Team methods
    # ------------------------------------------------------------------

    def create_team(self, team_name: str) -> dict:
        """Create a new team."""
        return teams.create_team(self.client, team_name)

    def destroy_team(self) -> dict:
        """Destroy the current team."""
        return teams.destroy_team(self.client)

    def show_members(self) -> list[dict]:
        """Show all team members."""
        return teams.show_members(self.client)

    def invite_member(self, email: str, role: str) -> dict:
        """Invite a new member to the team."""
        return teams.invite_member(self.client, email, role)

    def remove_member(self, id: int) -> dict:
        """Remove a member from the team."""
        return teams.remove_member(self.client, id)

    def show_team_roles(self) -> list[dict]:
        """Show all team roles."""
        return teams.show_team_roles(self.client)

    def show_team_role(self, name: str) -> dict:
        """Show details of a specific team role."""
        return teams.show_team_role(self.client, name)

    def create_team_role(self, name: str, permissions) -> dict:
        """Create a new team role."""
        return teams.create_team_role(self.client, name, permissions)

    def remove_team_role(self, name: str) -> dict:
        """Remove a team role."""
        return teams.remove_team_role(self.client, name)

    # ------------------------------------------------------------------
    # SSH / API key methods
    # ------------------------------------------------------------------

    def show_ssh_keys(self) -> list[dict]:
        """Show all SSH keys."""
        return keys.show_ssh_keys(self.client)

    def create_ssh_key(self, ssh_key: Optional[str] = None) -> dict:
        """Create a new SSH key."""
        return keys.create_ssh_key(self.client, ssh_key=ssh_key)

    def delete_ssh_key(self, id: int) -> dict:
        """Delete an SSH key."""
        return keys.delete_ssh_key(self.client, id)

    def attach_ssh(self, instance_id: int, ssh_key: str) -> dict:
        """Attach an SSH key to an instance."""
        return keys.attach_ssh(self.client, instance_id, ssh_key)

    def detach_ssh(self, instance_id: int, ssh_key_id: str) -> dict:
        """Detach an SSH key from an instance."""
        return keys.detach_ssh(self.client, instance_id, ssh_key_id)

    def show_api_keys(self) -> list[dict]:
        """Return all API keys associated with the account.

        The underlying ``GET /auth/apikeys/`` endpoint returns an envelope dict
        ``{"apikeys": [...]}``; this wrapper unwraps it so callers get a plain
        list of API key dicts.
        """
        result = keys.show_api_keys(self.client)
        if isinstance(result, dict) and "apikeys" in result:
            return result["apikeys"]
        return result

    def show_api_key(self, id: int) -> dict:
        """Show details of an API key."""
        return keys.show_api_key(self.client, id)

    def create_api_key(self, name, permissions, key_params=None) -> dict:
        """Create a new API key."""
        return keys.create_api_key(self.client, name, permissions, key_params=key_params)

    def delete_api_key(self, id: int) -> dict:
        """Delete an API key."""
        return keys.delete_api_key(self.client, id)

    def reset_api_key(self) -> dict:
        """Reset the API key."""
        return keys.reset_api_key(self.client)

    def update_ssh_key(self, id: int, ssh_key: str) -> dict:
        """Update an SSH key."""
        return keys.update_ssh_key(self.client, id, ssh_key)

    # ------------------------------------------------------------------
    # Endpoint methods
    # ------------------------------------------------------------------

    def show_endpoints(self) -> list[dict]:
        """Show all serverless endpoints."""
        return endpoints.show_endpoints(self.client)

    def create_endpoint(self, **kwargs) -> dict:
        """Create a new serverless endpoint."""
        return endpoints.create_endpoint(self.client, **kwargs)

    def delete_endpoint(self, id: int) -> dict:
        """Delete a serverless endpoint."""
        return endpoints.delete_endpoint(self.client, id)

    def get_endpt_logs(self, id: int, level: int = 1, tail: Optional[int] = None) -> dict:
        """Fetch logs for a serverless endpoint."""
        return endpoints.get_endpt_logs(self.client, id, level=level, tail=tail)

    def show_workergroups(self) -> list[dict]:
        """Show all worker groups."""
        return endpoints.show_workergroups(self.client)

    def create_workergroup(self, **kwargs) -> dict:
        """Create a new autoscale worker group."""
        return endpoints.create_workergroup(self.client, **kwargs)

    def delete_workergroup(self, id: int) -> dict:
        """Delete a worker group."""
        return endpoints.delete_workergroup(self.client, id)

    def get_wrkgrp_logs(self, id: int, level: int = 1, tail: Optional[int] = None) -> dict:
        """Fetch logs for a worker group."""
        return endpoints.get_wrkgrp_logs(self.client, id, level=level, tail=tail)

    def get_endpoint_workers(self, id: int):
        """List workers under a given endpoint, with live status and measured_perf."""
        return endpoints.get_endpoint_workers(self.client, id)

    # ------------------------------------------------------------------
    # Billing methods
    # ------------------------------------------------------------------

    def show_invoices(
        self, start_date: Optional[str] = None, end_date: Optional[str] = None,
        only_charges: bool = False, only_credits: bool = False,
    ) -> dict:
        """Show invoice details (deprecated; use show_invoices_v1).

        Returns dict with 'invoices' list and 'current' charges.
        """
        warnings.warn(
            "VastAI.show_invoices() is deprecated; use VastAI.show_invoices_v1(**params) for the paginated v1 API.",
            DeprecationWarning, stacklevel=2,
        )
        return billing.show_invoices(
            self.client, start_date=start_date, end_date=end_date,
            only_charges=only_charges, only_credits=only_credits,
        )

    def show_invoices_v1(self, **kwargs) -> dict:
        """Get billing history reports with advanced filtering and pagination."""
        return billing.show_invoices_v1(self.client, kwargs)

    def show_earnings(
        self, start_date: Optional[str] = None, end_date: Optional[str] = None,
        machine_id: Optional[int] = None,
    ) -> list[dict]:
        """Show earnings information."""
        return billing.show_earnings(
            self.client, start_date=start_date, end_date=end_date,
            machine_id=machine_id,
        )

    def show_deposit(self, id: int) -> dict:
        """Show deposit details."""
        return billing.show_deposit(self.client, id)

    def show_user(self) -> dict:
        """Show current user details."""
        return billing.show_user(self.client)

    def set_user(self, params) -> dict:
        """Set user parameters."""
        return billing.set_user(self.client, params)

    def show_subaccounts(self) -> list[dict]:
        """Show all subaccounts."""
        return billing.show_subaccounts(self.client)

    def create_subaccount(
        self,
        email: str,
        username: str,
        password: str,
        type: Optional[str] = None,
    ) -> dict:
        """Create a new subaccount."""
        host_only = type is not None and type.lower() == "host"
        return billing.create_subaccount(self.client, email, username, password, host_only=host_only)

    def show_ipaddrs(self) -> list[dict]:
        """Show IP addresses."""
        return billing.show_ipaddrs(self.client)

    def fetch_contracts(self, label: Optional[str] = None, contract_ids: Optional[list] = None) -> list:
        """Fetch contracts, optionally filtered by label."""
        return billing.fetch_contracts(self.client, label=label, contract_ids=contract_ids)

    # ------------------------------------------------------------------
    # Storage methods
    # ------------------------------------------------------------------

    def copy(self, src: str, dst: str) -> dict:
        """Copy files between instances, volumes, cloud services, and local.

        Supported location formats:

        - ``[instance_id:]path``        legacy format, still supported
        - ``C.instance_id:path``        container copy format
        - ``cloud_service:path``        cloud service format
        - ``cloud_service.id:path``     cloud service with ID
        - ``local:path``                explicit local path
        - ``V.volume_id:path``          volume copy

        Volume copy is currently only supported for copying to other volumes,
        instances, or cloud services, not local.

        Do not copy to /root or / as a destination directory, as this can mess
        up the permissions on the instance ssh folder, breaking future copy
        operations (they use ssh authentication). See
        https://vast.ai/docs/gpu-instances/data-movement#constraints for more
        information about constraints.

        Args:
            src: Source in vast URL format, e.g. "instance_id:/path" or just "/local/path".
            dst: Destination in vast URL format.

        Returns:
            dict: Start response, including cp_id when supplied by the server.

        Examples:
            vast.copy("6003036:/workspace/", "6003038:/workspace/")
            vast.copy("C.11824:/data/test", "local:data/test")
            vast.copy("local:data/test", "C.11824:/data/test")
            vast.copy("drive:/folder/file.txt", "C.6003036:/workspace/")
            vast.copy("s3.101:/data/", "C.6003036:/workspace/")
            vast.copy("V.1234:/file", "C.5678:/workspace/")
            vast.copy("V.1234:/file", "s3.101:/workspace/")
        """
        from vastai.utils import parse_vast_url
        src_id, src_path = parse_vast_url(src)
        dst_id, dst_path = parse_vast_url(dst)
        return storage.copy(self.client, src_id, dst_id, src_path, dst_path)

    def cancel_copy(self, dst_id) -> dict:
        """Cancel by copy ID (cp_...) or legacy instance ID; return cp_id and state when supplied."""
        return storage.cancel_copy(self.client, dst_id)

    def cancel_sync(self, dst_id) -> dict:
        """Cancel a file sync operation."""
        return storage.cancel_sync(self.client, dst_id)

    def cloud_copy(
        self, src: str, dst: str = "/workspace", instance: Optional[str] = None,
        connection: Optional[str] = None, transfer: str = "Instance to Cloud",
        dry_run: bool = False, size_only: bool = False,
        ignore_existing: bool = False, update: bool = False,
        delete_excluded: bool = False, flags: Optional[list] = None,
    ) -> dict:
        """Copy files between cloud and instance.

        Scheduling (the CLI's --schedule/--day/--hour) is not available here;
        it posts to a different endpoint than this one.
        """
        if flags is None:
            flags = storage.rclone_flags(
                dry_run=dry_run, size_only=size_only,
                ignore_existing=ignore_existing, update=update,
                delete_excluded=delete_excluded,
            )
        return storage.cloud_copy(
            self.client, src=src, dst=dst, instance=instance,
            connection=connection, transfer=transfer, flags=flags,
        )

    def clone_volume(self, source: int, dest: int, **kwargs) -> dict:
        """Clone an existing volume."""
        return storage.clone_volume(self.client, source, dest, **kwargs)

    def show_volumes(self, type: str = "all") -> list[dict]:
        """Show stats on owned volumes."""
        return storage.show_volumes(self.client, type=type)

    def show_instance_backups(self, contract_id: Optional[int] = None) -> list[dict]:
        """List the backups Vast has taken of your instances and volumes."""
        return storage.show_instance_backups(self.client, contract_id=contract_id)

    def instance_backup_files(self, contract_id: int) -> dict:
        """Objects stored for one backup, plus a short-lived token to fetch them."""
        return storage.instance_backup_files(self.client, contract_id)

    def create_volume(self, id: int, size: float = 15, name: Optional[str] = None) -> dict:
        """Create a new volume from an offer ID."""
        return storage.create_volume(self.client, id, size=size, name=name)

    def delete_volume(self, id: int) -> dict:
        """Delete a volume."""
        return storage.delete_volume(self.client, id)

    def list_volume(self, id: int, **kwargs) -> dict:
        """List disk space for rent as a volume."""
        return storage.list_volume(self.client, id, **kwargs)

    def unlist_volume(self, id: int) -> dict:
        """Unlist a volume offer."""
        return storage.unlist_volume(self.client, id)

    def show_connections(self) -> list[dict]:
        """Show all connections."""
        return storage.show_connections(self.client)

    # ------------------------------------------------------------------
    # Auth / account methods
    # ------------------------------------------------------------------

    def set_api_key(self, api_key: str) -> None:
        """Update the API key used by this client."""
        self.client.api_key = api_key

    def show_audit_logs(self) -> list[dict]:
        """Display account audit logs."""
        return auth.show_audit_logs(self.client)

    def show_env_vars(self, show_values: bool = False) -> dict:
        """Show user environment variables.

        Args:
            show_values: If True, return actual values. If False, mask them.
        """
        secrets = auth.show_env_vars(self.client)
        if not show_values and isinstance(secrets, dict):
            return {k: "****" for k in secrets}
        return secrets

    def create_env_var(self, name: str, value: str) -> dict:
        """Create a new user environment variable."""
        return auth.create_env_var(self.client, name, value)

    def delete_env_var(self, name: str) -> dict:
        """Delete a user environment variable."""
        return auth.delete_env_var(self.client, name)

    def show_scheduled_jobs(self) -> list[dict]:
        """Show scheduled jobs for the account."""
        return auth.show_scheduled_jobs(self.client)

    def create_scheduled_job(self, start_time, end_time, api_endpoint, request_method,
                             request_body, frequency, instance_id, **kwargs) -> dict:
        """Create a new scheduled job."""
        return auth.create_scheduled_job(
            self.client, start_time, end_time, api_endpoint, request_method,
            request_body, frequency, instance_id, **kwargs,
        )

    def update_scheduled_job(self, id: int, request_body, **kwargs) -> dict:
        """Update an existing scheduled job."""
        return auth.update_scheduled_job(self.client, id, request_body, **kwargs)

    def delete_scheduled_job(self, id: int) -> dict:
        """Delete a scheduled job."""
        return auth.delete_scheduled_job(self.client, id)

    def create_template(
        self, name: Optional[str] = None, image: Optional[str] = None,
        image_tag: Optional[str] = None, href: Optional[str] = None,
        repo: Optional[str] = None, login: Optional[str] = None,
        env: Optional[str] = None, ssh: bool = False, jupyter: bool = False,
        direct: bool = False, jupyter_dir: Optional[str] = None,
        jupyter_lab: bool = False, onstart_cmd: Optional[str] = None,
        search_params: Optional[str] = None, no_default: bool = False,
        disk_space: Optional[float] = None, readme: Optional[str] = None,
        hide_readme: bool = False, desc: Optional[str] = None,
        public: bool = False,
        runtype: Optional[str] = None, use_ssh: Optional[bool] = None,
        jup_direct: Optional[bool] = None, ssh_direct: Optional[bool] = None,
        use_jupyter_lab: Optional[bool] = None,
        docker_login_repo: Optional[str] = None,
        extra_filters: Optional[dict] = None,
        readme_visible: Optional[bool] = None, private: Optional[bool] = None,
        docker_login_user: Optional[str] = None,
        docker_login_pass: Optional[str] = None,
    ) -> dict:
        """Create a new template.

        ``search_params`` is parsed into the template's offer filters, the same
        way ``vastai create template --search_params`` does it.

        Args:
            name: Template name. The server requires it; a call without one fails.
            login: Registry credentials as `-u USER -p PASSWORD [REGISTRY]`. REGISTRY
                defaults to docker.io. A login that cannot be parsed raises ValueError.
            no_default: Drop the default offer filters. Unlike the CLI, this method adds
                no filters unless `search_params` is given, so it only has an effect
                alongside it.
            runtype: API field, one of jupyter, ssh or args. Overrides `ssh` and `jupyter`.
            use_ssh: API field, whether the instance gets SSH.
            jup_direct: API field, whether Jupyter uses a direct connection.
            ssh_direct: API field, whether SSH uses a direct connection.
            use_jupyter_lab: API field, launch JupyterLab rather than Jupyter Notebook.
            docker_login_repo: API field, the registry the credential belongs to.
            docker_login_user: API field, the registry username. Set it together with
                docker_login_pass, or pass `login` instead of all three.
            docker_login_pass: API field, the registry password or token.
            extra_filters: API field, offer filters as a dict. Overrides `search_params`.
            readme_visible: API field, whether the readme is shown. Inverse of `hide_readme`.
            private: API field, whether the template is private. Inverse of `public`.

        Returns:
            The API response: `success`, `msg`, and the created template under `template`.
        """
        return offers.create_template(
            self.client,
            name=name, image=image, image_tag=image_tag, href=href,
            repo=repo, env=env, onstart_cmd=onstart_cmd, jupyter_dir=jupyter_dir,
            disk_space=disk_space, readme=readme, desc=desc,
            **template_fields(
                ssh=ssh, jupyter=jupyter, direct=direct, jupyter_lab=jupyter_lab,
                login=login, hide_readme=hide_readme, public=public,
                search_params=search_params, no_default=no_default,
                runtype=runtype, use_ssh=use_ssh, jup_direct=jup_direct,
                ssh_direct=ssh_direct, use_jupyter_lab=use_jupyter_lab,
                docker_login_repo=docker_login_repo,
                docker_login_user=docker_login_user,
                docker_login_pass=docker_login_pass, extra_filters=extra_filters,
                readme_visible=readme_visible, private=private,
            ),
        )

    def delete_template(self, template_id: Optional[int] = None, hash_id: Optional[str] = None) -> dict:
        """Delete a template by ID or hash."""
        return offers.delete_template(self.client, template_id=template_id, hash_id=hash_id)

    def update_template(
        self, hash_id: str, name: Optional[str] = None, image: Optional[str] = None,
        image_tag: Optional[str] = None, href: Optional[str] = None,
        repo: Optional[str] = None, login: Optional[str] = None,
        env: Optional[str] = None, ssh: bool = False, jupyter: bool = False,
        direct: bool = False, jupyter_dir: Optional[str] = None,
        jupyter_lab: bool = False, onstart_cmd: Optional[str] = None,
        search_params: Optional[str] = None, no_default: bool = False,
        disk_space: Optional[float] = None, readme: Optional[str] = None,
        hide_readme: bool = False, desc: Optional[str] = None,
        public: bool = False,
        runtype: Optional[str] = None, use_ssh: Optional[bool] = None,
        jup_direct: Optional[bool] = None, ssh_direct: Optional[bool] = None,
        use_jupyter_lab: Optional[bool] = None,
        docker_login_repo: Optional[str] = None,
        extra_filters: Optional[dict] = None,
        readme_visible: Optional[bool] = None, private: Optional[bool] = None,
        docker_login_user: Optional[str] = None,
        docker_login_pass: Optional[str] = None,
    ) -> dict:
        """Update an existing template by creating a new version of it with a new hash_id.

        The new version is built from this call alone, so a field left out is empty on it
        rather than carried over. Send the whole template, not only what changed.

        Args:
            name: Template name. The server requires it; a call without one fails.
            login: Registry credentials as `-u USER -p PASSWORD [REGISTRY]`. REGISTRY
                defaults to docker.io. A login that cannot be parsed raises ValueError.
            no_default: Drop the default offer filters. Unlike the CLI, this method adds
                no filters unless `search_params` is given, so it only has an effect
                alongside it.
            runtype: API field, one of jupyter, ssh or args. Overrides `ssh` and `jupyter`.
            use_ssh: API field, whether the instance gets SSH.
            jup_direct: API field, whether Jupyter uses a direct connection.
            ssh_direct: API field, whether SSH uses a direct connection.
            use_jupyter_lab: API field, launch JupyterLab rather than Jupyter Notebook.
            docker_login_repo: API field, the registry the credential belongs to.
            docker_login_user: API field, the registry username. Set it together with
                docker_login_pass, or pass `login` instead of all three.
            docker_login_pass: API field, the registry password or token.
            extra_filters: API field, offer filters as a dict. Overrides `search_params`.
            readme_visible: API field, whether the readme is shown. Inverse of `hide_readme`.
            private: API field, whether the template is private. Inverse of `public`.

        Returns:
            The API response, with the new version under `template`, carrying its new hash_id.

        Raises:
            ValueError: No template with this hash_id is visible to the caller.
        """
        return offers.update_template(
            self.client, hash_id=hash_id,
            name=name, image=image, image_tag=image_tag, href=href,
            repo=repo, env=env, onstart_cmd=onstart_cmd, jupyter_dir=jupyter_dir,
            disk_space=disk_space, readme=readme, desc=desc,
            **template_fields(
                ssh=ssh, jupyter=jupyter, direct=direct, jupyter_lab=jupyter_lab,
                login=login, hide_readme=hide_readme, public=public,
                search_params=search_params, no_default=no_default,
                runtype=runtype, use_ssh=use_ssh, jup_direct=jup_direct,
                ssh_direct=ssh_direct, use_jupyter_lab=use_jupyter_lab,
                docker_login_repo=docker_login_repo,
                docker_login_user=docker_login_user,
                docker_login_pass=docker_login_pass, extra_filters=extra_filters,
                readme_visible=readme_visible, private=private,
            ),
        )

    # ------------------------------------------------------------------
    # Batch instance methods
    # ------------------------------------------------------------------

    def create_instances(
        self, ids: List[int], image: Optional[str] = None, disk: float = 10,
        env: Optional[Union[str, dict]] = None, price: Optional[float] = None,
        label: Optional[str] = None, extra: Optional[str] = None,
        onstart_cmd: Optional[str] = None, login: Optional[str] = None,
        python_utf8: bool = False, lang_utf8: bool = False,
        jupyter_lab: bool = False, jupyter_dir: Optional[str] = None,
        force: bool = False, cancel_unavail: bool = False,
        template_hash: Optional[str] = None, user: Optional[str] = None,
        runtype: Optional[str] = None, args: Optional[list] = None,
        volume_info: Optional[dict] = None,
        bid_price: Optional[float] = None, ssh: bool = False,
        jupyter: bool = False, direct: bool = False,
        create_volume: Optional[int] = None, link_volume: Optional[int] = None,
        volume_size: Optional[float] = None, mount_path: Optional[str] = None,
        volume_label: Optional[str] = None,
    ) -> dict:
        """Create multiple instances from a list of offer IDs."""
        return instances.create_instance(
            self.client, ids,
            image=image, disk=disk, env=env, price=price, bid_price=bid_price,
            label=label, extra=extra, onstart_cmd=onstart_cmd, login=login,
            python_utf8=python_utf8, lang_utf8=lang_utf8, jupyter_lab=jupyter_lab,
            jupyter_dir=jupyter_dir, force=force, cancel_unavail=cancel_unavail,
            template_hash=template_hash, user=user, runtype=runtype, ssh=ssh,
            jupyter=jupyter, direct=direct, args=args, volume_info=volume_info,
            create_volume=create_volume, link_volume=link_volume,
            volume_size=volume_size, mount_path=mount_path, volume_label=volume_label,
        )

    def destroy_instances(self, ids: List[int]) -> dict:
        """Destroy multiple instances."""
        return instances.destroy_instance(self.client, id=ids)

    def start_instances(self, ids: List[int]) -> dict:
        """Start multiple instances."""
        return instances.start_instance(self.client, id=ids)

    def stop_instances(self, ids: List[int]) -> dict:
        """Stop multiple instances."""
        return instances.stop_instance(self.client, id=ids)

    # ------------------------------------------------------------------
    # Update methods
    # ------------------------------------------------------------------

    def update_endpoint(self, id: int, **kwargs) -> dict:
        """Update an existing endpoint."""
        return endpoints.update_endpoint(self.client, id=id, **kwargs)

    def update_env_var(self, name: str, value: str) -> dict:
        """Update an existing user environment variable."""
        return auth.update_env_var(self.client, name, value)

    def update_instance(self, id: int, **kwargs) -> dict:
        """Update/recreate an instance from a new/updated template."""
        return instances.update_instance(self.client, id=id, **kwargs)

    def update_workergroup(self, id: int, **kwargs) -> dict:
        """Update an existing autoscale worker group."""
        return endpoints.update_workergroup(self.client, id=id, **kwargs)

    def update_workers(self, id: int, cancel: bool = False) -> dict:
        """Trigger a rolling update of all workers in a workergroup, or cancel an in-progress update."""
        return endpoints.update_workers(self.client, id=id, cancel=cancel)

    def update_team_role(self, id: int, **kwargs) -> dict:
        """Update an existing team role."""
        return teams.update_team_role(self.client, id=id, **kwargs)

    # ------------------------------------------------------------------
    # TFA (Two-Factor Authentication) methods
    # ------------------------------------------------------------------

    def tfa_activate(self, **kwargs) -> dict:
        """Activate a new 2FA method by verifying the code."""
        return auth.tfa_activate(self.client, **kwargs)

    def tfa_delete(self, **kwargs) -> dict:
        """Remove a 2FA method from your account."""
        return auth.tfa_delete(self.client, **kwargs)

    def tfa_login(self, **kwargs) -> dict:
        """Complete 2FA login by verifying code."""
        return auth.tfa_login(self.client, **kwargs)

    def tfa_regen_codes(self, **kwargs) -> dict:
        """Regenerate backup codes for 2FA."""
        return auth.tfa_regen_codes(self.client, **kwargs)

    def tfa_resend_sms(self, **kwargs) -> dict:
        """Resend SMS 2FA code."""
        return auth.tfa_resend_sms(self.client, **kwargs)

    def tfa_send_sms(self, **kwargs) -> dict:
        """Request a 2FA SMS verification code."""
        return auth.tfa_send_sms(self.client, **kwargs)

    def tfa_status(self) -> dict:
        """Show the current 2FA status and configured methods."""
        return auth.tfa_status(self.client)

    def tfa_totp_setup(self) -> dict:
        """Generate TOTP secret and QR code for Authenticator app setup."""
        return auth.tfa_totp_setup(self.client)

    def tfa_update(self, **kwargs) -> dict:
        """Update a 2FA method's settings."""
        return auth.tfa_update(self.client, **kwargs)

    # ------------------------------------------------------------------
    # Additional billing methods
    # ------------------------------------------------------------------

    def generate_pdf_invoices(self, **kwargs):
        """Generate PDF invoices based on filters."""
        raise NotImplementedError("generate_pdf_invoices is not yet implemented")

    def transfer_credit(self, recipient: str, amount: float, sender: str = "me",
                        idempotency_key: str | None = None) -> dict:
        """Transfer credit to another account, or move it back from one of your sub-accounts (`sender`, its ID).
        Pass `idempotency_key` to make a retried transfer move credit only once."""
        return teams.transfer_credit(self.client, recipient=recipient, amount=amount, sender=sender,
                                     idempotency_key=idempotency_key)

    # ------------------------------------------------------------------
    # Additional methods
    # ------------------------------------------------------------------

    def list_volumes(self, ids, **kwargs) -> dict:
        """List disk space for rent as volumes on multiple machines."""
        return storage.list_volumes(self.client, ids=ids, **kwargs)

    def self_test_machine(self, machine_id, **kwargs):
        """Perform a self-test on the specified machine."""
        raise NotImplementedError("self_test_machine requires CLI")

    # ------------------------------------------------------------------
    # Backward-compatible aliases
    # ------------------------------------------------------------------

    invite_team_member = invite_member
    remove_team_member = remove_member
    show_team_members = show_members
