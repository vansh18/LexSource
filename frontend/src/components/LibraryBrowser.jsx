import { NestedProvision } from './ResearchComponents.jsx';

export function LibraryBrowser({
  documents,
  query,
  setQuery,
  documentType,
  setDocumentType,
  onSearch,
  onSelect,
  selectedDocument,
  tree,
  loading,
  error,
  uploadFile,
  setUploadFile,
  uploadTitle,
  setUploadTitle,
  uploadType,
  setUploadType,
  uploadBusy,
  uploadStatus,
  onUpload,
}) {
  return (
    <section className="library-browser">
      <div className="library-intro">
        <p className="eyebrow">YOUR LEGAL CORPUS</p>
        <h1>Library</h1>
        <p>Start with the six bundled legal sources, then add PDFs to search across your library.</p>
      </div>
      <form className="library-upload" onSubmit={onUpload}>
        <div className="library-upload-heading"><div><p className="eyebrow">ADD A SOURCE</p><h2>Upload a PDF</h2></div><span>PDF · up to 25 MB</span></div>
        <div className="library-upload-fields">
          <label className="library-upload-file"><span>{uploadFile ? uploadFile.name : "Choose a PDF file"}</span><input id="library-pdf-file" type="file" accept="application/pdf,.pdf" disabled={uploadBusy} onChange={(event) => { const file = event.target.files?.[0] || null; setUploadFile(file); if (file) setUploadTitle((current) => current || file.name.replace(/\.pdf$/i, "")); }} /></label>
          <input aria-label="Document title" value={uploadTitle} onChange={(event) => setUploadTitle(event.target.value)} placeholder="Document title" required maxLength={500} disabled={uploadBusy} />
          <select aria-label="Document type" value={uploadType} onChange={(event) => setUploadType(event.target.value)} required disabled={uploadBusy}>
            <option value="">Choose type</option><option value="ACT">Act</option><option value="RULE">Rule</option><option value="NOTIFICATION">Notification</option><option value="REGULATION">Regulation</option><option value="OTHER">Other</option>
          </select>
          <button className="ask-button" type="submit" disabled={uploadBusy || !uploadFile || !uploadTitle.trim() || !uploadType}>{uploadBusy ? "Processing…" : "Upload and index"}</button>
        </div>
        {uploadStatus && <p className="upload-status" role="status">{uploadStatus}</p>}
        <p className="library-upload-note">Uploaded PDFs are searchable in your private library after text extraction and indexing. Scanned PDFs that need OCR are not supported.</p>
      </form>
      <form className="library-search" onSubmit={onSearch}>
        <label className="field-label" htmlFor="library-query">SEARCH THE LIBRARY</label>
        <div className="library-search-row">
          <input id="library-query" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search document titles or provision text" />
          <select aria-label="Filter by document type" value={documentType} onChange={(event) => setDocumentType(event.target.value)}>
            <option value="">All types</option><option value="ACT">Acts</option><option value="RULE">Rules</option><option value="NOTIFICATION">Notifications</option><option value="REGULATION">Regulations</option><option value="OTHER">Other</option>
          </select>
          <button className="ask-button" type="submit" disabled={loading}>{loading ? "Searching…" : "Search"}</button>
        </div>
      </form>
      {error && <div className="error-banner" role="alert"><span>!</span><div><strong>Library could not be loaded</strong><p>{error}</p></div></div>}
      <div className="library-layout">
        <aside className="library-documents">
          <div className="library-list-heading"><span>DOCUMENTS</span><span>{documents.length}</span></div>
          {documents.length === 0 && !loading && <p className="library-empty">No matching documents. Upload and extract a document to add it to the library.</p>}
          {documents.map((document) => (
            <button className={`library-document ${selectedDocument?.document_id === document.document_id ? "selected" : ""}`} key={document.document_id} type="button" onClick={() => onSelect(document)}>
              <span className="document-type-mark">{document.document_type.slice(0, 1)}</span>
              <span className="library-document-copy"><strong>{document.title}</strong><small>{document.collection_type === "OFFICIAL" ? "Bundled source" : "Uploaded source"} · {document.document_type} · {document.provision_count} provisions · {document.ingestion_status.toLowerCase()}</small></span>
              <span className="library-chevron" aria-hidden="true">›</span>
            </button>
          ))}
        </aside>
        <section className="library-tree-panel" aria-label="Document section tree">
          {!tree && <div className="library-tree-placeholder"><span aria-hidden="true">⌘</span><h2>Select a document</h2><p>Its section tree and source text will appear here.</p></div>}
          {tree && (
            <>
              <div className="library-tree-heading">
                <div><p className="eyebrow">{tree.document.document_type} · {tree.document.version_label}</p><h2>{tree.document.title}</h2><p>{tree.document.provision_count} extracted provisions</p></div>
                {tree.document.source_url && <a className="source-link" href={tree.document.source_url} target="_blank" rel="noreferrer">Official source ↗</a>}
              </div>
              {tree.groups.length === 0 ? <p className="library-empty">No sections match this search in the selected document.</p> : tree.groups.map((group) => (
                <details className="tree-group" key={group.label} open>
                  <summary><span className="tree-caret">⌄</span>{group.label}<span className="tree-count">{group.provisions.length}</span></summary>
                  <div className="tree-provisions">
                    {group.provisions.map((provision) => (
                      <details className="tree-provision" key={provision.provision_id}>
                        <summary><span className="provision-tag">{provision.citation_label}</span><span>{provision.title}</span>{provision.is_omitted && <span className="omitted-tag">OMITTED</span>}</summary>
                        <div className="tree-provision-body"><p className="tree-page">Source page {provision.page_number}</p><div className="provision-full-text">{provision.text}</div>
                          {provision.structure?.length > 0 && <div className="nested-tree"><p className="eyebrow">SUBSECTIONS AND CLAUSES</p>{provision.structure.map((node, index) => <NestedProvision key={`${node.provision_type}-${node.provision_number}-${index}`} node={node} />)}</div>}
                        </div>
                      </details>
                    ))}
                  </div>
                </details>
              ))}
            </>
          )}
        </section>
      </div>
    </section>
  );
}
