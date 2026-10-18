# Backup and restore

A Docker volume is not a disaster recovery plan. The deployment operator owns encrypted, access-controlled off-host copies and evidence of successful restore drills.

Suggested initial objectives requiring business approval: recovery point at most 24 hours, recovery time at most 4 hours, daily full backups, 7 daily/4 weekly/12 monthly retained copies. These are targets, not measured guarantees. More demanding recovery points require MySQL binary-log archiving and tested point-in-time recovery.

## Encrypted backup

Install `age` on the trusted Linux backup host. Keep the private decryption identity off the application server where possible; only the recipient public key is needed to back up. Run from the repository root with the protected production environment file present:

```sh
export AGE_RECIPIENT='age1YOUR_PUBLIC_RECIPIENT'
export BACKUP_DIR='/secure-backup-staging/healthcare'
bash docker/backup.sh
```

The script uses `mysqldump --single-transaction` for a consistent InnoDB snapshot, includes routines/triggers/events, streams encryption before writing files, and creates a separate encrypted archive of public and private media. It does not print credentials. Database and media are not one atomic snapshot: briefly stop writes for strict cross-resource consistency or retain orphan/missing-file recovery records. Back up encryption configuration and deployment manifests separately without exposing secrets. Transfer encrypted artifacts off-host, verify integrity, monitor completion and size, and expire copies according to the approved retention policy.

## Restoration drill

Restore into an isolated environment with outbound email and public access disabled. Use the same MySQL major version and compatible application revision. Validate schema, row counts, sample synthetic record access, private-file authorization, and file consistency. Record actual restore duration and recovery point. Repeat at least quarterly and after material schema/storage changes.

## Database restore

The following overwrites data in the production database; use only with an approved incident/change plan, current backups, and application writes stopped. Prefer testing the command against an isolated restore environment first.

```sh
docker compose --env-file .env.production -f compose.prod.yaml stop proxy backend expiry
export AGE_IDENTITY='/secure/path/to/identity.txt'
export CONFIRM_RESTORE='restore-production-database'
bash docker/restore-database.sh /secure-backup-staging/database-TIMESTAMP.sql.age
```

Restore media from the matching encrypted archive into the public/private volumes using a trusted temporary container and preserve UID/GID 10001 ownership. Inspect archive paths before extraction; accept only trusted backup files. Never extract clinical credentials into a public directory. Run Django checks, reconcile referenced uploads, verify authorized downloads, then start the stack and monitor. The script intentionally does not silently delete existing media or execute an unreviewed full-environment restore.

Caddy certificate data can be restored or reissued subject to CA rate limits. Encryption-at-rest must be configured on the host or managed storage; Docker named volumes do not themselves encrypt data. Protect backups with the same sensitivity as live clinical records. Legal review must define retention, deletion exceptions, breach handling, and how corrected clinical versions are retained in backups.
