"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import AppShell from "@/components/app/AppShell";
import { PostList } from "@/components/app/PostCard";
import { useSession } from "@/components/providers/SessionProvider";
import { api, type PublicProfile } from "@/lib/api";

function PublicProfilePage() {
  const { anonId: routeAnonId } = useParams<{ anonId: string }>();
  const anonId = routeAnonId;
  const { user } = useSession();
  const [profile, setProfile] = useState<PublicProfile | null>(null);
  const [nextOffset, setNextOffset] = useState<number | null>(null);
  const [following, setFollowing] = useState<boolean | null>(null);
  const [reportOpen, setReportOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadProfile = useCallback(async (offset = 0, append = false) => {
    setLoading(true);
    setError("");
    try {
      const page = await api<PublicProfile>(
        `/users/${encodeURIComponent(anonId)}?limit=20&offset=${offset}`,
      );
      setProfile((current) =>
        append && current
          ? { ...page, posts: [...current.posts, ...page.posts] }
          : page,
      );
      setNextOffset(page.next_offset);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Profil tidak dapat dimuat.");
    } finally {
      setLoading(false);
    }
  }, [anonId]);

  useEffect(() => {
    let active = true;
    api<PublicProfile>(`/users/${encodeURIComponent(anonId)}?limit=20&offset=0`)
      .then((page) => {
        if (!active) return;
        setProfile(page);
        setNextOffset(page.next_offset);
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : "Profil tidak dapat dimuat.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [anonId]);

  async function toggleFollow() {
    setError("");
    try {
      const result = await api<{ following: boolean }>(
        `/users/${encodeURIComponent(anonId)}/follow`,
        { method: "POST" },
      );
      setFollowing(result.following);
      await loadProfile();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Aksi follow gagal.");
    }
  }

  async function reportUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setError("");
    try {
      await api("/reports", {
        method: "POST",
        body: JSON.stringify({
          target_user_anon_id: anonId,
          kategori: String(form.get("kategori")),
          alasan: String(form.get("alasan")) || null,
        }),
      });
      setReportOpen(false);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Gagal mengirim laporan.");
    }
  }

  const ownProfile = user?.anon_id === anonId;

  return (
    <>
      <header className="page-header profile-page-header">
        <div><span className="eyebrow">IDENTITAS PUBLIK</span><h1>Profil</h1></div>
        <Link href="/" className="back-link">← Beranda</Link>
      </header>
      {error && <p className="notice-error" role="alert">{error}</p>}
      {loading && !profile ? (
        <div className="page-loading"><span className="spinner" /> Memuat profil...</div>
      ) : profile ? (
        <>
          <section className="profile-hero">
            <div className="profile-cover" />
            <div className="profile-details">
              <span className="avatar profile-avatar">{profile.anon_id.slice(0, 1).toUpperCase()}</span>
              <div className="profile-heading">
                <h2>{profile.anon_id}</h2>
                <span className="profile-since">Identitas publik Hidden X</span>
              </div>
              {!ownProfile && user && (
                <button className={following ? "secondary-button" : "primary-button"} onClick={toggleFollow}>
                  {following === true ? "Mengikuti" : following === false ? "Ikuti" : "Ikuti / berhenti ikuti"}
                </button>
              )}
              {!ownProfile && user && (
                <button className="quiet-button" onClick={() => setReportOpen((open) => !open)}>Laporkan akun</button>
              )}
            </div>
            <p className="profile-bio">{profile.bio || "Belum ada bio. Sebuah ruang untuk menjadi diri sendiri."}</p>
            <div className="profile-stats">
              <span><strong>{profile.posts_count}</strong> post</span>
              <span><strong>{profile.following_count}</strong> mengikuti</span>
              <span><strong>{profile.followers_count}</strong> pengikut</span>
            </div>
          </section>
          {reportOpen && (
            <form className="inline-form profile-report-form" onSubmit={reportUser}>
              <select name="kategori" aria-label="Kategori laporan">
                <option value="spam">Spam</option>
                <option value="ujaran_kebencian">Ujaran kebencian</option>
                <option value="pelecehan">Pelecehan</option>
                <option value="konten_ilegal">Konten ilegal</option>
                <option value="lainnya">Lainnya</option>
              </select>
              <textarea name="alasan" maxLength={5000} placeholder="Jelaskan masalahnya (opsional)" />
              <button className="small-primary">Kirim laporan</button>
            </form>
          )}
          <div className="feed-heading profile-post-heading">
            <div><span className="eyebrow">KARYA PUBLIK</span><h2>Post</h2></div>
          </div>
          <PostList
            posts={profile.posts}
            user={user}
            onChange={() => loadProfile()}
            emptyTitle="Belum ada post"
            emptyMessage="Saat ada post baru, post tersebut akan muncul di sini."
          />
          {nextOffset !== null && (
            <button className="load-more" disabled={loading} onClick={() => loadProfile(nextOffset, true)}>
              {loading ? "Memuat..." : "Muat post lainnya"}
            </button>
          )}
        </>
      ) : null}
    </>
  );
}

export default function ProfilePage() {
  return <AppShell><PublicProfilePage /></AppShell>;
}
