"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import AppShell from "@/components/app/AppShell";
import { PostList } from "@/components/app/PostCard";
import { useSession } from "@/components/providers/SessionProvider";
import { ApiError, api, type Page, type Post } from "@/lib/api";

function HomeFeed() {
  const { user } = useSession();
  const [posts, setPosts] = useState<Post[]>([]);
  const [nextOffset, setNextOffset] = useState<number | null>(null);
  const [loading, setLoading] = useState(Boolean(user));
  const [error, setError] = useState("");
  const [posting, setPosting] = useState(false);

  const loadFeed = useCallback(async (offset = 0, append = false) => {
    if (!user) {
      setPosts([]);
      setNextOffset(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const page = await api<Page<Post>>(`/posts/feed?limit=20&offset=${offset}`);
      setPosts((current) => append ? [...current, ...page.items] : page.items);
      setNextOffset(page.next_offset);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Tidak dapat memuat feed.");
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    api<Page<Post>>("/posts/feed?limit=20&offset=0")
      .then((page) => {
        if (!active) return;
        setPosts(page.items);
        setNextOffset(page.next_offset);
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : "Tidak dapat memuat feed.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [user]);

  async function createPost(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const content = String(form.get("content")).trim();
    const imageUrl = String(form.get("image_url")).trim();
    if (!content) {
      setError("Tulis sesuatu sebelum mengirim post.");
      return;
    }
    setPosting(true);
    setError("");
    try {
      await api<Post>("/posts", {
        method: "POST",
        body: JSON.stringify({
          content: content || null,
          image_url: imageUrl || null,
        }),
      });
      formElement.reset();
      await loadFeed();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Post gagal dibuat.");
    } finally {
      setPosting(false);
    }
  }

  return (
    <>
      <header className="page-header">
        <div>
          <span className="eyebrow">RUANG KAMU</span>
          <h1>Beranda</h1>
        </div>
        <span className="header-decoration">✳</span>
      </header>
      {user ? (
        <form className="composer" onSubmit={createPost}>
          <span className="avatar">{user.anon_id.slice(0, 1).toUpperCase()}</span>
          <div className="composer-content">
            <textarea name="content" maxLength={280} placeholder="Apa yang sedang kamu pikirkan?" />
            <div className="composer-footer">
              <input
                type="url"
                name="image_url"
                aria-label="URL gambar"
                placeholder="Tambahkan URL gambar (opsional)"
              />
              <span className="character-limit">Maks. 280 karakter</span>
              <button className="primary-button" disabled={posting}>
                {posting ? "Mengirim..." : "Post"}
              </button>
            </div>
          </div>
        </form>
      ) : (
        <section className="welcome-card">
          <div className="welcome-symbol">H</div>
          <div>
            <span className="eyebrow">SELAMAT DATANG DI HIDDEN X</span>
            <h2>Suaramu punya tempat.</h2>
            <p>Ikuti akun yang kamu suka dan temukan percakapan yang berarti.</p>
            <div className="welcome-actions">
              <Link href="/register" className="primary-button">Buat akun</Link>
              <Link href="/login" className="secondary-button">Masuk</Link>
            </div>
          </div>
        </section>
      )}
      <div className="feed-heading">
        <div>
          <span className="eyebrow">DARI YANG KAMU IKUTI</span>
          <h2>Feed terbaru</h2>
        </div>
        <button className="icon-button" onClick={() => loadFeed()} aria-label="Muat ulang feed">↻</button>
      </div>
      {error && <p className="notice-error" role="alert">{error}</p>}
      {loading ? (
        <div className="page-loading"><span className="spinner" /> Memuat percakapan...</div>
      ) : (
        <PostList
          posts={user ? posts : []}
          user={user}
          onChange={() => loadFeed()}
          emptyTitle={user ? "Feed-mu masih sunyi" : "Belum ada yang ditampilkan"}
          emptyMessage={
            user
              ? "Ikuti profil lain untuk melihat post terbaru di sini. Jelajahi percakapan publik untuk menemukan akun."
              : "Masuk untuk melihat feed dari akun yang kamu ikuti, atau jelajahi percakapan publik."
          }
        />
      )}
      {user && posts.length === 0 && !loading && (
        <div className="empty-links"><Link href="/explore" className="text-link">Jelajahi Hidden X →</Link></div>
      )}
      {nextOffset !== null && !loading && (
        <button className="load-more" onClick={() => loadFeed(nextOffset, true)}>Muat post lainnya</button>
      )}
    </>
  );
}

export default function HomePage() {
  return <AppShell><HomeFeed /></AppShell>;
}
