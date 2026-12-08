"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ApiError } from "@/lib/api";
import { useSession } from "@/components/providers/SessionProvider";
import TextField from "./TextField";

export default function RegisterForm() {
  const router = useRouter();
  const { login } = useSession();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email"));
    const username = String(form.get("username"));
    const password = String(form.get("password"));
    if (password !== String(form.get("confirmPassword"))) {
      setError("Kata sandi tidak sama.");
      return;
    }
    setBusy(true);
    try {
      const { signUp } = await import("@/lib/api");
      await signUp(email, username, password);
      await login(email, password);
      router.push("/");
      router.refresh();
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not create account.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="space-y-4" onSubmit={handleSubmit}>
      <TextField
        label="Email"
        name="email"
        type="email"
        autoComplete="email"
        placeholder="kamu@contoh.com"
        required
      />
      <TextField
        label="Username"
        name="username"
        autoComplete="username"
        placeholder="nama_aslimu"
        hint="Disimpan terenkripsi dan tidak pernah tampil ke publik. Nama tampilanmu (Anon-ID) dibuat otomatis oleh sistem."
        minLength={3}
        maxLength={50}
        required
      />
      <TextField
        label="Kata sandi"
        name="password"
        type="password"
        autoComplete="new-password"
        hint="Gunakan 8 hingga 128 karakter."
        minLength={8}
        maxLength={128}
        required
      />
      <TextField
        label="Ulangi kata sandi"
        name="confirmPassword"
        type="password"
        autoComplete="new-password"
        minLength={8}
        maxLength={128}
        required
      />
      {error && <p className="form-error" role="alert">{error}</p>}
      <button
        type="submit"
        className="primary-button w-full"
        disabled={busy}
      >
        {busy ? "Memproses..." : "Daftar"}
      </button>
      <p className="text-center text-sm text-gray-600">
        Sudah punya akun?{" "}
        <Link href="/login" className="font-medium text-indigo-600 hover:underline">
          Masuk
        </Link>
      </p>
    </form>
  );
}
