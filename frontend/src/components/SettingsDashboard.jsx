export function SettingsDashboard({ user, form, setForm, status, error, busy, onSave }) {
  return (
    <section className="admin-page">
      <div className="admin-heading"><div><p className="eyebrow">APPLICATION CONFIGURATION</p><h1>Model settings</h1><p>Configure the OpenAI-compatible endpoint used for grounded answer generation.</p></div></div>
      <form className="settings-card" onSubmit={onSave}>
        <label>Base URL<input value={form.baseUrl} onChange={(event) => setForm((value) => ({ ...value, baseUrl: event.target.value }))} placeholder="https://api.openai.com/v1" required /></label>
        <label>Model<input value={form.model} onChange={(event) => setForm((value) => ({ ...value, model: event.target.value }))} placeholder="gpt-6-luna" required /></label>
        <div className="settings-key-status"><span>API key</span><strong>{form.apiKeyConfigured ? "Configured in backend/.env" : "Not configured"}</strong><small>For security, the key is not shown or stored in this settings file. Set LLM_API_KEY in backend/.env and restart the backend.</small></div>
        {error && <p className="auth-error" role="alert">{error}</p>}{status && <p className="upload-status" role="status">{status}</p>}
        {user?.is_admin ? <button className="ask-button" disabled={busy}>{busy ? "Saving…" : "Save model settings"}</button> : <p className="admin-empty">Only an administrator can change the shared model endpoint.</p>}
      </form>
      <p className="library-upload-note">Endpoint and model are stored in data/model_settings.json and take effect without a restart.</p>
    </section>
  );
}
