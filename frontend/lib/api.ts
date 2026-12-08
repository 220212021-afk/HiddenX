export type TokenOut = {
  access_token: string;
  refresh_token: string;
  token_type: "bearer";
  expires_in: number;
};

export type User = {
  anon_id: string;
  bio: string | null;
  avatar_url: string | null;
  role: "user" | "moderator" | "admin";
  status: "aktif" | "suspend";
  created_at: string;
};

export type Post = {
  id: number;
  anon_id: string;
  content: string | null;
  image_url: string | null;
  parent_id: number | null;
  repost_of_id: number | null;
  created_at: string;
};

export type Page<T> = {
  items: T[];
  limit: number;
  offset: number;
  has_more: boolean;
  next_offset: number | null;
};

export type PublicProfile = {
  anon_id: string;
  bio: string | null;
  avatar_url: string | null;
  followers_count: number;
  following_count: number;
  posts_count: number;
  posts: Post[];
  limit: number;
  offset: number;
  has_more: boolean;
  next_offset: number | null;
};

export type Notification = {
  id: number;
  recipient_id: number;
  actor_id: number | null;
  type: "like" | "reply" | "repost" | "follow" | "report_result";
  post_id: number | null;
  report_id: number | null;
  message: string | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
};

export type Trending = {
  tag: string;
  usage_count: number;
  last_used_at: string;
};

export type ReportStatus =
  | "menunggu_tinjauan"
  | "sedang_ditinjau"
  | "ditindaklanjuti"
  | "ditolak";

export type ModerationAction =
  | "tidak_ada"
  | "hapus_post"
  | "suspend_akun"
  | "hapus_post_dan_suspend";

export type Report = {
  id: number;
  reporter_id: number;
  target_post_id: number | null;
  target_user_id: number | null;
  kategori: string;
  alasan: string | null;
  status: ReportStatus;
  tindakan: ModerationAction;
  catatan_moderator: string | null;
  handled_by: number | null;
  handled_at: string | null;
  created_at: string;
  updated_at: string;
};

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const API_BASE = "/api/v1";
const SESSION_KEY = "hiddenx.session";

function readSession(): TokenOut | null {
  if (typeof window === "undefined") return null;
  const raw = window.sessionStorage.getItem(SESSION_KEY);
  if (!raw) return null;

  try {
    return JSON.parse(raw) as TokenOut;
  } catch {
    window.sessionStorage.removeItem(SESSION_KEY);
    return null;
  }
}

export function saveSession(session: TokenOut) {
  window.sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
}

export function clearSession() {
  if (typeof window !== "undefined") {
    window.sessionStorage.removeItem(SESSION_KEY);
  }
}

async function parseResponse<T>(response: Response): Promise<T> {
  if (response.status === 204) return undefined as T;
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const errorBody = body as {
      error?: { code?: string; message?: string };
      detail?: string | { msg?: string }[];
    } | null;
    const detail = Array.isArray(errorBody?.detail)
      ? errorBody.detail.map((item) => item.msg).filter(Boolean).join(", ")
      : errorBody?.detail;
    throw new ApiError(
      errorBody?.error?.message ?? detail ?? `Request failed (${response.status})`,
      response.status,
      errorBody?.error?.code,
    );
  }
  return body as T;
}

async function refreshSession(session: TokenOut): Promise<TokenOut> {
  const response = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: session.refresh_token }),
  });
  const refreshed = await parseResponse<TokenOut>(response);
  saveSession(refreshed);
  return refreshed;
}

export async function api<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const session = readSession();
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (session?.access_token) {
    headers.set("Authorization", `Bearer ${session.access_token}`);
  }

  const send = (requestHeaders: Headers, requestInit = init) =>
    fetch(`${API_BASE}${path}`, { ...requestInit, headers: requestHeaders });
  let response = await send(headers);

  if (session && response.status === 401) {
    const body = await response.clone().json().catch(() => null);
    const code = (body as { error?: { code?: string } } | null)?.error?.code;
    if (code === "TOKEN_EXPIRED") {
      try {
        const refreshed = await refreshSession(session);
        headers.set("Authorization", `Bearer ${refreshed.access_token}`);
        const retryInit =
          path === "/auth/logout" && typeof init.body === "string"
            ? {
                ...init,
                body: JSON.stringify({
                  ...JSON.parse(init.body),
                  refresh_token: refreshed.refresh_token,
                }),
              }
            : init;
        response = await send(headers, retryInit);
      } catch (cause) {
        if (cause instanceof ApiError && (cause.status === 400 || cause.status === 401)) {
          clearSession();
          window.dispatchEvent(new Event("hiddenx:session-expired"));
          throw new ApiError("Your session expired. Sign in again.", 401, "TOKEN_EXPIRED");
        }
        throw cause;
      }
    }
  }

  return parseResponse<T>(response);
}

export function signIn(email: string, password: string) {
  return api<TokenOut>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function signUp(email: string, username: string, password: string) {
  return api<User>("/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, username, password }),
  });
}

export function signOut(refresh_token: string) {
  return api<void>("/auth/logout", {
    method: "POST",
    body: JSON.stringify({ refresh_token }),
  });
}

export function getStoredSession() {
  return readSession();
}
