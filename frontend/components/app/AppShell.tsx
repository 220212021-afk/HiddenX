"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Suspense, useState } from "react";
import { useSession } from "@/components/providers/SessionProvider";

const links = [
  { href: "/", label: "Beranda", glyph: "⌂" },
  { href: "/explore", label: "Jelajahi", glyph: "⌕" },
  { href: "/notifications", label: "Notifikasi", glyph: "♧" },
];

function AppShellContent({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, ready, logout } = useSession();
  const [logoutError, setLogoutError] = useState("");

  async function handleLogout() {
    setLogoutError("");
    try {
      await logout();
      router.push("/login");
    } catch (error) {
      setLogoutError(error instanceof Error ? error.message : "Gagal keluar.");
    }
  }

  const navigation = [
    ...links,
    ...(user
      ? [{ href: `/profile/${encodeURIComponent(user.anon_id)}`, label: "Profil", glyph: "◉" }]
      : []),
    ...(user && user.role !== "user"
      ? [{ href: "/moderation", label: "Moderasi", glyph: "⚑" }]
      : []),
  ];

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <Link className="brand" href="/">
          <span className="brand-mark">H</span>
          <span>hidden<span className="brand-muted">x</span></span>
        </Link>
        <nav className="main-nav" aria-label="Navigasi utama">
          {navigation.map((item) => {
            const active =
              item.href === "/"
                ? pathname === "/"
                : pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                className={`nav-link${active ? " active" : ""}`}
                href={item.href}
                key={item.href}
              >
                <span className="nav-glyph" aria-hidden="true">{item.glyph}</span>
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
        {user ? (
          <div className="sidebar-bottom">
            <div className="sidebar-user">
              <span className="avatar">{user.anon_id.slice(0, 1).toUpperCase()}</span>
              <span className="user-label">
                <strong>{user.anon_id}</strong>
                <small>{user.role === "user" ? "Anonim, tetap terhubung" : user.role}</small>
              </span>
            </div>
            <button className="quiet-button" onClick={handleLogout}>Keluar</button>
          </div>
        ) : (
          <div className="sidebar-bottom guest-cta">
            <p>Temukan suaramu. Tanpa membuka identitasmu.</p>
            <Link href="/register" className="primary-button">Gabung Hidden X</Link>
            <Link href="/login" className="text-link">Sudah punya akun? Masuk</Link>
          </div>
        )}
      </aside>

      <main className="main-column">
        {logoutError && <p className="notice-error" role="alert">{logoutError}</p>}
        {!ready ? (
          <div className="page-loading"><span className="spinner" /> Memuat sesi...</div>
        ) : (
          children
        )}
      </main>

      <aside className="right-rail">
        <div className="rail-card privacy-card">
          <span className="eyebrow">RUANG AMAN</span>
          <h2>Jadilah dirimu, tanpa nama.</h2>
          <p>Di Hidden X, dunia melihat Anon-ID-mu—bukan identitas aslimu.</p>
          {!user && <Link className="text-link" href="/register">Pelajari lebih lanjut →</Link>}
        </div>
        <p className="rail-footer">Hidden X · Percakapan anonim yang lebih bermakna.</p>
      </aside>

      <nav className="mobile-nav" aria-label="Navigasi seluler">
        {navigation.slice(0, 4).map((item) => (
          <Link
            href={item.href}
            key={item.href}
            aria-label={item.label}
            className={pathname === item.href ? "active" : ""}
          >
            <span aria-hidden="true">{item.glyph}</span>
            <small>{item.label}</small>
          </Link>
        ))}
      </nav>
    </div>
  );
}

export default function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <Suspense
      fallback={
        <div className="app-layout">
          <main className="main-column">
            <div className="page-loading"><span className="spinner" /> Memuat...</div>
          </main>
        </div>
      }
    >
      <AppShellContent>{children}</AppShellContent>
    </Suspense>
  );
}
