---
name: vastai
description: Vast.ai CLI to manage GPU instances, volumes, serverless endpoints, and billing.
allowed-tools: Bash(vastai:*)
compatibility: Linux, macOS
metadata:
  author: vast-ai
---

# vastai

Manage GPU instances, templates, volumes, serverless endpoints, SSH keys, and billing on Vast.ai.

> Command is `vastai` (lowercase). Always use `--raw` for machine-readable JSON output.

## Install

```bash
# Linux/macOS (recommended, no Python required)
curl -fsSL https://vast.ai/install.sh | bash

# or via PyPI (Windows, or if you'd rather use pip)
pip install vastai
```

## Quick start

```bash
vastai set api-key <YOUR_API_KEY>                   # Authenticate (one-time); Create API Key in account at https://console.vast.ai/manage-keys/
vastai show user                                    # Verify auth + check balance
vastai create ssh-key "$(cat ~/.ssh/id_ed25519.pub)" # Register SSH key: pass the key text, not the file path (do BEFORE create)
vastai search offers 'gpu_name=RTX_4090 num_gpus=1 dph_total<=0.60 reliability>0.98 direct_port_count>=1' --storage 40 -o 'dph_total' --limit 20 --raw
# 0.60 = the user's maximum $/hr; --storage = the disk you will rent. Note the offer ID, and check its bandwidth prices (Rules for agents)
vastai create instance <OFFER_ID> --image pytorch/pytorch:@vastai-automatic-tag --disk 40 --ssh --direct --cancel-unavail --label <job-name>
# Automatically grab appropriate image tag; Response:  {"success": true, "new_contract": <INSTANCE_ID>}
vastai show instance <INSTANCE_ID>                  # Poll until actual_status == "running" (see Instance status values below)
vastai ssh-url <INSTANCE_ID>                        # Get SSH connection string
vastai copy local:./data/ C.<INSTANCE_ID>:/workspace/ # Upload files (the C. prefix is required)
vastai destroy instance <INSTANCE_ID> -y             # Clean up (stops all billing; -y skips confirmation)
vastai show instances --raw                         # Confirm the instance is gone
```

API key: https://console.vast.ai/manage-keys/

## Rules for agents

Renting spends the user's money, and destroying deletes their data for good. Follow these on every task.

1. **Agree a price limit before searching.** If the user gave no budget, ask for a maximum $/hr and put it in every search (`dph_total<=0.60`). `dph_total` is the hourly price of the whole offer, not per GPU, so always set `num_gpus`. Before renting, tell the user the GPU model, GPU count, $/hr and $/day, and get a yes if the price is over their limit or they gave none. If nothing fits, report the cheapest match instead of raising the limit yourself. `create instance` has no price limit of its own for on-demand rentals, so check `dph_total` in `show instance <id> --raw` right after creating.
2. **Price the whole job, not the hourly rate.** Bandwidth is billed per GB in both directions, at a rate each host sets, and is not part of `dph_total`. Estimate GPU hours × `dph_total` + GB down × `inet_down_cost` + GB up × `inet_up_cost` (both in $/GB; read them from `--raw` output), and warn the user when bandwidth would cost more than the GPU. Search with `--storage` equal to your `--disk`: search prices only 5 GB of disk by default, and the `dph_total` filter is applied before disk cost is added, so rent only an offer whose returned `dph_total` is within the limit.
3. **Ask before you** add credit or change billing, destroy an instance or volume that holds data, rent above the agreed limit, or raise a bid. Repeat exact dollar amounts back first. Running out of credit is not a spending cap: at $0 instances are stopped but keep billing storage, and a saved card is charged for the negative balance even if auto top-up was never set up.
4. **Plan teardown before you start.** Destroy in a `finally` or `trap` block, give the job a maximum run time, then run `vastai show instances --raw` and confirm the ID is gone. For unattended jobs, also run a watchdog somewhere other than the instance or your own session: an instance keeps billing after your session ends.
5. **Check results, not exit codes.** A failed API call prints its error to stderr and still exits 0, and `destroy` without `-y` prints `Aborted.` and exits 0 when there is no terminal. Treat any stderr output as a failure, check `success` in the `create instance --raw` response, and confirm every change by reading it back (`show instance <id> --raw`, `show instances --raw`).
6. **Don't retry a create blindly.** Give each create a unique `--label`. If it times out or returns no `new_contract`, run `vastai show instances --raw` and look for the label before trying again: a second create can rent a second machine.
7. **Test the machine before real work.** Filter on `reliability>0.98`, but treat it as a filter, not a guarantee. In the first minute after SSH works, run `nvidia-smi` and `curl -sI https://huggingface.co` (or whichever site the job downloads from). If either fails, destroy the instance and rent a different machine before downloading anything large. For long jobs, save checkpoints off the instance.
8. **Keep secrets and keys narrow.** Values passed in `--env` are returned by `show instances` to every API key on the account, so don't put tokens there: have the user save them as account env vars (`vastai create env-var HF_TOKEN <token>`), which the API never returns. The `create instance` response can include an `instance_api_key`: keep it out of logs and messages. If the user is making a key for you, suggest one scoped to instance management without billing: https://docs.vast.ai/cli/permissions

## Global flags

Available on every command:

```
--api-key KEY    Override stored API key
--raw            Output machine-readable JSON (agents should always use this)
--full           Print full results (don't page with less)
--explain        Show underlying API calls (useful for debugging)
--curl           Show equivalent curl command
--no-color       Disable colored output
--url URL        Override server REST API URL
--retry RETRY    Set retry limit for API calls
--version        Show CLI version
```

## Query syntax

Search commands accept filter expressions. Operators: `=`, `!=`, `>`, `>=`, `<`, `<=`, `in`, `notin`.

```bash
# Examples
'gpu_name=RTX_4090 num_gpus=1'           # Exact match + numeric
'gpu_ram>=48 reliability>0.95'           # Greater-than filters
'geolocation in [DE,FR,NL] dph_total<=2.0' # Countries + price cap
```

`geolocation` takes two-letter country codes only. A region name such as `EU` matches nothing.

Common filter fields: `num_gpus`, `gpu_name`, `gpu_ram`, `cpu_ram`, `disk_space`, `reliability`, `compute_cap`, `inet_up`, `inet_down`, `dph_total`, `geolocation`, `direct_port_count`, `verified`, `rentable`

Common sort fields: `score` (default — overall value), `dlperf_usd` (DL perf per dollar), `dph_total` (price), `num_gpus`, `reliability`

## Commands

### Instances

```bash
vastai show instances                                    # List all your instances (fetches every page, no prompts)
vastai show instances --status running loading           # Filter by status
vastai show instances --gpu-name 'RTX 4090'              # Filter by GPU
vastai show instances --label training                   # Filter by label
vastai show instances --order-by 'start_date desc'       # Sort by column (quote column and direction together)
vastai show instances --cols id,status,gpu,dph           # Custom columns
vastai show instances --raw                              # Flat JSON list of all instances (scripting)
vastai show instance <id>                                # Poll single instance (use for status checks)
vastai create instance <offer-id> --image pytorch/pytorch:2.4.0-cuda12.4-cudnn9-runtime --disk 20 --ssh --direct --cancel-unavail
# Response includes "new_contract": <id> — that is your instance ID
vastai launch instance --gpu-name RTX_4090 --num-gpus 1 --image pytorch/pytorch
vastai start instance <id>                               # Start stopped instance (queued if its GPU is rented out)
vastai stop instance <id>                                # Stop: keeps the disk, which still bills, but gives up the GPU
vastai reboot instance <id>                              # Stop + start
vastai destroy instance <id> -y                          # Delete permanently (irreversible; -y required for non-interactive use)
vastai destroy instances <id1> <id2> -y                  # Batch delete (-y skips confirmation prompt)
vastai label instance <id> "training-run-1"              # Tag instance
vastai update instance <id>                              # Recreate from updated template
vastai prepay instance <id> <amount>                     # Deposit credits into reserved instance
vastai recycle instance <id>                             # Destroy + recreate
```

**Recommended Vast.ai images** (use `@vastai-automatic-tag` to get the right tag for the machine automatically; browse pre-configured models at https://vast.ai/model-library):

<!-- Note: @vastai-automatic-tag is resolved server-side — CLI passes it unchanged -->

```bash
vastai/base-image:@vastai-automatic-tag          # Minimal Ubuntu base
vastai/pytorch:@vastai-automatic-tag             # PyTorch + CUDA
vastai/linux-desktop:@vastai-automatic-tag       # Linux desktop (VNC/RDP)

# vLLM — set model via env vars with huggingface model example
# (HF_TOKEN comes from an account env var: vastai create env-var HF_TOKEN <token>. Don't pass tokens in --env)
vastai create instance <id> --image vastai/vllm:@vastai-automatic-tag --disk 40 --ssh --direct --cancel-unavail \
  --env '-e MODEL_NAME=Qwen/Qwen2.5-3B-Instruct'

# ComfyUI — set model checkpoint via env vars with huggingface model example
vastai create instance <id> --image vastai/comfy:@vastai-automatic-tag --disk 40 --ssh --direct --cancel-unavail \
  --env '-e CHECKPOINT_MODEL=black-forest-labs/FLUX.1-schnell'
```

**create instance flags:**
- `--image IMAGE` — Docker image
- `--disk DISK` — Local disk in GB (default 10; cannot be changed later)
- `--ssh` / `--jupyter` — Connection type
- `--direct` — Faster direct connections
- `--label LABEL` — Instance label
- `--env ENV` — Env vars and port mappings, e.g. `'-e TZ=UTC -p 8080:8080'`
- `--onstart FILE` — Path to a startup script file
- `--onstart-cmd CMD` — Startup script as inline string (for longer scripts use `--onstart` or gzip+base64 encode)
- `--bid_price PRICE` — Interruptible (spot) pricing in $/hr
- `--template_hash HASH` — Create from template
- `--create-volume ID` — Attach new volume
- `--link-volume ID` — Attach existing volume
- `--cancel-unavail` — Fail, and create nothing, if the offer can't start right now. Without it the CLI creates the instance stopped and it bills storage without ever running. Pass it on every on-demand create.

**Instance status values:**

| `actual_status` | Meaning |
|-----------------|---------|
| `null` | Provisioning |
| `created` | Instance created, not yet provisioned |
| `loading` | Image downloading / container starting |
| `running` | Active — GPU charges apply |
| `exited` | Container is not running — disk charges only. Every stopped instance shows this; there is no `stopped` value |
| `rebooting` | Restarting (transient) |
| `offline` | Host disconnected from Vast servers |

`actual_status` is what the host reports. `intended_status` is the state last requested (`running` or `stopped`). Read them together:

- `intended_status: stopped` with `actual_status: exited` is a normal stopped instance. Its disk is intact. Never destroy an instance because it reads `exited`.
- `intended_status: running` with `actual_status: exited` means the container failed to start or its process ended. Read `status_msg` and `vastai logs <id>`.

> **Poll loop warning:** Always give the wait a time limit and an error branch — otherwise your script loops forever while disk charges accrue. If an instance you just created is still not `running` when the limit passes, or its host is `offline`, read `status_msg`, then destroy it and retry with a different offer. Do this only for an instance you just created: destroy deletes the disk for good.

> **Charges:** Storage charges begin at creation. GPU charges begin when status reaches `running`.

### Interruptible (spot) rentals

Interruptible (spot) instances are priced below on-demand instances, but can be interrupted at any time by a higher bid or by an on-demand rental of the same GPU. Note: `search offers --type bid` exposes `min_bid`, but `create instance` defaults to **on-demand at `dph_total`** unless you pass `--bid_price <floor>`. Always pass `--bid_price` after a `--type bid` search, otherwise the instance will be rented as an on-demand instance/price instead of as an interruptible.

When outbid, the instance is stopped, not destroyed (`actual_status` reads `exited`), and storage charges continue. It resumes by itself when its bid wins again, so save checkpoints off the instance. In a `--type bid` search, filter and sort on `min_bid`: a `dph_total` filter still compares the on-demand price. To resume sooner, raise the bid (ask the user first):

```bash
vastai change bid <id> --price 0.25                      # New bid in $/hr for the whole instance
```

### Stopping, restarting and expiry

- **Stopping gives up the GPU.** Another renter can take it, and `start instance` then answers `Required resources are currently unavailable, state change queued.` The instance stays `exited` until the GPU frees up, which can take hours or weeks, and storage bills the whole time. Before stopping, copy anything you need off the instance. When the job is finished: copy the results, check them, then destroy.
- **A stopped instance can still be copied from.** `vastai copy C.<id>:/path local:./out`, instance-to-instance copy and `cloud copy` work without starting it, so data stays recoverable while a restart is queued.
- **Every rental ends on its `end_date`.** Compare it with the job length before renting (`duration`: days as a search filter, seconds in `--raw` output) and while running (`end_date` in `show instance <id> --raw`). An expired instance is stopped, cannot restart unless the host extends the offer, and may be deleted 48 hours later: copy data off before then.
- **Disk size is fixed at creation.** Allow for the image, models, outputs and about 20% spare. A `--disk` larger than the offer's `disk_space` is cut down to it without an error, so search with `--storage <GB>` (which also filters on disk size) and check `disk_space` after creating.
- **Give loading a time limit.** `created` and `loading` already bill storage. If a new instance isn't `running` within 10–15 minutes (longer for very large images), read `status_msg`, destroy it, confirm it is gone, and pick an offer with a different `machine_id`.

### Search

```bash
vastai search offers                                     # Default: verified, on-demand, sorted by score
vastai search offers 'gpu_name=RTX_4090 num_gpus=1 dph_total<=0.60 direct_port_count>=1' --storage 40 -o 'dph_total' --limit 20
vastai search offers 'num_gpus>=4 reliability>0.99' -o 'num_gpus-' --limit 20
vastai search offers --type bid                          # Interruptible (spot) pricing
vastai search offers --type reserved                     # Reserved pricing
vastai search offers -n 'gpu_name=H100_SXM'             # No default filters: adds unverified and already-rented machines
vastai search volumes                                    # Search volume offers
vastai search templates 'recommended=True'               # Vast's recommended templates (field=value queries only)
vastai search benchmarks                                 # Search benchmarks
vastai search invoices                                   # Search invoice history
```

**search offers flags:** `--type on-demand|reserved|bid`, `--order/-o FIELD[-]`, `--limit`, `--storage GB`, `--no-default/-n`

Search has a daily quota, counted in offers returned rather than in requests, and it is lower for accounts with little payment history. A search without `--limit` returns up to 64 offers, so pass `--limit`, filter tightly and don't poll in a loop. When the quota runs out the CLI prints `Daily search row quota exhausted` with the reset time (00:00 UTC): stop searching, tell the user when it resets, and don't retry before then.

### SSH & File Transfer

```bash
vastai ssh-url <id>                                      # Get ssh:// connection URL
vastai scp-url <id>                                      # Get scp:// URL
vastai attach ssh <id> "ssh-ed25519 AAAA..."             # Attach SSH key to instance
vastai detach ssh <id> <ssh_key_id>                      # Remove SSH key (ssh_key_id from show ssh-keys)
vastai show ssh-keys                                     # List account SSH keys
vastai create ssh-key "$(cat ~/.ssh/id_ed25519.pub)"     # Add SSH key (do BEFORE create instance)
vastai create ssh-key "ssh-ed25519 AAAA..."              # Same, with the key text inline
vastai create ssh-key                                    # Generate a new ~/.ssh/id_ed25519 pair and add it
vastai delete ssh-key <id>                               # Remove SSH key from account
vastai update ssh-key <id> "ssh-ed25519 AAAA..."         # Update SSH key value
```

**Note:** `create ssh-key` takes the key text. Given a file path it saves the path as the key and still reports success, so every later SSH login is refused. Check with `vastai show ssh-keys`: each `public_key` must be key text such as `ssh-ed25519 AAAA...`, not a path. With no argument it generates a new `~/.ssh/id_ed25519`; if one exists it asks before moving the old pair to a backup, so don't pass `-y` unless the user agreed to replace their key. A key added to the account is not added to instances that already exist: use `attach ssh` for those.

**Note:** `ssh-url` returns a connection string — it does not open an interactive session. Use `$(vastai ssh-url <id>)` to extract the URL, or parse `--raw` JSON output.

### File Copy

```bash
vastai copy <src> <dst>                                  # Copy between instance and local
vastai copy local:./data/ C.<id>:/workspace/data/        # Local → instance
vastai copy C.<id>:/workspace/results/ local:./results/  # Instance → local
vastai copy C.<id-a>:/workspace/ C.<id-b>:/workspace/    # Instance → instance
vastai copy s3.101:/data/ C.<id>:/workspace/             # Cloud service → instance (s3.<connection-id>)
vastai copy V.1234:/file C.<id>:/workspace/              # Volume → instance
vastai copy V.1234:/file s3.101:/workspace/              # Volume → cloud service
# Always write instances as C.<id>. A bare ID (12345:/path) fails on local copies with: @ERROR: Unknown module '12345'
vastai cloud copy --src ./data --dst s3://bucket/path \
  --instance 12345 --connection <conn-id> \
  --transfer "Instance To Cloud"                         # To cloud storage (add connection in UI on settings page)
vastai cancel copy <cp_id>                               # Cancel a specific copy, print returned state
vastai cancel copy <dst-id>                              # Legacy instance ID shim
```

For a copy to or from your machine the CLI runs `rsync` itself, and it exits 0 even when rsync fails, so check that the files arrived. The first copy to an instance can fail with `Permission denied (publickey)` for the first minute or so, while the host installs your key: wait and run it again.

Instance and volume copy starts print `cp_id` when supplied by the server. A `copy_in_progress` conflict prints the holder copy ID, state, and `vastai cancel copy <cp_id>` command. Cancellation prints the current state without waiting; `cancelling` is not confirmation that the copy has stopped. Retry `cancel_failed` with the same command. Cloud copies retain their separate lifecycle.

**cloud copy flags:** `--src`, `--dst`, `--instance`, `--connection`, `--transfer`

**Location formats:** `C.instance_id:path`, `V.volume_id:path`, `cloud_service[.id]:path`, `local:path`. The legacy `instance_id:path` form only works for instance-to-instance copies. Volume copy is currently only supported for copying to other volumes, instances, or cloud services, not local. Never copy to `/root` or `/` — it breaks ssh permissions on the instance and future copies fail.

### Logs & Exec

```bash
vastai logs <id>                                         # Container logs (last 1000 lines)
vastai logs <id> --tail 100                              # Last 100 lines
vastai logs <id> --filter "error"                        # Grep filter
vastai execute <id> "ls -l /workspace"                   # List files on a STOPPED instance
vastai execute <id> "du -sh /workspace" --schedule DAILY # Scheduled execution (same limits)
```

`execute` is not a remote shell. It runs only `ls`, `du`, `cat` and `rm`, and only on a stopped instance; on a running instance it is refused. Known issue: CLI releases up to 1.15.1 crash with `AttributeError: 'str' object has no attribute 'get'` after the server has run the command, so the output is not printed (an `rm` has still happened). To run anything else, SSH in:

```bash
ssh -p <port> root@<host> 'nvidia-smi'                   # host and port from vastai ssh-url <id>
```

### Volumes

```bash
vastai search volumes                                    # Search available volume offers
vastai show volumes                                      # List your volumes
vastai create volume <offer_id> [-s SIZE] [-n NAME]      # Create volume (offer_id from search volumes)
vastai clone volume <source_id> <dest_id> [-s SIZE]      # Clone volume (dest_id from search volumes)
vastai delete volume <id>                                # Delete volume
vastai take snapshot <instance_id> --repo REPO --docker_login_user USER --docker_login_pass PASS  # Push the instance's container to a Docker registry as an image (not a volume backup)
```

### Serverless & Deployments

```bash
vastai show endpoints                                    # List endpoint groups
vastai create endpoint --endpoint_name "my-ep" ...       # Create endpoint
vastai update endpoint <id> ...                          # Update endpoint
vastai delete endpoint <id>                              # Delete endpoint
vastai get endpt-logs <id>                               # Endpoint logs

vastai show workergroups                                 # List worker groups
vastai create workergroup --endpoint_name "my-ep" --template_hash <hash> ...  # Create worker group
vastai update workergroup <id> ...                       # Update worker group
vastai update workers <id>                               # Rolling update of workers
vastai delete workergroup <id>                           # Delete worker group
vastai get wrkgrp-logs <id>                              # Worker group logs

vastai show deployments                                  # List deployments
vastai show deployment <id>                              # Deployment details
vastai show deployment-versions <id>                     # Version history
vastai delete deployment <id>                            # Delete deployment

vastai show scheduled-jobs                               # List scheduled jobs
vastai delete scheduled-job <id>                         # Delete scheduled job
```

### Templates

```bash
vastai search templates 'recommended=True'               # Vast's recommended templates
vastai search templates 'recommended=True image=vastai/comfy'  # Filter on fields; exact match only, no free-text search
vastai create template --name "x" --image "img"          # Create template
vastai update template <hash_id> --name "x" --image "img" ...  # Update template (creates a new version)
vastai delete template --template-id <id>                # Delete template
```

`update template` saves only the fields you pass. Anything left out is cleared in the new version, including the image, env and onstart script, and the command still reports success. Pass every field, not just the one you are changing. The previous version stays available under its old hash.

### Account & API Keys

```bash
vastai set api-key <key>                                 # Save API key locally
vastai show api-key <id>                                 # Show a specific key
vastai show api-keys                                     # List all your API keys
vastai create api-key --name "ci" --permissions '{...}'  # Create restricted key
vastai delete api-key <id>                               # Delete key
vastai reset api-key                                     # Reset main key (get new from console)
vastai show user                                         # Account info, credit balance
vastai show audit-logs                                   # Account action history
vastai show connections                                  # Cloud storage connections
vastai show ipaddrs                                      # IP address history
```

### Billing

```bash
vastai show invoices-v1 --charges                        # Charges (one of --charges / --invoices is required)
vastai show invoices-v1 --invoices                       # Invoices
vastai show invoices-v1 --charges --start-date 2026-01-01 --end-date 2026-02-01
vastai show invoices-v1 --charges --limit 50 --latest-first
vastai show deposit <id>                                 # Reserved instance deposit info
```

### Teams

```bash
vastai create team --team-name "myteam"                  # Create team; your key stays on your personal account
vastai show members                                      # List team members
vastai invite member --email user@example.com            # Invite member
vastai remove member <id>                                # Remove member
vastai create team-role --name "viewer" ...              # Create role
vastai show team-role <id>                               # Role details
vastai show team-roles                                   # List roles
vastai update team-role <id> ...                         # Update role
vastai remove team-role <id>                             # Remove role
vastai destroy team                                      # Delete team
```

### Environment Variables

```bash
vastai show env-vars                                     # List user env vars
vastai create env-var KEY val                             # Create env var
vastai update env-var KEY newval                          # Update env var
vastai delete env-var KEY                                 # Delete env var
```

Account env vars are injected into every instance on the account and override a same-named `--env` value. The API never returns their values (`show env-vars` masks them), which makes them the place for tokens.

### Machine Management (hosts)

```bash
vastai show machines                                     # List your machines
vastai list machine <id>                                 # List/unlist machine on marketplace
vastai show machine <id>                                 # Machine details
vastai show machine-contracts <id>                       # Active contracts/rentals on a machine
vastai cleanup machine <id>                              # Clean up machine state
vastai schedule maint <id> ...                           # Schedule maintenance window
vastai cancel maint <id>                                 # Cancel scheduled maintenance
vastai show maints                                       # List maintenance windows
vastai unlist machine <id>                               # Remove from marketplace
```

## Common errors

| Error | Cause | Fix |
|-------|-------|-----|
| `401 Unauthorized` | Invalid or expired API key | `vastai set api-key <new-key>` |
| `Your account lacks credit; see the billing page.` | Account balance too low | Tell the user; adding credit is their decision (https://cloud.vast.ai/billing/) |
| `Unrent some instances or try again in a few hours` or `You must verify your email` (API code `spend_limit_reached`) | Cap on the account's total $/hr. It rises with account age and with email and identity verification, and has nothing to do with credit | Don't retry or try other offers, and don't add credit. Tell the user, then rent something cheaper, destroy instances they no longer need, wait, or have them verify their email or identity in the console |
| `Daily search row quota exhausted` (API code `search_quota_exceeded`) | Daily search quota used up | Stop searching and tell the user the reset time shown (00:00 UTC) |
| `no_such_ask ... Instance type <id> is no longer available` | The offer was rented or withdrawn before your create, and `--cancel-unavail` kept it from becoming a stopped instance | Search again and pick another offer |
| `Required resources are currently unavailable, state change queued` | On `start instance`: the GPU is rented to someone else | Don't loop. The start is queued with no time bound; copy data off if it is needed now |
| `No offers found` | Filters too restrictive | Loosen price, then country, then GPU model. `-n` also drops the verified and rentable filters; to include unverified machines use `verified=any`, and ask the user first (no support or SLA on them) |
| `Permission denied (publickey)` | Key missing from the instance, or a file path was saved as the key | Check `vastai show ssh-keys`, then `vastai attach ssh <id> "$(cat ~/.ssh/id_ed25519.pub)"` |
| `Connection refused` | Instance not yet `running`, or SSH still starting | Poll `show instance <id>` until `actual_status == "running"`, then allow a minute or two and read `vastai logs <id>`. If it still fails after one retry, copy off any data, destroy the instance and rent a different machine: it bills while you wait |
| `@ERROR: Unknown module '<id>'` on `copy` | Instance written as a bare ID | Use `C.<id>:/path` |
| `@ERROR: chroot failed` on `copy` | Host-side bug that hits accounts with more than one instance on the same machine | If the instance is running, copy over SSH instead (`scp -P <port> ...`); otherwise use `cloud copy` |
| `destroy instance` prints `Aborted.` or waits | Confirmation prompt with no terminal | Add `-y` flag: `vastai destroy instance <id> -y` |

## URLs

### Console

```
https://console.vast.ai/instances/   # Your instances
https://console.vast.ai/create/      # Search GPU offers
https://console.vast.ai/manage-keys/ # Create and manage API keys
https://cloud.vast.ai/billing/       # Billing
```

### API

```
https://console.vast.ai/api/v1/instances/      # List your instances (paginated)
https://console.vast.ai/api/v0/instances/<id>/ # One instance: GET, PUT, DELETE
https://console.vast.ai/api/v0/bundles/        # Offers search (POST)
https://console.vast.ai/api/v0/asks/<id>/      # Create an instance from an offer (PUT)
```

### Instance Ports

Access a port exposed on your instance:

```
ssh://root@<ssh_host>:<ssh_port>               # SSH (from vastai ssh-url)
```

Direct connections (when `--direct` used at creation): `public_ipaddr` and the host port in `ports` from `vastai show instance <id> --raw`. Container port 22 is `ports["22/tcp"][0].HostPort`. `ssh_host` and `ssh_port` are the proxy address, and `direct_port_start` / `direct_port_end` only bound the mapped range.

## Documentation

Fetch the complete documentation index at: https://docs.vast.ai/llms.txt
