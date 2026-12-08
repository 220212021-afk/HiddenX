"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { api, type Post, type User } from "@/lib/api";

const categories = [
  ["spam", "Spam"],
  ["ujaran_kebencian", "Ujaran kebencian"],
  ["pelecehan", "Pelecehan"],
  ["konten_ilegal", "Konten ilegal"],
  ["lainnya", "Lainnya"],
];

function timeAgo(value: string) {
  const minutes = Math.max(0, Math.floor((Date.now() - new Date(value).getTime()) / 60000));
  if (minutes < 1) return "baru saja";
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}j`;
  return `${Math.floor(hours / 24)}h`;
}

export default function PostCard({
  post,
  user,
  onChange,
}: {
  post: Post;
  user: User | null;
  onChange: () => void;
}) {
  const [liked, setLiked] = useState<boolean | null>(null);
  const [likeCount, setLikeCount] = useState<number | null>(null);
  const [replyOpen, setReplyOpen] = useState(false);
  const [quoteOpen, setQuoteOpen] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function toggleLike() {
    if (!user) return;
    setError("");
    try {
      const result = await api<{ liked: boolean; like_count: number }>(
        `/posts/${post.id}/like`,
        liked ? { method: "DELETE" } : { method: "POST" },
      );
      setLiked(result.liked);
      setLikeCount(result.like_count);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Gagal menyukai post.");
    }
  }

  async function submitReply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const imageUrl = String(form.get("image_url") ?? "").trim();
      await api<Post>(`/posts/${post.id}/reply`, {
        method: "POST",
        body: JSON.stringify({
          content: String(form.get("content")),
          image_url: imageUrl || null,
        }),
      });
      setReplyOpen(false);
      onChange();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Gagal membalas.");
    } finally {
      setBusy(false);
    }
  }

  async function submitRepost(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const content = String(form.get("content")).trim();
    const imageUrl = String(form.get("image_url") ?? "").trim();
    if (!content && imageUrl) {
      setError("Tambahkan komentar untuk menyertakan gambar pada repost.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await api<Post>(`/posts/${post.id}/repost`, {
        method: "POST",
        body: JSON.stringify({ content: content || null, image_url: imageUrl || null }),
      });
      setQuoteOpen(false);
      onChange();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Gagal membagikan post.");
    } finally {
      setBusy(false);
    }
  }

  async function submitReport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await api("/reports", {
        method: "POST",
        body: JSON.stringify({
          target_post_id: post.id,
          kategori: String(form.get("kategori")),
          alasan: String(form.get("alasan")) || null,
        }),
      });
      setReportOpen(false);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Gagal mengirim laporan.");
    } finally {
      setBusy(false);
    }
  }

  async function deletePost() {
    if (!window.confirm("Hapus post ini?")) return;
    setError("");
    try {
      await api<void>(`/posts/${post.id}`, { method: "DELETE" });
      onChange();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Gagal menghapus post.");
    }
  }

  return (
    <article className="post-card" id={`post-${post.id}`}>
      {post.repost_of_id && (
        <div className="repost-note"><span aria-hidden="true">↻</span> Repost · post #{post.repost_of_id}</div>
      )}
      <div className="post-row">
        <Link className="avatar post-avatar" href={`/profile/${encodeURIComponent(post.anon_id)}`}>
          {post.anon_id.slice(0, 1).toUpperCase()}
        </Link>
        <div className="post-body">
          <div className="post-meta">
            <Link className="post-author" href={`/profile/${encodeURIComponent(post.anon_id)}`}>
              {post.anon_id}
            </Link>
            <span>·</span>
            <time dateTime={post.created_at}>{timeAgo(post.created_at)}</time>
            {user?.anon_id === post.anon_id && (
              <button className="post-delete" onClick={deletePost} aria-label="Hapus post">Hapus</button>
            )}
          </div>
          {post.parent_id && <p className="reply-context">↳ Membalas post #{post.parent_id}</p>}
          {post.content && <p className="post-content">{post.content}</p>}
          {post.image_url && (
            <a className="post-image-link" href={post.image_url} target="_blank" rel="noreferrer">
              Lihat gambar ↗
            </a>
          )}
          <div className="post-actions">
            <button onClick={() => setReplyOpen((open) => !open)} disabled={!user || post.parent_id !== null} title={post.parent_id !== null ? "Balasan hanya tersedia untuk post utama" : !user ? "Masuk untuk membalas" : undefined}>
              <span aria-hidden="true">↩</span> Balas
            </button>
            <button onClick={() => setQuoteOpen((open) => !open)} disabled={!user} title={!user ? "Masuk untuk repost" : undefined}>
              <span aria-hidden="true">↻</span> Repost
            </button>
            <button className={liked ? "liked" : ""} onClick={toggleLike} disabled={!user} title={!user ? "Masuk untuk menyukai" : undefined}>
              <span aria-hidden="true">♡</span> {liked ? "Disukai" : "Suka"}
              {likeCount !== null && <span className="like-count">{likeCount}</span>}
            </button>
            {user && (
              <button className="action-report" onClick={() => setReportOpen((open) => !open)}>
                Laporkan
              </button>
            )}
          </div>
          {replyOpen && (
            <form className="inline-form" onSubmit={submitReply}>
              <textarea name="content" maxLength={280} required placeholder="Tulis balasan..." />
              <input type="url" name="image_url" placeholder="URL gambar (opsional)" />
              <button className="small-primary" disabled={busy}>Balas</button>
            </form>
          )}
          {quoteOpen && (
            <form className="inline-form" onSubmit={submitRepost}>
              <textarea name="content" maxLength={280} placeholder="Tambahkan komentar (opsional)..." />
              <input type="url" name="image_url" placeholder="URL gambar (perlu komentar)" />
              <button className="small-primary" disabled={busy}>Bagikan</button>
            </form>
          )}
          {reportOpen && (
            <form className="inline-form report-form" onSubmit={submitReport}>
              <select name="kategori" aria-label="Kategori laporan">
                {categories.map(([value, label]) => <option value={value} key={value}>{label}</option>)}
              </select>
              <textarea name="alasan" maxLength={5000} placeholder="Ceritakan masalahnya (opsional)" />
              <button className="small-primary" disabled={busy}>Kirim laporan</button>
            </form>
          )}
          {error && <p className="form-error" role="alert">{error}</p>}
        </div>
      </div>
    </article>
  );
}

export function PostList({
  posts,
  user,
  onChange,
  emptyTitle = "Belum ada post",
  emptyMessage = "Mulai percakapanmu dengan membuat post pertama.",
}: {
  posts: Post[];
  user: User | null;
  onChange: () => void;
  emptyTitle?: string;
  emptyMessage?: string;
}) {
  if (posts.length === 0) {
    return (
      <div className="empty-state">
        <span className="empty-mark">✳</span>
        <h2>{emptyTitle}</h2>
        <p>{emptyMessage}</p>
      </div>
    );
  }
  return (
    <div className="post-list">
      {posts.map((post) => <PostCard key={post.id} post={post} user={user} onChange={onChange} />)}
    </div>
  );
}
