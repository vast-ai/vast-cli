"""Team CRUD operations, members, and roles."""
from typing import Optional

from vastai.api.client import VastClient


def create_team(client: VastClient, team_name: str, transfer_credit: float = 0) -> dict:
    """Create a new team.

    Args:
        client: VastClient instance.
        team_name: Name of the team to create.
        transfer_credit: Amount of personal credit to transfer to the new team.

    Returns:
        Response dict with team info.
    """
    json_data = {"team_name": team_name, "transfer_credit": transfer_credit}
    r = client.post("/team/", json_data=json_data)
    r.raise_for_status()
    return r.json()


def destroy_team(client: VastClient) -> dict:
    """Destroy the current team.

    Args:
        client: VastClient instance.

    Returns:
        Response dict.
    """
    r = client.delete("/team/")
    r.raise_for_status()
    return r.json()


def show_members(client: VastClient) -> dict:
    """Show members of the current team.

    Args:
        client: VastClient instance.

    Returns:
        Response dict with member info.
    """
    r = client.get("/team/members/")
    r.raise_for_status()
    return r.json()


def invite_member(client: VastClient, email: str, role: str) -> dict:
    """Invite a member to the current team.

    Args:
        client: VastClient instance.
        email: Email address of the member to invite.
        role: Role to assign to the invited member.

    Returns:
        Response dict.
    """
    r = client.post("/team/invite/", query_args={"email": email, "role": role})
    r.raise_for_status()
    return r.json()


def remove_member(client: VastClient, id: int) -> dict:
    """Remove a member from the current team.

    Args:
        client: VastClient instance.
        id: Member ID to remove.

    Returns:
        Response dict.
    """
    r = client.delete(f"/team/members/{id}/")
    r.raise_for_status()
    return r.json()


def set_member_spend_limit(client: VastClient, id: int, limit_usd: Optional[float],
                           limit_usd_per_day: float = 0.0) -> dict:
    """Set a team member's spend limit, or remove it.

    The limit is `limit_usd` plus `limit_usd_per_day` for each day from the one the limit was first set, and the
    member's spend counts from that day. Work that would carry the member past it is refused when it is created or
    started; nothing running is stopped. The team owner sets anyone's limit; a member whose role may set limits sets
    the limits of members who cannot. Call it with a team API key.

    Args:
        client: VastClient instance.
        id: User id of the member (see show_members, or find_member).
        limit_usd: Allowance in dollars; None removes the limit.
        limit_usd_per_day: Dollars a day the allowance grows by. Must be 0 when removing.

    Returns:
        Response dict with the member's limit, spend_usd and spend_since.
    """
    body = {"limit_usd": limit_usd}
    if limit_usd is not None:
        body["limit_usd_per_day"] = limit_usd_per_day
    r = client.put(f"/team/members/{id}/spend_limit/", json_data=body)
    r.raise_for_status()
    return r.json()


def find_member(members, who: str) -> dict:
    """The member in `members` (show_members' result) whose id, email or username is `who`.

    Raises:
        ValueError: when no member, or more than one, matches.
    """
    rows = members.get("members", []) if isinstance(members, dict) else members
    found = [m for m in rows if who in (str(m.get("id")), m.get("email"), m.get("username"))]
    if len(found) != 1:
        raise ValueError(f"{'no' if not found else 'more than one'} team member matches {who!r}")
    return found[0]


def create_team_role(client: VastClient, name: str, permissions: dict) -> dict:
    """Add a new role to the current team.

    Args:
        client: VastClient instance.
        name: Name of the role.
        permissions: Dict of permissions for the role.

    Returns:
        Response dict.
    """
    r = client.post("/team/roles/", json_data={"name": name, "permissions": permissions})
    r.raise_for_status()
    return r.json()


def show_team_role(client: VastClient, name: str) -> dict:
    """Show details of a specific team role.

    Args:
        client: VastClient instance.
        name: Name of the role.

    Returns:
        Role details dict.
    """
    r = client.get(f"/team/roles/{name}/")
    r.raise_for_status()
    return r.json()


def show_team_roles(client: VastClient) -> dict:
    """Show all roles for the current team.

    Args:
        client: VastClient instance.

    Returns:
        Response dict with roles info.
    """
    r = client.get("/team/roles-full/")
    r.raise_for_status()
    return r.json()


def update_team_role(client: VastClient, id: int, name: str = None,
                     permissions: dict = None) -> dict:
    """Update an existing team role.

    Args:
        client: VastClient instance.
        id: Role ID.
        name: New name for the role.
        permissions: Updated permissions dict.

    Returns:
        Response dict.
    """
    json_blob = {}
    if name is not None:
        json_blob["name"] = name
    if permissions is not None:
        json_blob["permissions"] = permissions
    r = client.put(f"/team/roles/{id}/", json_data=json_blob)
    r.raise_for_status()
    return r.json()


def remove_team_role(client: VastClient, name: str) -> dict:
    """Remove a role from the current team.

    Args:
        client: VastClient instance.
        name: Name of the role to remove.

    Returns:
        Response dict.
    """
    r = client.delete(f"/team/roles/{name}/")
    r.raise_for_status()
    return r.json()


def transfer_credit(client: VastClient, recipient: str, amount: float, sender: str = "me",
                    idempotency_key: str | None = None) -> dict:
    """Transfer credit to another account, or move it back from one of your sub-accounts.

    Args:
        client: VastClient instance.
        recipient: Recipient identifier (email or user ID). When `sender` names a sub-account, this must be you ("me").
        amount: Amount of credit to transfer.
        sender: "me" (the default), or the numeric ID of one of your own sub-accounts to move credit back from.
        idempotency_key: Optional key (1-128 characters of letters, digits, ".", "_", ":", "-"). A request repeated with
            the same key returns the first result instead of moving credit again; the same key with different
            arguments is refused with 409 idempotency_key_reused.

    Returns:
        Response dict.
    """
    json_blob = {
        "sender": sender,
        "recipient": recipient,
        "amount": amount,
    }
    if idempotency_key is not None:
        json_blob["idempotency_key"] = idempotency_key
    r = client.put("/commands/transfer_credit/", json_data=json_blob)
    r.raise_for_status()
    return r.json()
