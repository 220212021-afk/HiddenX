"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import AppShell from "@/components/app/AppShell";
import { useSession } from "@/components/providers/SessionProvider";
import { api, type Notification, type Page } from "@/lib/api";

const typeLabels: Record<Notification["type"], string> = {
  like: "Seseorang menyukai post-mu",
  reply: "Kamu mendapat balasan",
  repost: "Post-mu dibagikan ulang",
  follow: "Kamu mendapat pengikut baru",
  report_result: "Ada hasil dari laporanmu",
};

function Notifications() {
  const { user } = useSession();
  const [items, setItems] = useState<Notification[]>([]);
  const [nextOffset, setNextOffset] = useState<number | null>(null);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async (offset = 0, append = false) => {
    setLoading(true);
    setError("");
    try {
      const page = await api<Page<Notification>>(
        `/notifications?unread_only=${unreadOnly}&limit=50&offset=${offset}`,
      );
      setItems((current) => append ? [...current, ...page.items] : page.items);
      setNextOffset(page.next_offset);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Notifikasi tidak dapat dimuat.");
    } finally {
      setLoading(false);
    }
  }, [unreadOnly]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    api<Page<Notification>>(
      `/notifications?unread_only=${unreadOnly}&limit=50&offset=0`,
    )
      .then((page) => {
        if (!active) return;
        setItems(page.items);
        setNextOffset(page.next_offset);
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : "Notifikasi tidak dapat dimuat.");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [user, unreadOnly]);

  async function markRead(notification: Notification) {
    setError("");
    try {
      const updated = await api<Notification>(`/notifications/${notification.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_read: !notification.is_read }),
      });
      setItems((current) => current.map((item) => item.id === updated.id ? updated : item));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Status notifikasi gagal diperbarui.");
    }
  }

  return (
    <>
      <header className="page-header">
        <div><span className="eyebrow">TETAP TERHUBUNG</span><h1>Notifikasi</h1></div>
        <span className="header-decoration">♧</span>
      </header>
      {!user ? (
        <div className="empty-state"><span className="empty-mark">♧</span><h2>Masuk untuk melihat notifikasi</h2><p>Aktivitas di Hidden X akan muncul di sini.</p><Link className="primary-button" href="/login">Masuk</Link></div>
      ) : (
        <>
          <div className="filter-row">
            <button className={!unreadOnly ? "filter-pill active" : "filter-pill"} onClick={() => setUnreadOnly(false)}>Semua</button>
            <button className={unreadOnly ? "filter-pill active" : "filter-pill"} onClick={() => setUnreadOnly(true)}>Belum dibaca</button>
            <button className="quiet-button refresh-action" onClick={() => load()}>Muat ulang ↻</button>
          </div>
          {error && <p className="notice-error" role="alert">{error}</p>}
          {loading ? (
            <div className="page-loading"><span className="spinner" /> Memuat notifikasi...</div>
          ) : items.length ? (
            <div className="notification-list">
              {items.map((item) => (
                <article className={`notification-item${item.is_read ? "" : " unread"}`} key={item.id}>
                  <span className="notification-icon">{item.type === "like" ? "♡" : item.type === "follow" ? "＋" : item.type === "report_result" ? "✓" : "↩"}</span>
                  <div className="notification-copy">
                    <strong>{item.message || typeLabels[item.type]}</strong>
                    <span>{new Intl.DateTimeFormat("id-ID", { dateStyle: "medium", timeStyle: "short" }).format(new Date(item.created_at))}</span>
                    {item.post_id && <span>Post #{item.post_id}</span>}
                  </div>
                  <button className="quiet-button read-toggle" onClick={() => markRead(item)}>
                    {item.is_read ? "Tandai belum dibaca" : "Tandai dibaca"}
                  </button>
                </article>
              ))}
            </div>
          ) : (
            <div className="empty-state"><span className="empty-mark">✳</span><h2>{unreadOnly ? "Kamu sudah mengikuti semuanya" : "Belum ada notifikasi"}</h2><p>Notifikasi aktivitasmu akan muncul di sini.</p></div>
          )}
          {nextOffset !== null && !loading && (
            <button className="load-more" onClick={() => load(nextOffset, true)}>Muat notifikasi lainnya</button>
          )}
        </>
      )}
    </>
  );
}

export default function NotificationsPage() {
  return <AppShell><Notifications /></AppShell>;
}
