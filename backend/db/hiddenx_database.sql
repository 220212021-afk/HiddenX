-- ============================================================================
-- Hidden X - Complete PostgreSQL Database Schema (Single File)
-- Mengacu pada SRS Hidden X (Bab 4, 5, 7.2.3, 8, 10, 11) & app/models/
-- Kompatibel dengan: psql, pgAdmin Query Tool, DBeaver, DataGrip (PostgreSQL 14+)
-- ============================================================================

BEGIN;

-- ============================================================================
-- 1. EKSTENSI & TIPE ENUM
-- ============================================================================

-- Ekstensi untuk pencarian substring cepat (ILIKE) pada Anon-ID & konten post (FR-14)
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Peran pengguna (Bab 3.3 & 8.1)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'user_role') THEN
        CREATE TYPE user_role AS ENUM ('user', 'moderator', 'admin');
    END IF;
END
$$;

-- Status akun pengguna (Bab 8.1)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'user_status') THEN
        CREATE TYPE user_status AS ENUM ('aktif', 'suspend');
    END IF;
END
$$;

-- Kategori laporan pelanggaran (FR-15 / UC-10)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'report_category') THEN
        CREATE TYPE report_category AS ENUM (
            'spam',
            'ujaran_kebencian',
            'pelecehan',
            'konten_ilegal',
            'lainnya'
        );
    END IF;
END
$$;

-- Alur status laporan moderasi (Bab 4.4 / FR-16)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'report_status') THEN
        CREATE TYPE report_status AS ENUM (
            'menunggu_tinjauan',
            'sedang_ditinjau',
            'ditindaklanjuti',
            'ditolak'
        );
    END IF;
END
$$;

-- Tindakan moderasi oleh Moderator/Admin (FR-16)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'moderation_action') THEN
        CREATE TYPE moderation_action AS ENUM (
            'tidak_ada',
            'hapus_post',
            'suspend_akun',
            'hapus_post_dan_suspend'
        );
    END IF;
END
$$;

-- Jenis notifikasi sistem (FR-17)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'notification_type') THEN
        CREATE TYPE notification_type AS ENUM (
            'like',
            'reply',
            'repost',
            'follow',
            'report_result'
        );
    END IF;
END
$$;

-- ============================================================================
-- 2. TABEL RELASIONAL
-- ============================================================================

-- 2.1 users (FR-01, FR-02, FR-12, NFR-01, NFR-08)
CREATE TABLE IF NOT EXISTS users (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    anon_id             VARCHAR(50) NOT NULL UNIQUE,
    email_enc           TEXT NOT NULL,
    email_hash          CHAR(64) NOT NULL UNIQUE,
    username_asli_enc   TEXT NOT NULL,
    password_hash       TEXT NOT NULL,
    role                user_role NOT NULL DEFAULT 'user',
    status              user_status NOT NULL DEFAULT 'aktif',
    bio                 VARCHAR(160),
    avatar_url          TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_users_anon_id_format
        CHECK (anon_id ~ '^[a-zA-Z0-9_]{3,50}$'),
    CONSTRAINT chk_users_email_hash_hex
        CHECK (email_hash ~ '^[a-fA-F0-9]{64}$')
);

COMMENT ON TABLE users IS 'Akun pengguna Hidden X dengan pemisahan alias publik (anon_id) dan identitas asli terenkripsi (NFR-01, NFR-08).';
COMMENT ON COLUMN users.anon_id IS 'Alias publik unik pengguna yang tampil ke publik (mis. kabut_senja92).';
COMMENT ON COLUMN users.email_enc IS 'Email terenkripsi Fernet (NFR-01). Tidak pernah dikirim ke API publik.';
COMMENT ON COLUMN users.email_hash IS 'HMAC-SHA256 hex digest dari email ter-normalisasi untuk lookup login & keunikan.';
COMMENT ON COLUMN users.username_asli_enc IS 'Username asli terenkripsi (NFR-01). Hanya dapat didekripsi internal untuk moderasi/hukum.';

-- 2.2 refresh_tokens (FR-02, FR-03, FR-04, NFR-02)
CREATE TABLE IF NOT EXISTS refresh_tokens (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash      CHAR(64) NOT NULL UNIQUE,
    expires_at      TIMESTAMPTZ NOT NULL,
    revoked_at      TIMESTAMPTZ,
    replaced_by_id  BIGINT REFERENCES refresh_tokens(id) ON DELETE SET NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_refresh_tokens_hash_hex
        CHECK (token_hash ~ '^[a-fA-F0-9]{64}$')
);

COMMENT ON TABLE refresh_tokens IS 'Daftar refresh token JWT (hash SHA-256) untuk /auth/refresh dan /auth/logout.';

-- 2.3 posts (FR-05, FR-06, FR-08, FR-09)
CREATE TABLE IF NOT EXISTS posts (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content         VARCHAR(280),
    image_url       TEXT,
    parent_id       BIGINT REFERENCES posts(id) ON DELETE CASCADE,
    repost_of_id    BIGINT REFERENCES posts(id) ON DELETE CASCADE,
    deleted_at      TIMESTAMPTZ,
    deleted_by      BIGINT REFERENCES users(id) ON DELETE SET NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_posts_content_length
        CHECK (content IS NULL OR char_length(content) <= 280),
    CONSTRAINT chk_posts_content_required_unless_pure_repost
        CHECK (
            (repost_of_id IS NOT NULL AND parent_id IS NULL)
            OR (content IS NOT NULL AND char_length(btrim(content)) > 0)
        ),
    CONSTRAINT chk_posts_no_self_parent
        CHECK (parent_id IS NULL OR parent_id <> id),
    CONSTRAINT chk_posts_no_self_repost
        CHECK (repost_of_id IS NULL OR repost_of_id <> id)
);

COMMENT ON TABLE posts IS 'Post microblogging anonim maks. 280 karakter, mendukung reply berulir dan repost/quote post.';

-- 2.4 follows (FR-10, FR-11)
CREATE TABLE IF NOT EXISTS follows (
    follower_id     BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    followed_id     BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    PRIMARY KEY (follower_id, followed_id),
    CONSTRAINT chk_follows_no_self_follow CHECK (follower_id <> followed_id)
);

COMMENT ON TABLE follows IS 'Relasi mengikuti antar pengguna (FR-10, FR-11).';

-- 2.5 likes (FR-07)
CREATE TABLE IF NOT EXISTS likes (
    user_id         BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    post_id         BIGINT NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    PRIMARY KEY (user_id, post_id)
);

COMMENT ON TABLE likes IS 'Menyimpan status like pengguna terhadap post (FR-07).';

-- 2.6 hashtags & post_hashtags (FR-13, FR-14)
CREATE TABLE IF NOT EXISTS hashtags (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tag             VARCHAR(100) NOT NULL UNIQUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_hashtags_normalized
        CHECK (tag = lower(tag) AND char_length(btrim(tag)) > 0 AND tag !~ '\s')
);

CREATE TABLE IF NOT EXISTS post_hashtags (
    post_id         BIGINT NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    hashtag_id      BIGINT NOT NULL REFERENCES hashtags(id) ON DELETE CASCADE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    PRIMARY KEY (post_id, hashtag_id)
);

COMMENT ON TABLE hashtags IS 'Daftar hashtag unik huruf kecil tanpa awalan # (FR-13, FR-14).';
COMMENT ON TABLE post_hashtags IS 'Tabel penghubung post dengan hashtag beserta timestamp untuk trending 24 jam.';

-- 2.7 reports (FR-15, FR-16, UC-10, UC-11)
CREATE TABLE IF NOT EXISTS reports (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    reporter_id         BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    target_post_id      BIGINT REFERENCES posts(id) ON DELETE SET NULL,
    target_user_id      BIGINT REFERENCES users(id) ON DELETE SET NULL,
    kategori            report_category NOT NULL,
    alasan              TEXT,
    status              report_status NOT NULL DEFAULT 'menunggu_tinjauan',
    tindakan            moderation_action NOT NULL DEFAULT 'tidak_ada',
    catatan_moderator   TEXT,
    handled_by          BIGINT REFERENCES users(id) ON DELETE SET NULL,
    handled_at          TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_reports_has_target
        CHECK (target_post_id IS NOT NULL OR target_user_id IS NOT NULL)
);

COMMENT ON TABLE reports IS 'Laporan pelanggaran post/akun dan tindak lanjut oleh Moderator/Admin (FR-15, FR-16).';

-- 2.8 notifications (FR-17)
CREATE TABLE IF NOT EXISTS notifications (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    recipient_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    actor_id        BIGINT REFERENCES users(id) ON DELETE SET NULL,
    type            notification_type NOT NULL,
    post_id         BIGINT REFERENCES posts(id) ON DELETE CASCADE,
    report_id       BIGINT REFERENCES reports(id) ON DELETE CASCADE,
    message         TEXT,
    is_read         BOOLEAN NOT NULL DEFAULT FALSE,
    read_at         TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE notifications IS 'Notifikasi pengguna untuk interaksi sosial dan hasil laporan moderasi (FR-17).';

-- ============================================================================
-- 3. INDEKS PERFORMA
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_users_role_status
    ON users (role, status);

CREATE INDEX IF NOT EXISTS idx_users_anon_id_trgm
    ON users USING GIN (anon_id gin_trgm_ops);

CREATE INDEX IF NOT EXISTS idx_refresh_tokens_active_user
    ON refresh_tokens (user_id, expires_at)
    WHERE revoked_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_posts_user_created_active
    ON posts (user_id, created_at DESC)
    WHERE deleted_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_posts_created_active
    ON posts (created_at DESC)
    WHERE deleted_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_posts_parent_active
    ON posts (parent_id, created_at ASC)
    WHERE parent_id IS NOT NULL AND deleted_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_posts_repost_of_active
    ON posts (repost_of_id, created_at DESC)
    WHERE repost_of_id IS NOT NULL AND deleted_at IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_posts_pure_repost_active
    ON posts (user_id, repost_of_id)
    WHERE repost_of_id IS NOT NULL AND content IS NULL AND deleted_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_posts_content_fts
    ON posts USING GIN (to_tsvector('simple', coalesce(content, '')))
    WHERE deleted_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_posts_content_trgm
    ON posts USING GIN (content gin_trgm_ops)
    WHERE deleted_at IS NULL AND content IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_follows_followed_id
    ON follows (followed_id, follower_id);

CREATE INDEX IF NOT EXISTS idx_likes_post_id
    ON likes (post_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_hashtags_tag_trgm
    ON hashtags USING GIN (tag gin_trgm_ops);

CREATE INDEX IF NOT EXISTS idx_post_hashtags_trending
    ON post_hashtags (created_at DESC, hashtag_id);

CREATE INDEX IF NOT EXISTS idx_post_hashtags_hashtag_created
    ON post_hashtags (hashtag_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_reports_status_created
    ON reports (status, created_at ASC);

CREATE INDEX IF NOT EXISTS idx_reports_reporter
    ON reports (reporter_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_reports_target_post
    ON reports (target_post_id)
    WHERE target_post_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_reports_target_user
    ON reports (target_user_id)
    WHERE target_user_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_notifications_recipient_unread
    ON notifications (recipient_id, is_read, created_at DESC);

-- ============================================================================
-- 4. FUNGSI, TRIGGER & VIEW
-- ============================================================================

-- 4.1 Auto-update updated_at
CREATE OR REPLACE FUNCTION fn_set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_users_updated_at ON users;
CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW
    EXECUTE FUNCTION fn_set_updated_at();

DROP TRIGGER IF EXISTS trg_posts_updated_at ON posts;
CREATE TRIGGER trg_posts_updated_at
    BEFORE UPDATE ON posts
    FOR EACH ROW
    EXECUTE FUNCTION fn_set_updated_at();

DROP TRIGGER IF EXISTS trg_reports_updated_at ON reports;
CREATE TRIGGER trg_reports_updated_at
    BEFORE UPDATE ON reports
    FOR EACH ROW
    EXECUTE FUNCTION fn_set_updated_at();

-- 4.2 Validasi transisi status laporan moderasi (Bab 4.4)
CREATE OR REPLACE FUNCTION fn_validate_report_transition()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.status = OLD.status THEN
        RETURN NEW;
    END IF;

    IF OLD.status = 'menunggu_tinjauan' AND NEW.status IN ('sedang_ditinjau', 'ditindaklanjuti', 'ditolak') THEN
        NULL;
    ELSIF OLD.status = 'sedang_ditinjau' AND NEW.status IN ('ditindaklanjuti', 'ditolak') THEN
        NULL;
    ELSE
        RAISE EXCEPTION 'Transisi status laporan tidak valid: % -> %', OLD.status, NEW.status
            USING ERRCODE = 'check_violation';
    END IF;

    IF NEW.status IN ('ditindaklanjuti', 'ditolak') THEN
        IF NEW.handled_by IS NULL THEN
            RAISE EXCEPTION 'handled_by wajib diisi saat menyelesaikan laporan (%).', NEW.status
                USING ERRCODE = 'not_null_violation';
        END IF;
        NEW.handled_at := COALESCE(NEW.handled_at, NOW());
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_reports_validate_transition ON reports;
CREATE TRIGGER trg_reports_validate_transition
    BEFORE UPDATE OF status ON reports
    FOR EACH ROW
    EXECUTE FUNCTION fn_validate_report_transition();

-- 4.3 Sinkronisasi read_at pada notifications
CREATE OR REPLACE FUNCTION fn_sync_notification_read_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.is_read = TRUE AND NEW.read_at IS NULL THEN
        NEW.read_at := NOW();
    ELSIF NEW.is_read = FALSE THEN
        NEW.read_at := NULL;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_notifications_read_at ON notifications;
CREATE TRIGGER trg_notifications_read_at
    BEFORE INSERT OR UPDATE OF is_read ON notifications
    FOR EACH ROW
    EXECUTE FUNCTION fn_sync_notification_read_at();

-- 4.4 View Profil Publik Anon-ID (NFR-08)
CREATE OR REPLACE VIEW v_public_profiles AS
SELECT
    u.id,
    u.anon_id,
    u.bio,
    u.avatar_url,
    u.role,
    u.status,
    u.created_at,
    (SELECT COUNT(*) FROM follows f WHERE f.followed_id = u.id) AS followers_count,
    (SELECT COUNT(*) FROM follows f WHERE f.follower_id = u.id) AS following_count,
    (SELECT COUNT(*) FROM posts p WHERE p.user_id = u.id AND p.deleted_at IS NULL) AS posts_count
FROM users u;

-- 4.5 View Trending Hashtag 24 Jam Terakhir (FR-13)
CREATE OR REPLACE VIEW v_trending_hashtags_24h AS
SELECT
    h.id AS hashtag_id,
    h.tag,
    COUNT(ph.post_id) AS usage_count_24h,
    MAX(ph.created_at) AS last_used_at
FROM hashtags h
JOIN post_hashtags ph ON ph.hashtag_id = h.id
JOIN posts p ON p.id = ph.post_id
JOIN users u ON u.id = p.user_id
WHERE ph.created_at >= NOW() - INTERVAL '24 hours'
  AND p.deleted_at IS NULL
  AND u.status = 'aktif'
GROUP BY h.id, h.tag
ORDER BY usage_count_24h DESC, last_used_at DESC;

-- 4.6 View Ringkasan Statistik Post
CREATE OR REPLACE VIEW v_post_stats AS
SELECT
    p.id,
    p.user_id,
    u.anon_id,
    p.content,
    p.image_url,
    p.parent_id,
    p.repost_of_id,
    p.created_at,
    p.updated_at,
    (SELECT COUNT(*) FROM likes l WHERE l.post_id = p.id) AS like_count,
    (SELECT COUNT(*) FROM posts r WHERE r.parent_id = p.id AND r.deleted_at IS NULL) AS reply_count,
    (SELECT COUNT(*) FROM posts rp WHERE rp.repost_of_id = p.id AND rp.deleted_at IS NULL) AS repost_count
FROM posts p
JOIN users u ON u.id = p.user_id
WHERE p.deleted_at IS NULL
  AND u.status = 'aktif';

COMMIT;
