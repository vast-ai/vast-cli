"""CLI commands for managing teams."""

import json
from datetime import datetime, timezone

from vastai.cli.parser import argument
from vastai.cli.display import deindent, display_table, team_member_fields
from vastai.api import teams as teams_api


from vastai.cli.utils import get_parser as _get_parser, get_client  # noqa: F401


parser = _get_parser()


# ---------------------------------------------------------------------------
# create / destroy team
# ---------------------------------------------------------------------------

@parser.command(
    argument("--team-name", help="name of the team", type=str),
    argument("--transfer-credit", help="amount of personal credit to transfer to the new team", type=float, default=0),
    usage="vastai create-team --team-name TEAM_NAME [--transfer-credit AMOUNT]",
    help="Create a new team",
    epilog=deindent("""
         Creates a new team under your account.

        Unlike legacy teams, this command does NOT convert your personal account into a team.
        Each team is created as a separate account, and you can be a member of multiple teams.

        When you create a team:
          - You become the team owner.
          - The team starts as an independent account with its own billing, credits, and resources.
          - Default roles (owner, manager, member) are automatically created.
          - You can invite others, assign roles, and manage resources within the team.

        Optional:
          You can transfer a portion of your existing personal credits to the team by using
          the `--transfer-credit` flag. Example:
              vastai create-team --team-name myteam --transfer-credit 25

        Notes:
          - You cannot create a team from within another team account.
          - Your API key keeps acting on your personal account. To work in the team,
            switch to it in the console and create an API key there.

        For more details, see:
        https://vast.ai/docs/teams-quickstart
    """),
)
def create__team(args):
    """Create a new team."""
    client = get_client(args)
    result = teams_api.create_team(client, team_name=args.team_name, transfer_credit=args.transfer_credit)
    print(result)


@parser.command(
    usage="vastai destroy team",
    help="Destroy your team",
)
def destroy__team(args):
    """Destroy your team."""
    client = get_client(args)
    result = teams_api.destroy_team(client)
    print(result)


# ---------------------------------------------------------------------------
# team roles
# ---------------------------------------------------------------------------

@parser.command(
    argument("--name", help="name of the role", type=str),
    argument("--permissions", help="file path for json encoded permissions, look in the docs for more information", type=str),
    usage="vastai create team-role --name NAME --permissions PERMISSIONS",
    help="Add a new role to your team",
    epilog=deindent("""
        Creating a new team role involves understanding how permissions must be sent via json format.
        You can find more information about permissions here: https://vast.ai/docs/cli/roles-and-permissions
    """)
)
def create__team_role(args):
    """Create a new team role."""
    from vastai.cli.util import load_permissions_from_file
    client = get_client(args)
    permissions = load_permissions_from_file(args.permissions)
    result = teams_api.create_team_role(client, name=args.name, permissions=permissions)
    print(result)


@parser.command(
    argument("NAME", help="name of the role", type=str),
    usage="vastai show team-role NAME",
    help="Show your team role",
)
def show__team_role(args):
    """Show a specific team role."""
    client = get_client(args)
    result = teams_api.show_team_role(client, name=args.NAME)
    print(json.dumps(result, indent=1, sort_keys=True))


@parser.command(
    usage="vastai show team-roles",
    help="Show roles for a team",
)
def show__team_roles(args):
    """Show all team roles."""
    client = get_client(args)
    result = teams_api.show_team_roles(client)
    if args.raw:
        return result
    else:
        print(result)


@parser.command(
    argument("id", help="id of the role", type=int),
    argument("--name", help="name of the role", type=str),
    argument("--permissions", help="file path for json encoded permissions, look in the docs for more information", type=str),
    usage="vastai update team-role ID --name NAME --permissions PERMISSIONS",
    help="Update an existing team role",
)
def update__team_role(args):
    """Update an existing team role."""
    from vastai.cli.util import load_permissions_from_file
    client = get_client(args)
    permissions = load_permissions_from_file(args.permissions)
    result = teams_api.update_team_role(client, id=args.id, name=args.name, permissions=permissions)
    if args.raw:
        return result
    else:
        print(json.dumps(result, indent=1))


@parser.command(
    argument("NAME", help="name of the role", type=str),
    usage="vastai remove team-role NAME",
    help="Remove a role from your team",
)
def remove__team_role(args):
    """Remove a team role."""
    client = get_client(args)
    result = teams_api.remove_team_role(client, name=args.NAME)
    print(result)


# ---------------------------------------------------------------------------
# team members
# ---------------------------------------------------------------------------

@parser.command(
    argument("--email", help="email of user to be invited", type=str),
    argument("--role", help="role of user to be invited", type=str),
    usage="vastai invite member --email EMAIL --role ROLE",
    help="Invite a team member",
)
def invite__member(args):
    """Invite a team member."""
    client = get_client(args)
    result = teams_api.invite_member(client, email=args.email, role=args.role)
    if result:
        print(f"successfully invited {args.email} to your current team")


@parser.command(
    usage="vastai show members",
    help="Show your team members",
    epilog=deindent("""
        Lists the members of your current team (call it with a team API key): user id, email and roles.

        The team owner, and members whose role may set spend limits, also see each member's spend limit:
          Limit $       the allowance, from the day the limit was first set
          Per Day $     dollars a day the allowance grows by
          Spent $       what the member has spent on the team since then
          Since (UTC)   the first day counted
        A member without a limit shows "-" in those columns.
    """),
)
def show__members(args):
    """Show team members."""
    client = get_client(args)
    result = teams_api.show_members(client)
    if args.raw:
        return result
    display_table(result.get("members", []) if isinstance(result, dict) else result, team_member_fields)


@parser.command(
    argument("member", help="user id, email or username of the team member", type=str),
    argument("--limit", help="spend allowance in dollars", type=float),
    argument("--per-day", help="dollars a day the allowance grows by, from the day the limit is first set", type=float, default=0.0),
    argument("--remove", help="remove the member's limit", action="store_true"),
    usage="vastai set member-spend-limit MEMBER (--limit USD [--per-day USD] | --remove)",
    help="Set or remove a team member's spend limit",
    epilog=deindent("""
        Caps what a member of your current team can spend from the team's balance. Call it with a team API key.

        The limit is --limit dollars plus --per-day dollars for each day from the day the limit is first set, and the
        member's spend counts from that day. Creating or starting work that would carry the member past it is refused;
        nothing already running is stopped. Setting a new limit replaces the old one; the counting day stays.

        The team owner sets anyone's limit. A member whose role may set limits sets the limits of members who
        cannot; only the owner changes the owner's limit or that of a member who sets limits.

        MEMBER is the user id, email or username shown by `vastai show members`.

        Examples:
            vastai set member-spend-limit alice@example.com --limit 500
            vastai set member-spend-limit 12345 --limit 100 --per-day 20
            vastai set member-spend-limit alice@example.com --remove
    """),
)
def set__member_spend_limit(args):
    """Set or remove a team member's spend limit."""
    if args.remove == (args.limit is not None):
        print("Error: give either --limit or --remove")
        return
    if args.remove and args.per_day:
        print("Error: --per-day needs --limit")
        return
    client = get_client(args)
    try:
        member = teams_api.find_member(teams_api.show_members(client), args.member)
    except ValueError as e:
        print(f"Error: {e}; see `vastai show members`")
        return
    result = teams_api.set_member_spend_limit(client, member["id"], None if args.remove else args.limit, args.per_day)
    if args.raw:
        return result
    who = member.get("email") or member["id"]
    if result.get("spend_limit_usd") is None:
        print(f"Removed the spend limit of {who}")
        return
    print(f"Spend limit of {who}: ${result['spend_limit_usd']:.2f} plus ${result.get('spend_limit_usd_per_day') or 0:.2f} a day")
    if result.get("spend_usd") is not None:
        print(f"Spent since {datetime.fromtimestamp(result['spend_since'], tz=timezone.utc):%Y-%m-%d}: ${result['spend_usd']:.2f}")


@parser.command(
    argument("id", help="id of user to remove", type=int),
    usage="vastai remove member ID",
    help="Remove a team member",
)
def remove__member(args):
    """Remove a team member."""
    client = get_client(args)
    result = teams_api.remove_member(client, id=args.id)
    print(result)

