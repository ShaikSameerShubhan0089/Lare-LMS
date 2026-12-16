# RBAC / Super Admin / Analytics program — deployment runbook

Five phases shipped together: RBAC engine, data-scope isolation, Super Admin
portal, hierarchical analytics + role dashboards, and audit logging. Everything
below is **additive** — safe to run against the shared RDS while the old code is
still serving, then roll the code out with no downtime window.

## 1–3. Deploy

Nothing to run by hand. `./redeploy.sh` restarts `lare-app`, whose start-up
`init-db` adds the new `roles` / `user_roles` columns and then seeds the
permission catalog, the new roles (principal, dean, hod, tpo, faculty) and
their default grants. Expected in `/var/log/lare/app.log`:
`[seed] RBAC ready — 26 permissions, 11 roles`.

The seed runs on every start and never undoes an admin's changes to a role's
permissions or scope; it only adds permissions a new release introduces.

## 4. Verify end-to-end

- **Login still works** and `GET /auth/v1/me` returns `permissions` + `scope_level`.
- **Super Admin** sees the new nav items: User Management, Roles & Permissions,
  Audit Trail, Institution Analytics.
- **Roles & Permissions** (`/lms/roles`) lists 11 roles + 26 permissions; editing
  a role's permissions saves.
- **User Management** (`/lms/users`) lists users; assign a scoped role (e.g. make
  someone `dean` of a branch) → after they re-login, they see only that branch in
  **Institution Analytics**, and are blocked from other branches.
- **Audit Trail** (`/lms/audit`) shows the role/status changes you just made;
  "Verify integrity" reports the chain intact.

## Rollback

The migrations only ADD columns, so old code keeps working against the new
schema. To roll back, redeploy the previous code — no schema down-migration
required. (Dropping the columns is optional and only if you truly abandon RBAC.)

## Still requires a human (not automatable here)

- Rotate the previously-exposed secrets: Gemini API key, Zoho SMTP password,
  and the old super admin password (it was written in this file's history).
