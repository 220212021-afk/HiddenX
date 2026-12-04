# Hidden X Backend Feature List

Source: `SRS Hidden X (Draf Rekonstruksi).md`

Status definitions:

- **Done**: backend code exists and main flow is covered.
- **Partial**: model or endpoint exists, but flow is incomplete.
- **Missing**: no implementation exists.
- **Cross-cutting**: infrastructure or process work, not one endpoint.

## Functional requirements

| ID | Feature | Status | What must be done |
| --- | --- | --- | --- |
| FR-01 | Registration | Done | Keep encrypted email and username fields; accept registration data; generate unique Anon-ID; handle duplicate email and Anon-ID collisions; add registration integration tests. |
| FR-02 | Login | Done | Login returns access and refresh JWT, persists the refresh-token hash, uses a generic credentials error to protect account enumeration, checks account status, and has integration/unit coverage. |
| FR-03 | Logout | Done | Add `POST /auth/logout`. Hash refresh token, revoke it, handle repeated logout, and reject reused refresh tokens. |
| FR-04 | Refresh token | Done | Add `POST /auth/refresh`. Validate, rotate, and revoke refresh tokens; create a new access token; store replacement linkage. |
| FR-05 | Create post | Done | Complete content and image validation; enforce 280 characters; distinguish normal posts, replies, and reposts; add 422 and 201 integration tests. usage: fill "content" and "image_url" fields for creating post, fill "parent_id" for reply, leave both "content" and "image_url" as "null" and also fill "repost_of_id" for repost  |
| FR-06 | Delete post | Done | Owner-only `DELETE /posts/{id}` soft-deletes and sets `deleted_by`; repeated deletes return 204 without changing deletion metadata. |
| FR-07 | Like/unlike | Done | Add POST/DELETE or toggle endpoint for `/posts/{id}/like`. Maintain composite likes key, prevent duplicates, return counts, and notify user. |
| FR-08 | Reply | Done | `POST /posts/{id}/reply` sets `parent_id`, returns root thread context, and limits replies to one level (root posts only). |
| FR-09 | Repost/quote | Done | `POST /posts/{id}/repost` supports pure repost and quote post; requires an active target; rejects duplicate active pure reposts; notifies the original author. |
| FR-10 | Follow/unfollow | Done | `POST /users/{anon_id}/follow` toggles follow state, prevents self-follow, uses the composite key, and notifies the followed user on follow. |
| FR-11 | Following feed | Done | Authenticated `GET /posts/feed` returns active posts from followed active users, newest first by creation time and ID, with limit/offset pagination. |
| FR-12 | Public profile | Missing | Add `GET /users/{anon_id}`. Return only public fields and Anon-ID; include bio, avatar, counts, and active posts. Never expose encrypted identity fields. |
| FR-13 | Trending hashtags | Missing | Add `GET /trending`. Aggregate active post-hashtag links from the last 24 hours, normalize hashtags, rank usage, and paginate. |
| FR-14 | Search | Missing | Add `GET /search`. Search active post content and Anon-ID by keyword; support hashtag lookup; escape patterns and paginate results. |
| FR-15 | Create report | Missing | Add `POST /reports`. Validate post or user target, category and optional reason; reject invalid targets; define reporter rules. |
| FR-16 | Moderation | Missing | Add `GET /admin/reports` and `PATCH /admin/reports/{id}`. Restrict to Moderator/Admin; enforce report-status transitions; apply post deletion or account suspension; require moderator and handled timestamp. |
| FR-17 | Notifications | Missing | Create notifications for like, reply, repost, follow, and report result. Add unread query and read/update behavior; prevent notification duplicates where appropriate. |

## Non-functional requirements

| ID | Requirement | Status | What must be done |
| --- | --- | --- | --- |
| NFR-01 | Data security | Partial | Keep real email and username encrypted. Ensure no email or username appears in public responses or logs. Add key and configuration validation. |
| NFR-02 | Session security | Partial | Access JWT exists. Add refresh-token generation and hashing, 15–60-minute access expiry, secure revoke/rotation, and JWT claim validation. |
| NFR-03 | Feed performance | Missing | Add database indexes already planned in SQL. Use cursor or limit/offset pagination and query benchmarks; verify normal feed loads within 3 seconds. |
| NFR-04 | Availability | Missing | Add health, readiness, and database checks. Define startup failure, dependency recovery, and test environment process behavior. |
| NFR-05 | Scalability | Partial | Keep FastAPI, ORM, and PostgreSQL boundaries separate. Document configuration and container startup; avoid process-local state. |
| NFR-06 | Usability | Not backend-owned | Keep stable JSON shape and HTTP status codes. Return consistent validation and error details usable by responsive frontend clients. |
| NFR-07 | Maintainability | Partial | Add complete Swagger/OpenAPI metadata, named response models, structured logging, and database migrations. ORM models and base metadata exist. |
| NFR-08 | Privacy | Partial | Public profile and post payloads must expose Anon-ID only. Add tests proving encrypted identity fields cannot escape API responses or JWT. |

## API work

| Priority | Endpoint | Status | Required work |
| --- | --- | --- | --- |
| P0 | `POST /api/v1/auth/register` | Partial | Route exists at `/api/v1/auth/register`; complete username field, collision handling, and tests. |
| P0 | `POST /api/v1/auth/login` | Done | Route issues access and refresh JWT, persists refresh-token hash, and enforces account-status checks. |
| P0 | `POST /api/v1/auth/logout` | Done | Implement refresh-token revocation. |
| P0 | `POST /api/v1/auth/refresh` | Done | Implement refresh-token validation and rotation. |
| P0 | `POST /api/v1/posts` | Done | Complete reply/repost-aware post creation and final response model. |
| P0 | `DELETE /api/v1/posts/{id}` | Done | Implement soft ownership deletion. |
| P1 | `POST/DELETE /api/v1/posts/{id}/like` | Done | Implement like/unlike and notification event. |
| P1 | `POST /api/v1/posts/{id}/reply` | Done | Create root-level reply and return thread context. |
| P1 | `POST /api/v1/posts/{id}/repost` | Done | Create pure repost or quote; reject duplicate pure reposts. |
| P1 | `POST /api/v1/users/{anon_id}/follow` | Done | Toggle follow state; prevent self-follow; notify on follow. |
| P1 | `GET /api/v1/posts/feed` | Done | Return active followed-user posts with stable newest-first pagination. |
| P1 | `GET /api/v1/users/{anon_id}` | Missing | Implement public profile and active posts. |
| P1 | `GET /api/v1/trending` | Missing | Implement 24-hour hashtag ranking. |
| P1 | `GET /api/v1/search` | Missing | Implement post and Anon-ID search. |
| P1 | `POST /api/v1/reports` | Missing | Implement report submission. |
| P1 | `GET /api/v1/admin/reports` | Missing | Implement moderator/Admin queue. |
| P1 | `PATCH /api/v1/admin/reports/{id}` | Missing | Implement moderation transitions and actions. |
| P1 | `GET /api/v1/notifications` | Missing | Implement unread and full notification list. |

## Use cases

| ID | Use case | Status | Required work |
| --- | --- | --- | --- |
| UC-01 | Registration | Partial | Complete FR-01 validation and registration transaction. |
| UC-02 | Login | Done | Complete FR-02 and session issuance. |
| UC-03 | Public profile and trending | Missing | Implement FR-12 and FR-13 without authenticated access. |
| UC-04 | Create post | Done | Complete FR-05 validation and response. |
| UC-05 | Like/unlike | Done | Implement FR-07. |
| UC-06 | Reply | Done | Implement FR-08 with root-level thread context. |
| UC-07 | Repost/quote | Done | Implement FR-09 pure repost and quote flow. |
| UC-08 | Follow/unfollow | Done | Implement FR-10 toggle behavior. |
| UC-09 | Feed and notifications | Partial | FR-11 following feed is implemented; FR-17 notifications remain. |
| UC-10 | Report post/account | Missing | Implement FR-15 and category selection. |
| UC-11 | Review and action report | Missing | Implement FR-16, role authorization, and valid status transitions. |
| UC-12 | Admin user management | Missing | Add suspend/reactivate/list/delete endpoints and restrict to Admin. Define which admin fields may change. |

## Database work

| Area | Status | What must be done |
| --- | --- | --- |
| SQL schema | Added | Review and apply `db/hiddenx_database.sql` in PostgreSQL 14 or later. |
| SQLAlchemy models | Partial | All main tables have model classes. Check generated DDL, enum values, BigInteger IDs, partial indexes, trigger-owned fields, and PostgreSQL-specific constraints. |
| Schema migrations | Missing | Create an Alembic migration environment and baseline migration; do not edit live databases only through raw SQL. |
| Relationships | Missing | Add SQLAlchemy `relationship()` mappings and select efficient joined or select-in loading where needed. |
| Transactions | Missing | Make follow, like, repost, report, moderation, and token rotation operations atomic and retry-safe. |
| Seed data | Missing | Create only test/admin seed scripts. Keep real credentials and secret keys out of source control. |

## Testing backlog

Add tests for each requirement before or alongside implementation:

1. Unit tests for 280-character post limits and pure repost constraints.
2. Unit and integration tests for password verification, email encryption, HMAC lookup, and JWT claims.
3. Integration tests for register, login, refresh, logout, and token reuse.
4. Integration tests for ownership on delete, reply, repost, like, and follow.
5. Integration tests for public profile privacy and encrypted identity fields.
6. Tests for 24-hour trending ranking and search pagination.
7. Role tests for User, Moderator, and Admin.
8. Report transition tests for every allowed and rejected status change.
9. Notification creation tests for every social event and report result.
10. Performance test proving following feed meets the 3-second target on representative data.
11. Database constraint tests for composite keys, self-follow, self-reply, self-repost, and enum values.

## Recommended implementation order

1. Stabilize database migrations and baseline schema.
2. Finish authentication: register, login, refresh, logout.
3. Finish post create/delete/reply/repost.
4. Add likes, follows, following feed, profile, search, and trending.
5. Add reports and moderation with role enforcement.
6. Add notifications.
7. Add performance, privacy, and end-to-end verification.
