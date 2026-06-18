# Multitenancy

The tenant root is `Organization`.

Tenant access is represented by `OrganizationMember` with roles:

- `owner`
- `admin`
- `coach`
- `assistant_coach`
- `athlete`
- `parent`
- `viewer`

Important rules:

- Business querysets must be filtered by the current organization.
- Foreign keys exposed in forms and API serializers must be limited to the selected organization.
- Cross-tenant object lookup should return `404` or `403` without exposing the foreign object.
- Destructive operations use archival flags/statuses instead of physical deletion where supported.
- `AuditLog` records tenant-sensitive events and is read-only in Django admin.

API tenant selection:

- Use `?organization=<slug>`, `?organization_slug=<slug>`, or `X-Organization-Slug`.
- If a user has exactly one active membership, the API can infer the organization.
- If a user has multiple memberships and no organization is supplied, tenant-scoped endpoints return `404`.

Sensitive fields:

- `medical_restrictions` and `emergency_contact` are not exposed by the public athlete API serializer.
- UI access to sensitive athlete fields is limited to coach/admin contexts.
