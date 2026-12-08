export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <main className="auth-layout">
      <div className="auth-card">
        <div className="auth-brand">
          <span className="brand-mark">H</span>
          <h1>Hidden X</h1>
          <p>Bersuara tanpa membuka identitasmu</p>
        </div>
        {children}
      </div>
    </main>
  );
}
