# VNxCapital maintenance

`equifolio_ops.py` uses Python's standard library, Docker and curl. It never connects a restore check to the production database.

- `python3 ops/equifolio_ops.py backup`: custom-format PostgreSQL dump, archive listing validation, atomic publish, permissions 0600/0700. Retain 14 days with at least the two newest completed dumps. Failed dumps remove partial files. Failed offsite transfer preserves the local dump.
- `python3 ops/equifolio_ops.py verify`: restore the newest completed dump into a temporary pgvector container with no network or published ports; verify core tables and migration status; remove container and its anonymous volume in cleanup.
- `python3 ops/equifolio_ops.py monitor`: check running containers, page/market HTTP status, free disk, recent backend ERROR count, backup/restore age and external-copy status. Status files contain counts and error categories, never database passwords or exception messages.

Private settings: `~/.config/equifolio/ops.json`. Private status: `~/.local/state/equifolio/operations/{backup,restore,monitor}.json`. Database backups: `~/.local/state/equifolio/backups/automatic/`. These are database backups, not a backup of application credentials; keep a separate recovery plan for credentials.

User timers are installed and enabled on the current machine:

| Timer | Schedule (Asia/Bangkok, UTC+7) |
|---|---|
| equifolio-backup.timer | Daily 03:10, up to 30 seconds jitter |
| equifolio-restore-check.timer | Sunday 03:45, up to 30 seconds jitter |
| equifolio-health-check.timer | Every 5 minutes, up to 30 seconds jitter |

User lingering is enabled, so these run after logout. To inspect:

```bash
systemctl --user list-timers 'equifolio-*' --all
journalctl --user -u equifolio-backup.service -u equifolio-restore-check.service -u equifolio-health-check.service
```

A nonzero health-check exit means a condition needs attention; it does not necessarily mean the website is down. For example, an unconfigured external backup destination deliberately appears as `offsite_backup_not_configured`. The private JSON lists the actual conditions. There are no email/Slack/webhook notifications configured.

## External destination still required

No external destination was provided, and no backup has been sent outside the host. The script supports a configured SSH upload using these optional settings:

```json
{
  "retention_days": 14,
  "ssh_target": "backup-user@your-backup-host",
  "ssh_directory": "/srv/equifolio-backups"
}
```

Keep `ssh_target`/`ssh_directory` null until the owner identifies the destination. Prepare a restricted destination directory and key-based SSH access first. Upload uses batch mode and strict known-host checking; it never disables host verification. No automatic remote retention or remote deletion is performed. Destination access controls and storage encryption must be configured there. S3 or Google Drive require an appropriate uploader and account connection after the owner selects that provider.

For another deployment, copy the three `.service` and `.timer` pairs from `ops/systemd` to `~/.config/systemd/user`, adjust the project path if necessary, run `systemctl --user daemon-reload`, enable the timers, and enable lingering with the system administrator. The database container names are the names in this repository's Compose file.

## Investment comparison refresh

`equifolio-comparison-refresh.timer` rebuilds the browser comparison dataset every
five minutes from 16:00–18:55 and every fifteen minutes from 19:00–23:45 on Vietnam
weekdays (`Asia/Ho_Chi_Minh`). The existing VN100 synchronization supplies the
verified VNINDEX archive; the comparison job fetches fresh E1VFVN30 and SJC
observations, validates their overlap, and records the latest actual common
session as `asOf`. Requested dates never manufacture observations. Holidays or
upstream delays can legitimately leave the last available session unchanged.

The job keeps source hashes and a receipt under
`ml/data/research/investment_comparison_YYYYMMDD/`, replaces the local public JSON
atomically, and publishes it into the running frontend with a temporary file and
rename. It rejects date regressions. Source or validation failures retain the last
successfully served dataset. No ledger tables or simulation formulas are changed.
New frontend builds include the current local dataset as well. The comparison tab
revalidates on entry, focus, and once per minute while visible.

Install the two units from `ops/systemd` into `/etc/systemd/system`, then run
`sudo systemctl daemon-reload` and
`sudo systemctl enable --now equifolio-comparison-refresh.timer`.
Run a refresh with `sudo systemctl start equifolio-comparison-refresh.service`;
inspect it with `journalctl -u equifolio-comparison-refresh.service` and
`systemctl list-timers equifolio-comparison-refresh.timer`.
Stop automatic publication with
`sudo systemctl disable --now equifolio-comparison-refresh.timer`.
