export const metadata = { title: 'rag-lan', description: 'Minimal RAG chat' };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body style={{ fontFamily: 'system-ui, sans-serif', margin: 0 }}>
        <nav style={{ padding: '12px 16px', background: '#111', color: '#fff' }}>
          <a href="/chat" style={{ color: '#fff', marginRight: 16 }}>Chat</a>
          <a href="/sources" style={{ color: '#fff' }}>Sources</a>
        </nav>
        <main style={{ maxWidth: 960, margin: '24px auto', padding: 16 }}>{children}</main>
      </body>
    </html>
  );
}
