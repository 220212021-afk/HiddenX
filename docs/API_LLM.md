# Hidden X API Contract for LLMs

## Contract

- Base path: `/api/v1`.
- Transport: JSON over HTTP; timestamps are ISO 8601/RFC 3339.
- Auth: protected routes require `Authorization: Bearer <access_token>`.
- Never use a refresh token as a bearer token. Send refresh tokens in JSON.
- Public user data is Anon-ID based. Never request or expose encrypted identity
  fields.
- Pagination defaults: `limit=20`, `offset=0`; `limit` range is 1–100 and
  `offset` must be nonnegative.
- Pagination response: `{items, limit, offset, has_more, next_offset}`.
- `next_offset` is an integer when `has_more=true`; otherwise `null`.
- App error response: `{error: {code: string, message: string, details: null}}`.
- App error HTTP codes: 400, 401, 403, 404, 409. Request validation uses 422.
- Unknown request fields are forbidden on registration, refresh/logout,
  replies/reposts, reports, moderation updates, and notification-read updates.

## Shared schemas

### `PostOut`

```text
{
  id: integer,
  anon_id: string,
  content: string|null,
  image_url: string|null,
  parent_id: integer|null,
  repost_of_id: integer|null,
  created_at: datetime
}
```

### `UserPublic`

```text
{
  anon_id: string,
  bio: string|null,
  avatar_url: string|null,
  role: "user"|"moderator"|"admin",
  status: "aktif"|"suspend",
  created_at: datetime
}
```

### Paginated output

```text
{
  items: array,
  limit: integer,
  offset: integer,
  has_more: boolean,
  next_offset: integer|null
}
```

### Public profile output

```text
{
  anon_id: string,
  bio: string|null,
  avatar_url: string|null,
  followers_count: integer,
  following_count: integer,
  posts_count: integer,
  posts: PostOut[],
  limit: integer,
  offset: integer,
  has_more: boolean,
  next_offset: integer|null
}
```

### Report outputs

```text
ReportSubmittedOut = {
  id: integer,
  target_post_id: integer|null,
  target_user_anon_id: string|null,
  kategori: ReportCategory,
  alasan: string|null,
  status: ReportStatus,
  created_at: datetime
}

ReportOut = {
  id: integer,
  reporter_id: integer,
  target_post_id: integer|null,
  target_user_id: integer|null,
  kategori: ReportCategory,
  alasan: string|null,
  status: ReportStatus,
  tindakan: ModerationAction,
  catatan_moderator: string|null,
  handled_by: integer|null,
  handled_at: datetime|null,
  created_at: datetime,
  updated_at: datetime
}
```

### Enums

```text
ReportCategory = "spam"|"ujaran_kebencian"|"pelecehan"|"konten_ilegal"|"lainnya"
ReportStatus = "menunggu_tinjauan"|"sedang_ditinjau"|"ditindaklanjuti"|"ditolak"
ModerationAction = "tidak_ada"|"hapus_post"|"suspend_akun"|"hapus_post_dan_suspend"
NotificationType = "like"|"reply"|"repost"|"follow"|"report_result"
```

## Operations

### System

| Method and path | Auth | Input | Output/behavior |
| --- | --- | --- | --- |
| `GET /health` | Public | None | `{"status":"ok"}` |

### Authentication

| Method and path | Auth | Input | Output/behavior |
| --- | --- | --- | --- |
| `POST /auth/register` | Public | `{email: EmailStr, username: string(3..50), password: string(8..128)}` | 201, `UserPublic` |
| `POST /auth/login` | Public | `{email: EmailStr, password: string}` | 200, `TokenOut` |
| `POST /auth/refresh` | Public | `{refresh_token: non-empty string}` | 200, rotates refresh token; `TokenOut` |
| `POST /auth/logout` | Bearer | `{refresh_token: non-empty string}` | 204, no body |

`TokenOut`:

```text
{access_token: string, refresh_token: string, token_type: "bearer", expires_in: integer_seconds}
```

### Users and social

| Method and path | Auth | Input | Output/behavior |
| --- | --- | --- | --- |
| `GET /users/me` | Bearer | None | `UserPublic` |
| `GET /users/{anon_id}` | Public | `limit`, `offset` | Public profile output |
| `POST /users/{anon_id}/follow` | Bearer | None | `{following: boolean}`; toggles; self-follow conflicts |
| `GET /posts/feed` | Bearer | `limit`, `offset` | Paginated `PostOut[]`; followed active users, newest first |
| `POST /posts/{post_id}/like` | Bearer | None | `{liked: true, like_count: integer}` |
| `DELETE /posts/{post_id}/like` | Bearer | None | `{liked: false, like_count: integer}` |

### Posts

| Method and path | Auth | Input | Output/behavior |
| --- | --- | --- | --- |
| `POST /posts` | Bearer | `{content?: string|null (max 280), image_url?: URL|null, parent_id?: positive integer|null, repost_of_id?: positive integer|null}` | 201, `PostOut` |
| `POST /posts/{post_id}/reply` | Bearer | `{content: string (1..280), image_url?: URL|null}` | 201, `ReplyOut`; root posts only |
| `POST /posts/{post_id}/repost` | Bearer | `{content?: string|null (max 280), image_url?: URL|null}` | 201, `PostOut`; empty content means pure repost; pure repost cannot include image |
| `DELETE /posts/{post_id}` | Bearer | None | 204; owner-only soft delete |

`POST /posts` constraints:

- Must contain content unless `repost_of_id` is set.
- `content` and `image_url` may be `null` for a pure repost.
- Cannot set both `parent_id` and `repost_of_id`.
- A pure repost cannot include an image.
- Replies cannot target another reply.
- Active duplicate pure reposts conflict.

`ReplyOut` = `PostOut` plus:

```text
thread_context: {
  root_post_id: integer,
  root_anon_id: string,
  root_content: string|null,
  depth: 1
}
```

### Discovery

| Method and path | Auth | Input | Output/behavior |
| --- | --- | --- | --- |
| `GET /trending` | Public | `limit`, `offset` | Paginated `{tag, usage_count, last_used_at}[]`; active posts, last 24h |
| `GET /search` | Public | `q` (1..100 chars), `limit`, `offset` | Paginated `PostOut[]`; content and Anon-ID search |

If `q` starts with `#`, search uses exact normalized hashtag lookup.

### Reports and moderation

| Method and path | Auth | Input | Output/behavior |
| --- | --- | --- | --- |
| `POST /reports` | Bearer | `ReportCreate` | 201, `ReportSubmittedOut`; exactly one target |
| `GET /admin/reports` | Moderator/Admin | optional `status`, `limit`, `offset` | Paginated `ReportOut[]`; defaults to open statuses |
| `PATCH /admin/reports/{report_id}` | Moderator/Admin | `ReportModerationIn` | Updated `ReportOut` |

`ReportCreate`:

```text
{
  target_post_id?: positive integer|null,
  target_user_anon_id?: string(1..50)|null,
  kategori: ReportCategory,
  alasan?: string|null (max 5000)
}
```

Exactly one target is required. Self-reports and duplicate open reports for
the same reporter/target conflict.

`ReportModerationIn`:

```text
{
  status: ReportStatus,
  tindakan?: ModerationAction = "tidak_ada",
  catatan_moderator?: string|null (max 5000)
}
```

Transition rules:

- `menunggu_tinjauan` -> `sedang_ditinjau`, action must be `tidak_ada`.
- `sedang_ditinjau` -> `ditolak`, action must be `tidak_ada`.
- `sedang_ditinjau` -> `ditindaklanjuti`, action must be non-`tidak_ada`.
- `hapus_post` and `hapus_post_dan_suspend` require a post target.
- `suspend_akun` supports an account target or the author of a post target.
- Final decisions record moderator/time and create a `report_result` notification.

### Notifications

| Method and path | Auth | Input | Output/behavior |
| --- | --- | --- | --- |
| `GET /notifications` | Bearer | `unread_only?: boolean=false`, `limit`, `offset` | Paginated `NotificationOut[]`, recipient-scoped |
| `PATCH /notifications/{notification_id}` | Bearer | `{is_read: boolean}` | Updated `NotificationOut`, recipient-only |

`NotificationOut`:

```text
{
  id: integer,
  recipient_id: integer,
  actor_id: integer|null,
  type: NotificationType,
  post_id: integer|null,
  report_id: integer|null,
  message: string|null,
  is_read: boolean,
  read_at: datetime|null,
  created_at: datetime
}
```

## Client behavior

- Send JSON request bodies with `Content-Type: application/json`.
- URL-encode query values; encode `#tag` as `%23tag`.
- On `TOKEN_EXPIRED` from a protected request, refresh via `/auth/refresh`,
  then retry once with the new access token. Do not retry `TOKEN_INVALID`,
  `TOKEN_MISSING`, or credential errors without resolving their cause.
- Treat 409 as a state or business-rule conflict; do not blindly retry.
- `DELETE` endpoints returning 204 have no JSON response body.
