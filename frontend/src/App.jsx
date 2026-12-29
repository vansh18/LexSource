import { useEffect, useState } from "react";
import {
  addResearchTurn,
  checkBackendHealth,
  createResearchThread,
  getLibraryTree,
  getResearchThread,
  listLibraryDocuments,
  listResearchThreads,
  pinResearchThread,
  uploadLibraryDocument,
  extractLibraryDocument,
  embedLibraryDocument,
  getCurrentUser,
  getModelSettings,
  getUsage,
  login,
  logout,
  register,
  runEvaluation,
  runRefusalEvaluation,
  saveModelSettings,
} from "./services/api";
import "./App.css";
import { AnswerTurn } from "./components/ResearchComponents.jsx";
import { LibraryBrowser } from "./components/LibraryBrowser.jsx";
import { LoginScreen } from "./components/LoginScreen.jsx";
import { EvaluationDashboard } from "./components/EvaluationDashboard.jsx";
import { SettingsDashboard } from "./components/SettingsDashboard.jsx";
import { UsageDashboard } from "./components/UsageDashboard.jsx";


const EXAMPLE_QUESTION = "What must a Data Fiduciary do after a personal data breach?";

function App() {
  const [theme, setTheme] = useState(() => {
    try { return localStorage.getItem("lexsource-theme") === "light" ? "light" : "dark"; }
    catch { return "dark"; }
  });
  const [backendStatus, setBackendStatus] = useState("Checking");
  const [activeView, setActiveView] = useState("research");
  const [currentUser, setCurrentUser] = useState(null);
  const [authReady, setAuthReady] = useState(false);
  const [authBusy, setAuthBusy] = useState(false);
  const [authError, setAuthError] = useState("");
  const [question, setQuestion] = useState("");
  const [documentType, setDocumentType] = useState("");
  const [thread, setThread] = useState(null);
  const [threads, setThreads] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [libraryDocuments, setLibraryDocuments] = useState([]);
  const [libraryQuery, setLibraryQuery] = useState("");
  const [libraryDocumentType, setLibraryDocumentType] = useState("");
  const [selectedLibraryDocument, setSelectedLibraryDocument] = useState(null);
  const [libraryTree, setLibraryTree] = useState(null);
  const [libraryLoading, setLibraryLoading] = useState(false);
  const [libraryError, setLibraryError] = useState("");
  const [libraryUploadFile, setLibraryUploadFile] = useState(null);
  const [libraryUploadTitle, setLibraryUploadTitle] = useState("");
  const [libraryUploadType, setLibraryUploadType] = useState("");
  const [libraryUploadBusy, setLibraryUploadBusy] = useState(false);
  const [libraryUploadStatus, setLibraryUploadStatus] = useState("");
  const [evaluationReport, setEvaluationReport] = useState(null);
  const [evaluationLoading, setEvaluationLoading] = useState(false);
  const [evaluationError, setEvaluationError] = useState("");
  const [refusalReport, setRefusalReport] = useState(null);
  const [refusalLoading, setRefusalLoading] = useState(false);
  const [refusalError, setRefusalError] = useState("");
  const [modelSettings, setModelSettings] = useState({ baseUrl: "", model: "", apiKeyConfigured: false });
  const [settingsBusy, setSettingsBusy] = useState(false);
  const [settingsError, setSettingsError] = useState("");
  const [settingsStatus, setSettingsStatus] = useState("");
  const [usageReport, setUsageReport] = useState(null);
  const [usageLoading, setUsageLoading] = useState(false);
  const [usageError, setUsageError] = useState("");

  function toggleTheme() {
    setTheme((current) => {
      const next = current === "dark" ? "light" : "dark";
      try { localStorage.setItem("lexsource-theme", next); } catch { /* Theme still applies for this session. */ }
      return next;
    });
  }

  useEffect(() => {
    checkBackendHealth()
      .then((data) => setBackendStatus(data.status === "healthy" ? "Connected" : "Unavailable"))
      .catch(() => setBackendStatus("Disconnected"));
    getCurrentUser()
      .then(setCurrentUser)
      .catch(() => { logout(); setCurrentUser(null); })
      .finally(() => setAuthReady(true));
  }, []);

  useEffect(() => {
    if (!currentUser) return;
    listResearchThreads()
      .then(setThreads)
      .catch(() => setThreads([]));
  }, [currentUser]);

  useEffect(() => {
    if (!currentUser || activeView !== "settings") return;
    getModelSettings()
      .then((value) => setModelSettings({ baseUrl: value.base_url || "", model: value.model || "", apiKeyConfigured: value.api_key_configured }))
      .catch((requestError) => setSettingsError(requestError.message));
  }, [activeView, currentUser]);

  useEffect(() => {
    if (!currentUser || activeView !== "usage") return;
    getUsage()
      .then(setUsageReport)
      .catch((requestError) => setUsageError(requestError.message))
      .finally(() => setUsageLoading(false));
  }, [activeView, currentUser]);

  async function handleAuthSubmit({ email, password, registerMode }) {
    setAuthBusy(true);
    setAuthError("");
    try {
      setCurrentUser(registerMode ? await register({ email, password }) : await login({ email, password }));
      setActiveView("research");
    } catch (requestError) {
      setAuthError(requestError.message || "Could not authenticate.");
    } finally {
      setAuthBusy(false);
    }
  }

  function signOut() {
    logout();
    setCurrentUser(null);
    setThreads([]);
    setThread(null);
  }

  async function handleRunEvaluation() {
    setEvaluationLoading(true);
    setEvaluationError("");
    try { setEvaluationReport(await runEvaluation()); }
    catch (requestError) { setEvaluationError(requestError.message || "Evaluation could not run."); }
    finally { setEvaluationLoading(false); }
  }

  async function handleRunRefusalEvaluation() {
    setRefusalLoading(true);
    setRefusalError("");
    try { setRefusalReport(await runRefusalEvaluation()); }
    catch (requestError) { setRefusalError(requestError.message || "Refusal evaluation could not run."); }
    finally { setRefusalLoading(false); }
  }

  async function handleSaveSettings(event) {
    event.preventDefault();
    setSettingsBusy(true);
    setSettingsError("");
    setSettingsStatus("");
    try {
      const saved = await saveModelSettings(modelSettings);
      setModelSettings({ baseUrl: saved.base_url || "", model: saved.model || "", apiKeyConfigured: saved.api_key_configured });
      setSettingsStatus("Model endpoint saved and applied.");
    } catch (requestError) { setSettingsError(requestError.message || "Could not save model settings."); }
    finally { setSettingsBusy(false); }
  }

  async function openSavedResearch(item) {
    setLoading(true);
    setError("");
    setThread(null);
    try {
      const result = await getResearchThread(item.thread_id);
      setThread(result);
      setQuestion("");
      setDocumentType(result.document_type || "");
    } catch (requestError) {
      setError(requestError.message || "Could not open saved research.");
    } finally {
      setLoading(false);
    }
  }

  function startNewResearch() {
    setThread(null);
    setQuestion("");
    setDocumentType("");
    setError("");
  }

  async function showLibrary() {
    setActiveView("library");
    if (libraryDocuments.length || libraryLoading) return;
    setLibraryLoading(true);
    setLibraryError("");
    try {
      setLibraryDocuments(await listLibraryDocuments());
    } catch (requestError) {
      setLibraryError(requestError.message || "Could not load the library.");
    } finally {
      setLibraryLoading(false);
    }
  }

  async function searchLibrary(event) {
    event.preventDefault();
    setLibraryLoading(true);
    setLibraryError("");
    try {
      const documents = await listLibraryDocuments({ query: libraryQuery, documentType: libraryDocumentType });
      setLibraryDocuments(documents);
      if (selectedLibraryDocument && documents.some((item) => item.document_id === selectedLibraryDocument.document_id)) {
        const selected = documents.find((item) => item.document_id === selectedLibraryDocument.document_id);
        setSelectedLibraryDocument(selected);
        setLibraryTree(await getLibraryTree(selected.document_id, libraryQuery));
      } else {
        setSelectedLibraryDocument(null);
        setLibraryTree(null);
      }
    } catch (requestError) {
      setLibraryError(requestError.message || "Could not search the library.");
    } finally {
      setLibraryLoading(false);
    }
  }

  async function selectLibraryDocument(document) {
    setSelectedLibraryDocument(document);
    setLibraryTree(null);
    setLibraryLoading(true);
    setLibraryError("");
    try {
      setLibraryTree(await getLibraryTree(document.document_id, libraryQuery));
    } catch (requestError) {
      setLibraryError(requestError.message || "Could not load the document tree.");
    } finally {
      setLibraryLoading(false);
    }
  }

  async function uploadAndIndexLibraryDocument(event) {
    event.preventDefault();
    if (!libraryUploadFile || !libraryUploadTitle.trim() || !libraryUploadType || libraryUploadBusy) return;
    setLibraryUploadBusy(true);
    setLibraryUploadStatus("Uploading PDF…");
    setLibraryError("");
    let uploaded;
    try {
      uploaded = await uploadLibraryDocument({
        file: libraryUploadFile,
        title: libraryUploadTitle.trim(),
        documentType: libraryUploadType,
      });
      setLibraryUploadStatus("Extracting legal text and provisions…");
      await extractLibraryDocument(uploaded.id);
      setLibraryUploadStatus("Creating semantic search index…");
      let embeddingWarning = "";
      try {
        await embedLibraryDocument(uploaded.id);
      } catch (embeddingError) {
        embeddingWarning = ` Keyword search is available, but embeddings failed: ${embeddingError.message}`;
      }
      setLibraryQuery("");
      setLibraryDocumentType("");
      const documents = await listLibraryDocuments();
      setLibraryDocuments(documents);
      const addedDocument = documents.find((item) => item.document_id === uploaded.id);
      if (addedDocument) {
        setSelectedLibraryDocument(addedDocument);
        setLibraryTree(await getLibraryTree(addedDocument.document_id));
      }
      setLibraryUploadStatus(`Added “${uploaded.title}” to the library.${embeddingWarning}`);
      setLibraryUploadFile(null);
      setLibraryUploadTitle("");
      setLibraryUploadType("");
      const fileInput = document.getElementById("library-pdf-file");
      if (fileInput) fileInput.value = "";
    } catch (requestError) {
      setLibraryError(requestError.message || "Could not add this PDF to the library.");
      setLibraryUploadStatus(uploaded ? `Upload saved with document ID ${uploaded.id}, but processing did not finish.` : "");
      if (uploaded) listLibraryDocuments().then(setLibraryDocuments).catch(() => {});
    } finally {
      setLibraryUploadBusy(false);
    }
  }

  async function togglePinnedThread(item) {
    setError("");
    try {
      const updated = await pinResearchThread(item.thread_id, !item.is_pinned);
      setThreads((items) => items.map((threadItem) => threadItem.thread_id === updated.thread_id ? { ...threadItem, ...updated } : threadItem).sort((a, b) => Number(b.is_pinned) - Number(a.is_pinned)));
      setThread((current) => current?.thread_id === updated.thread_id ? { ...current, is_pinned: updated.is_pinned } : current);
    } catch (requestError) {
      setError(requestError.message || "Could not update thread pin.");
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const trimmedQuestion = question.trim();
    if (trimmedQuestion.length < 2 || loading) return;

    setLoading(true);
    setError("");
    try {
      const request = { question: trimmedQuestion, documentType: documentType || undefined };
      const result = thread
        ? await addResearchTurn(thread.thread_id, request)
        : await createResearchThread(request);
      setThread(result);
      setQuestion("");
      listResearchThreads().then(setThreads).catch(() => {});
    } catch (requestError) {
      setError(requestError.message || "The research request could not be completed.");
    } finally {
      setLoading(false);
    }
  }

  if (!authReady) return <main className="auth-page"><div className="admin-empty">Connecting to LexSource…</div></main>;
  if (!currentUser) return <LoginScreen onSubmit={handleAuthSubmit} busy={authBusy} error={authError} theme={theme} onToggleTheme={toggleTheme} />;

  return (
    <div className="app-shell" data-theme={theme}>
      <header className="topbar">
        <a className="brand" href="/" aria-label="LexSource AI home">
          <span className="brand-mark" aria-hidden="true">L</span>
          <span>LEXSOURCE<span className="brand-ai"> AI</span></span>
        </a>
        <nav className="topbar-nav" aria-label="Main navigation">
          <button className={activeView === "research" ? "active" : ""} type="button" onClick={() => setActiveView("research")}>Research</button>
          <button className={activeView === "library" ? "active" : ""} type="button" onClick={showLibrary}>Library</button>
          <button className={activeView === "evaluation" ? "active" : ""} type="button" onClick={() => setActiveView("evaluation")}>Evaluation</button>
          <button className={activeView === "usage" ? "active" : ""} type="button" onClick={() => { setUsageLoading(true); setUsageError(""); setActiveView("usage"); }}>Usage</button>
          <button className={activeView === "settings" ? "active" : ""} type="button" onClick={() => { setSettingsError(""); setSettingsStatus(""); setActiveView("settings"); }}>Settings</button>
        </nav>
        <div className="topbar-right">
          <span className="workspace-label">{currentUser.email}</span>
          <button className="theme-toggle" type="button" onClick={toggleTheme} aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}>{theme === "dark" ? "☀ Light" : "☾ Dark"}</button>
          <button className="signout-button" type="button" onClick={signOut}>Sign out</button>
        </div>
      </header>

      <main className="workspace">
        <section className="hero" hidden={activeView !== "research"}>
          <div className="hero-kicker"><span /> INDIAN LAW · GROUNDED RESEARCH</div>
          <h1>Find the law.<br /><span>Understand what it means.</span></h1>
          <p className="hero-copy">Ask a question in plain language. LexSource searches your legal corpus and returns an answer linked to the provisions that support it.</p>
        </section>

        <section className="research-panel" aria-label="Ask a legal research question" hidden={activeView !== "research"}>
          <form onSubmit={handleSubmit}>
            <label className="field-label" htmlFor="question">{thread ? "ASK A FOLLOW-UP" : "YOUR RESEARCH QUESTION"}</label>
            <textarea
              id="question"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder={thread ? "Ask a follow-up about this research…" : "e.g. What must a Data Fiduciary do after a personal data breach?"}
              rows={3}
              maxLength={2000}
              required
            />
            <div className="form-footer">
              <div className="form-options">
                <label className="field-label" htmlFor="document-type">SEARCH IN</label>
                <select id="document-type" value={documentType} onChange={(event) => setDocumentType(event.target.value)}>
                  <option value="">All document types</option>
                  <option value="ACT">Acts</option>
                  <option value="RULE">Rules</option>
                  <option value="NOTIFICATION">Notifications</option>
                  <option value="REGULATION">Regulations</option>
                  <option value="OTHER">Other</option>
                </select>
                <span className="corpus-note">Current corpus only</span>
              </div>
              <button className="ask-button" type="submit" disabled={loading || question.trim().length < 2}>
                {loading ? <><span className="spinner" /> Searching sources</> : <>{thread ? "Ask follow-up" : "Research question"} <span aria-hidden="true">→</span></>}
              </button>
            </div>
          </form>
          {!thread && !loading && !error && (
            <button className="example-question" type="button" onClick={() => setQuestion(EXAMPLE_QUESTION)}>
              <span className="example-icon">↳</span> Try an example: “What must a Data Fiduciary do after a personal data breach?”
            </button>
          )}
        </section>

        {activeView === "research" && threads.length > 0 && (
          <section className="history-section" aria-label="Recent research">
            <div className="history-heading">
              <span>RECENT THREADS</span>
              <button type="button" onClick={startNewResearch}>＋ New thread</button>
            </div>
            <div className="history-list">
              {threads.map((item) => (
                <div className="thread-list-row" key={item.thread_id}>
                  <button
                    className={`history-item ${thread?.thread_id === item.thread_id ? "is-active" : ""}`}
                    type="button"
                    onClick={() => openSavedResearch(item)}
                    disabled={loading}
                  >
                    <span className="history-status is-answered" />
                    <span className="history-question">{item.title}</span>
                    <time dateTime={item.updated_at}>{item.turn_count} {item.turn_count === 1 ? "turn" : "turns"}</time>
                    <span className="history-arrow" aria-hidden="true">↗</span>
                  </button>
                  <button className={`pin-button ${item.is_pinned ? "pinned" : ""}`} type="button" onClick={() => togglePinnedThread(item)} aria-label={item.is_pinned ? "Unpin thread" : "Pin thread"} title={item.is_pinned ? "Unpin thread" : "Pin thread"}>★</button>
                </div>
              ))}
            </div>
          </section>
        )}

        {activeView === "research" && error && <div className="error-banner" role="alert"><span>!</span><div><strong>Research request failed</strong><p>{error}</p></div></div>}

        {activeView === "research" && loading && (
          <section className="loading-panel" aria-live="polite">
            <span className="loading-orbit" />
            <div><strong>Searching the legal corpus</strong><p>Comparing keyword and semantic matches, then checking source citations.</p></div>
          </section>
        )}

        {activeView === "research" && thread && (
          <section className="results" aria-live="polite">
            <div className="results-heading">
              <div><p className="eyebrow">RESEARCH THREAD · {thread.turn_count} {thread.turn_count === 1 ? "TURN" : "TURNS"}</p><h2>{thread.title}</h2></div>
              <div className="thread-actions"><button className="new-thread-button" type="button" onClick={() => window.print()}>Print research note</button><button className="new-thread-button" type="button" onClick={startNewResearch}>＋ New thread</button></div>
            </div>
            <div className="print-note-meta"><span>LexSource AI · Research note</span><span>Printed {new Date().toLocaleDateString()}</span></div>
            {thread.turns.slice().reverse().map((turn, displayIndex) => {
              const index = thread.turns.length - displayIndex - 1;
              return <AnswerTurn key={turn.turn_id} turn={turn} index={index} isLatest={displayIndex === 0} />;
            })}
            <p className="legal-note">For research support only. Review the cited source text before relying on a legal conclusion.</p>
          </section>
        )}

        {activeView === "library" && <LibraryBrowser
          documents={libraryDocuments}
          query={libraryQuery}
          setQuery={setLibraryQuery}
          documentType={libraryDocumentType}
          setDocumentType={setLibraryDocumentType}
          onSearch={searchLibrary}
          onSelect={selectLibraryDocument}
          selectedDocument={selectedLibraryDocument}
          tree={libraryTree}
          loading={libraryLoading}
          error={libraryError}
          uploadFile={libraryUploadFile}
          setUploadFile={setLibraryUploadFile}
          uploadTitle={libraryUploadTitle}
          setUploadTitle={setLibraryUploadTitle}
          uploadType={libraryUploadType}
          setUploadType={setLibraryUploadType}
          uploadBusy={libraryUploadBusy}
          uploadStatus={libraryUploadStatus}
          onUpload={uploadAndIndexLibraryDocument}
        />}
        {activeView === "evaluation" && <EvaluationDashboard report={evaluationReport} loading={evaluationLoading} error={evaluationError} onRun={handleRunEvaluation} refusalReport={refusalReport} refusalLoading={refusalLoading} refusalError={refusalError} onRunRefusal={handleRunRefusalEvaluation} />}
        {activeView === "settings" && <SettingsDashboard user={currentUser} form={modelSettings} setForm={setModelSettings} status={settingsStatus} error={settingsError} busy={settingsBusy} onSave={handleSaveSettings} />}
        {activeView === "usage" && <UsageDashboard usage={usageReport} error={usageError} loading={usageLoading} />}
      </main>
      <footer className="page-footer"><span>LEXSOURCE AI</span><span>Legal research, grounded in your corpus.</span><span className="corpus-indicator"><i className={`status-dot ${backendStatus === "Connected" ? "is-online" : ""}`} />Corpus {backendStatus.toLowerCase()}</span></footer>
    </div>
  );
}

export default App;
