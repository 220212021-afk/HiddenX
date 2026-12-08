"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import AppShell from "@/components/app/AppShell";
import { useSession } from "@/components/providers/SessionProvider";
import {
  api,
  type ModerationAction,
  type Page,
  type Report,
  type ReportStatus,
} from "@/lib/api";

const statusLabels: Record<ReportStatus, string> = {
  menunggu_tinjauan: "Menunggu tinjauan",
  sedang_ditinjau: "Sedang ditinjau",
  ditindaklanjuti: "Ditindaklanjuti",
  ditolak: "Ditolak",
};

const actionLabels: Record<ModerationAction, string> = {
  tidak_ada: "Tidak ada tindakan",
  hapus_post: "Hapus post",
  suspend_akun: "Suspend akun",
  hapus_post_dan_suspend: "Hapus post & suspend akun",
};

function ReportCard({ report, onChange }: { report: Report; onChange: () => void }) {
  const [action, setAction] = useState<ModerationAction>("tidak_ada");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function moderate(status: ReportStatus, tindakan: ModerationAction) {
    setBusy(true);
    setError("");
    try {
      await api<Report>(`/admin/reports/${report.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          status,
          tindakan,
          catatan_moderator: note.trim() || null,
        }),
      });
      onChange();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Laporan gagal diperbarui.");
    } finally {
      setBusy(false);
    }
  }

  const actionOptions: ModerationAction[] = report.target_post_id
    ? ["hapus_post", "suspend_akun", "hapus_post_dan_suspend"]
    : ["suspend_akun"];

  return (
    <article className="report-card">
      <div className="report-card-head">
        <div>
          <span className="eyebrow">LAPORAN #{report.id} · {report.kategori.replaceAll("_", " ")}</span>
          <h2>{report.target_post_id ? `Post #${report.target_post_id}` : `Akun internal #${report.target_user_id}`}</h2>
        </div>
        <span className={`status-badge status-${report.status}`}>{statusLabels[report.status]}</span>
      </div>
      <p className="report-reason">{report.alasan || "Tidak ada keterangan tambahan."}</p>
      <div className="report-meta">
        <span>Dikirim {new Intl.DateTimeFormat("id-ID", { dateStyle: "medium" }).format(new Date(report.created_at))}</span>
        <span>Pelapor internal #{report.reporter_id}</span>
      </div>
      {report.status === "menunggu_tinjauan" && (
        <div className="report-controls">
          <button
            className="small-primary"
            disabled={busy}
            onClick={() => moderate("sedang_ditinjau", "tidak_ada")}
          >
            {busy ? "Memproses..." : "Mulai meninjau"}
          </button>
        </div>
      )}
      {report.status === "sedang_ditinjau" && (
        <form className="moderation-form" onSubmit={(event: FormEvent) => event.preventDefault()}>
          <textarea value={note} onChange={(event) => setNote(event.target.value)} maxLength={5000} placeholder="Catatan moderator (opsional)" />
          <div className="moderation-actions">
            <button type="button" className="quiet-button" disabled={busy} onClick={() => moderate("ditolak", "tidak_ada")}>
              Tolak laporan
            </button>
            <select
              aria-label="Tindakan moderasi"
              value={action}
              onChange={(event) => setAction(event.target.value as ModerationAction)}
            >
              <option value="tidak_ada" disabled>Pilih tindakan</option>
              {actionOptions.map((option) => <option value={option} key={option}>{actionLabels[option]}</option>)}
            </select>
            <button
              type="button"
              className="small-primary"
              disabled={busy || action === "tidak_ada"}
              onClick={() => moderate("ditindaklanjuti", action)}
            >
              Tindak lanjuti
            </button>
          </div>
        </form>
      )}
      {(report.status === "ditindaklanjuti" || report.status === "ditolak") && (
        <div className="report-outcome">
          <strong>{actionLabels[report.tindakan]}</strong>
          {report.catatan_moderator && <p>{report.catatan_moderator}</p>}
        </div>
      )}
      {error && <p className="form-error" role="alert">{error}</p>}
    </article>
  );
}

function ModerationQueue() {
  const { user } = useSession();
  const [reports, setReports] = useState<Report[]>([]);
  const [nextOffset, setNextOffset] = useState<number | null>(null);
  const [statusFilter, setStatusFilter] = useState<ReportStatus | "">("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async (offset = 0, append = false) => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({ limit: "50", offset: String(offset) });
      if (statusFilter) params.set("status", statusFilter);
      const page = await api<Page<Report>>(`/admin/reports?${params}`);
      setReports((current) => append ? [...current, ...page.items] : page.items);
      setNextOffset(page.next_offset);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Antrean laporan gagal dimuat.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    if (!user || user.role === "user") return;
    let active = true;
    const params = new URLSearchParams({ limit: "50", offset: "0" });
    if (statusFilter) params.set("status", statusFilter);
    api<Page<Report>>(`/admin/reports?${params}`)
      .then((page) => {
        if (!active) return;
        setReports(page.items);
        setNextOffset(page.next_offset);
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : "Antrean laporan gagal dimuat.");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [user, statusFilter]);

  return (
    <>
      <header className="page-header">
        <div><span className="eyebrow">RUANG MODERATOR</span><h1>Antrean laporan</h1></div>
        <span className="header-decoration">⚑</span>
      </header>
      {!user ? (
        <div className="empty-state"><h2>Masuk untuk melanjutkan</h2><p>Area ini hanya tersedia untuk moderator.</p></div>
      ) : user.role === "user" ? (
        <div className="empty-state"><h2>Akses terbatas</h2><p>Antrean laporan hanya tersedia untuk moderator dan admin.</p></div>
      ) : (
        <>
          <div className="filter-row">
            <label className="filter-label" htmlFor="report-status">Status</label>
            <select
              id="report-status"
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value as ReportStatus | "")}
            >
              <option value="">Terbuka</option>
              <option value="menunggu_tinjauan">Menunggu tinjauan</option>
              <option value="sedang_ditinjau">Sedang ditinjau</option>
              <option value="ditindaklanjuti">Ditindaklanjuti</option>
              <option value="ditolak">Ditolak</option>
            </select>
            <button className="quiet-button refresh-action" onClick={() => load()}>Muat ulang ↻</button>
          </div>
          {error && <p className="notice-error" role="alert">{error}</p>}
          {loading ? (
            <div className="page-loading"><span className="spinner" /> Memuat antrean...</div>
          ) : reports.length ? (
            <div className="report-list">
              {reports.map((report) => <ReportCard key={report.id} report={report} onChange={load} />)}
            </div>
          ) : (
            <div className="empty-state"><span className="empty-mark">✓</span><h2>Antrean bersih</h2><p>Tidak ada laporan pada status ini.</p></div>
          )}
          {nextOffset !== null && !loading && (
            <button className="load-more" onClick={() => load(nextOffset, true)}>Muat laporan lainnya</button>
          )}
        </>
      )}
    </>
  );
}

export default function ModerationPage() {
  return <AppShell><ModerationQueue /></AppShell>;
}
