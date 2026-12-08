# Hidden X API Guide

## Overview

The API uses JSON over HTTP. Versioned routes start with `/api/v1`.

```text
<BASE_URL>/api/v1
```

For example, if the backend runs locally on port 8000, the base URL is
`http://localhost:8000/api/v1`. Timestamps use ISO 8601/RFC 3339.

Routes marked **Bearer required** need an access token:

```http
Authorization: Bearer <access_token>
```

Use the **refresh token** only with `/auth/refresh` and `/auth/logout`.
Do not send it as a bearer access token.

## Pagination

Paginated routes accept:

| Parameter | Default | Limits | Meaning |
| --- | ---: | --- | --- |
| `limit` | 20 | 1–100 | Maximum number of items |
| `offset` | 0 | 0 or greater | Number of items to skip |

Paginated responses include `items`, `limit`, `offset`, `has_more`, and
`next_offset`. Continue with `next_offset` while `has_more` is true.

## Health

### `GET /health`

Public liveness check.

```json
{"status": "ok"}
```

## Authentication

### `POST /auth/register`

Create an account. No authentication required.

```json
{
  "email": "person@example.com",
  "username": "QuietWriter",
  "password": "choose-a-password"
}
```

`username` must contain 3–50 characters after trimming. `password` must
contain 8–128 characters. The response is a public user object containing
`anon_id`, `bio`, `avatar_url`, `role`, `status`, and `created_at`.

### `POST /auth/login`

Authenticate with email and password. Returns both tokens and access-token
expiry in seconds.

```json
{"email": "person@example.com", "password": "choose-a-password"}
```

```json
{
  "access_token": "<access-token>",
  "refresh_token": "<refresh-token>",
  "token_type": "bearer",
  "expires_in": 1800
}
```

`expires_in` is the configured access-token lifetime in seconds. Use
`access_token` for protected endpoints.

### `POST /auth/refresh`

Exchange a valid, unused refresh token for a new access and refresh token.
No bearer token is required.

```json
{"refresh_token": "<refresh-token>"}
```

Refresh tokens rotate. Reuse of a revoked or expired token is rejected.

### `POST /auth/logout`

Bearer required. Revoke the supplied refresh token. Returns `204 No Content`.

```json
{"refresh_token": "<refresh-token>"}
```

## Users and social actions

### `GET /users/me`

Bearer required. Returns the current user's public fields. Encrypted email,
original username, and password data are not included.

### `GET /users/{anon_id}`

Public profile and its paginated active posts. Accepts `limit` and `offset`.
The response includes the public `anon_id`, `bio`, `avatar_url`,
`followers_count`, `following_count`, `posts_count`, `posts`, and pagination
fields.

### `POST /users/{anon_id}/follow`

Bearer required. Toggles the follow relationship and returns its new state.

```json
{"following": true}
```

Following yourself is rejected.

### `POST /posts/{post_id}/like`

Bearer required. Like an active post. Repeating the request does not create
another like. Returns:

```json
{"liked": true, "like_count": 4}
```

### `DELETE /posts/{post_id}/like`

Bearer required. Remove the current user's like. Returns the updated
`liked` state and `like_count`.

## Posts

### `POST /posts`

Bearer required. Create a post, reply, or repost. `content` is limited to
280 characters; `image_url` must be a URL. Replies use `parent_id`; reposts
use `repost_of_id`. A post cannot be both a reply and repost.

Regular post:

```json
{
  "content": "A short post",
  "image_url": "https://example.com/image.png"
}
```

Reply through this endpoint:

```json
{"content": "A reply", "parent_id": 123}
```

Pure repost:

```json
{"content": null, "repost_of_id": 123}
```

For the richer reply response, use `POST /posts/{post_id}/reply`.

### `POST /posts/{post_id}/reply`

Bearer required. Create a reply to a root post. Replies to replies are not
allowed. Returns the created post plus `thread_context` (`root_post_id`,
`root_anon_id`, `root_content`, and `depth`).

```json
{"content": "A reply", "image_url": null}
```

### `POST /posts/{post_id}/repost`

Bearer required. Create a pure repost or quote post.

Pure repost:

```json
{}
```

Quote:

```json
{"content": "My comment"}
```

A pure repost cannot include an image. Duplicate active pure reposts are
rejected.

### `DELETE /posts/{post_id}`

Bearer required. Soft-delete a post owned by the current user. Returns
`204 No Content`. Repeating deletion does not change the original deletion
metadata.

### `GET /posts/feed`

Bearer required. Return active posts from followed, active users, newest
first. Accepts `limit` and `offset`.

## Discovery

### `GET /trending`

Public. Return normalized hashtags linked to active posts in the last
24 hours, ranked by usage and recent activity. Accepts `limit` and `offset`.
Each item has `tag`, `usage_count`, and `last_used_at`.

### `GET /search`

Public. Search active post content and author Anon-IDs. A query beginning
with `#` performs exact normalized hashtag lookup. Accepts `q` (1–100
characters), `limit`, and `offset`.

Example:

```http
GET /api/v1/search?q=%23backend&limit=20&offset=0
```

## Reports and moderation

### `POST /reports`

Bearer required. Report exactly one active post or account. The reporter
cannot report themselves or their own post; duplicate open reports by the
same reporter for the same target are rejected.

```json
{
  "target_post_id": 123,
  "kategori": "spam",
  "alasan": "Repeated promotional content"
}
```

For an account report, use `target_user_anon_id` instead of `target_post_id`.
Do not provide both target fields.

Categories: `spam`, `ujaran_kebencian`, `pelecehan`, `konten_ilegal`,
`lainnya`. `alasan` is optional and limited to 5000 characters.

### `GET /admin/reports`

Moderator or Admin bearer token required. Lists open reports by default
(`menunggu_tinjauan` and `sedang_ditinjau`). Filter with `status`, `limit`,
and `offset`.

Report statuses: `menunggu_tinjauan`, `sedang_ditinjau`,
`ditindaklanjuti`, `ditolak`.

### `PATCH /admin/reports/{report_id}`

Moderator or Admin bearer token required. Move a pending report into review:

```json
{
  "status": "sedang_ditinjau",
  "tindakan": "tidak_ada",
  "catatan_moderator": "Review started"
}
```

Finish a reviewed report with either `ditolak` and `tidak_ada`, or
`ditindaklanjuti` and an applicable action:

| Action | Target |
| --- | --- |
| `hapus_post` | Post report |
| `suspend_akun` | Account report, or the author of a reported post |
| `hapus_post_dan_suspend` | Post report |

Final decisions record the moderator and handled timestamp and notify the
reporter.

## Notifications

### `GET /notifications`

Bearer required. List the current user's notifications. Set
`unread_only=true` to return unread items only. Accepts `limit` and `offset`.
Types: `like`, `reply`, `repost`, `follow`, `report_result`.

### `PATCH /notifications/{notification_id}`

Bearer required. Mark a notification read or unread. Only its recipient can
update it.

```json
{"is_read": true}
```

## Errors

Application errors use this shape:

```json
{
  "error": {
    "code": "POST_NOT_FOUND",
    "message": "Post tidak ditemukan",
    "details": null
  }
}
```

Common status codes are `400` for general application errors, `401` for
missing/invalid access tokens or credentials, `403` for insufficient
permissions or suspended accounts, `404` for missing resources, `409` for
conflicts, and `422` for request validation errors.
