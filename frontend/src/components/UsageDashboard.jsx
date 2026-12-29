export function UsageDashboard({ usage, error, loading }) {
  return (
    <section className="admin-page">
      <div className="admin-heading"><div><p className="eyebrow">REQUEST TELEMETRY</p><h1>Usage and latency</h1><p>Recent API activity. Logs include endpoint and timing only, not request bodies or passwords.</p></div></div>
      {error && <div className="error-banner"><span>!</span><div><strong>Usage data unavailable</strong><p>{error}</p></div></div>}
      {loading && <div className="admin-empty">Loading usage logs…</div>}
      {usage && <><div className="metric-grid"><article><span>REQUESTS</span><strong>{usage.request_count}</strong><small>{usage.success_count} succeeded · {usage.failure_count} failed</small></article><article><span>AVERAGE LATENCY</span><strong>{usage.average_latency_ms} ms</strong><small>Across the loaded request history</small></article><article><span>95TH PERCENTILE</span><strong>{usage.p95_latency_ms} ms</strong><small>Slowest 5% of the loaded requests exceed this</small></article></div>
        <div className="usage-table-wrap"><table className="usage-table"><thead><tr><th>Time</th><th>User</th><th>Endpoint</th><th>Model</th><th>Status</th><th>Latency</th></tr></thead><tbody>{usage.records.map((row) => <tr key={row.id}><td>{new Date(row.created_at).toLocaleString()}</td><td>{row.user_email || "—"}</td><td><code>{row.method} {row.endpoint}</code></td><td>{row.model || "—"}</td><td className={row.succeeded ? "usage-ok" : "usage-failed"}>{row.status_code}</td><td>{row.latency_ms} ms</td></tr>)}</tbody></table>{usage.records.length === 0 && <p className="library-empty">No recorded requests yet.</p>}</div>
      </>}
    </section>
  );
}
