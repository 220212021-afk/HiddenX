"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import AppShell from "@/components/app/AppShell";
import { PostList } from "@/components/app/PostCard";
import { useSession } from "@/components/providers/SessionProvider";
import { api, type Page, type Post, type Trending } from "@/lib/api";

function Explore() {
  const { user } = useSession();
  const [trending, setTrending] = useState<Trending[]>([]);
  const [trendingOffset, setTrendingOffset] = useState<number | null>(null);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Post[]>([]);
  const [searchOffset, setSearchOffset] = useState<number | null>(null);
  const [searched, setSearched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Page<Trending>>("/trending?limit=8&offset=0")
      .then((page) => {
        setTrending(page.items);
        setTrendingOffset(page.next_offset);
      })
      .catch((cause: unknown) =>
        setError(cause instanceof Error ? cause.message : "Gagal memuat topik populer."),
      );
  }, []);

  const search = useCallback(async (term: string, offset = 0, append = false) => {
    if (!term.trim()) return;
    setLoading(true);
    setError("");
    setSearched(true);
    try {
      const params = new URLSearchParams({ q: term.trim(), limit: "20", offset: String(offset) });
      const page = await api<Page<Post>>(`/search?${params}`);
      setResults((current) => append ? [...current, ...page.items] : page.items);
      setSearchOffset(page.next_offset);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Pencarian gagal.");
    } finally {
      setLoading(false);
    }
  }, []);

  function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void search(query);
  }

  async function loadMoreTrending() {
    if (trendingOffset === null) return;
    try {
      const page = await api<Page<Trending>>(`/trending?limit=8&offset=${trendingOffset}`);
      setTrending((current) => [...current, ...page.items]);
      setTrendingOffset(page.next_offset);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Gagal memuat topik populer.");
    }
  }

  return (
    <>
      <header className="page-header">
        <div><span className="eyebrow">TEMUKAN YANG BARU</span><h1>Jelajahi</h1></div>
        <span className="header-decoration">⌕</span>
      </header>
      <form className="search-form" onSubmit={submitSearch}>
        <span aria-hidden="true">⌕</span>
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          maxLength={100}
          aria-label="Cari post atau Anon-ID"
          placeholder="Cari post, Anon-ID, atau #hashtag"
          required
        />
        <button className="primary-button">Cari</button>
      </form>
      {error && <p className="notice-error" role="alert">{error}</p>}
      {searched ? (
        <section className="explore-results">
          <div className="section-title"><span className="eyebrow">HASIL PENCARIAN</span><h2>“{query}”</h2></div>
          {loading ? (
            <div className="page-loading"><span className="spinner" /> Mencari...</div>
          ) : (
            <PostList
              posts={results}
              user={user}
              onChange={() => search(query)}
              emptyTitle="Tidak ada hasil"
              emptyMessage="Coba kata kunci atau hashtag lain."
            />
          )}
          {searchOffset !== null && !loading && (
            <button className="load-more" onClick={() => search(query, searchOffset, true)}>
              Muat hasil lainnya
            </button>
          )}
        </section>
      ) : (
        <>
          <section className="trending-section">
            <div className="section-title">
              <span className="eyebrow">YANG SEDANG RAMAI · 24 JAM</span>
              <h2>Topik populer</h2>
            </div>
            {trending.length ? (
              <div className="trending-list">
                {trending.map((item, index) => {
                  const tag = item.tag.startsWith("#") ? item.tag : `#${item.tag}`;
                  return (
                    <button className="trending-item" key={item.tag} onClick={() => { setQuery(tag); void search(tag); }}>
                      <span className="trend-index">0{index + 1}</span>
                      <span className="trend-copy"><strong>{tag}</strong><small>{item.usage_count} post · 24 jam terakhir</small></span>
                      <span className="trend-arrow">↗</span>
                    </button>
                  );
                })}
              </div>
            ) : (
              <div className="muted-panel">Belum ada hashtag yang sedang ramai. Percakapan baru segera muncul di sini.</div>
            )}
            {trendingOffset !== null && (
              <button className="load-more" onClick={loadMoreTrending}>Topik lainnya</button>
            )}
          </section>
          <section className="search-hint">
            <span className="hint-mark">#</span>
            <div><strong>Temukan percakapanmu</strong><p>Cari Anon-ID, frasa dalam post, atau hashtag untuk menjelajah lebih jauh.</p></div>
          </section>
        </>
      )}
    </>
  );
}

export default function ExplorePage() {
  return <AppShell><Explore /></AppShell>;
}
