export function SourceCard({ source, index }) {
  return (
    <article className="source-card">
      <div className="source-index">{String(index + 1).padStart(2, "0")}</div>
      <div className="source-content">
        <div className="source-heading">
          <div>
            <p className="eyebrow">{source.document_type} · {source.version_label}</p>
            <h3>{source.citation_label}{source.provision_title ? ` — ${source.provision_title}` : ""}</h3>
            <p className="source-document">{source.document_title}</p>
          </div>
          {source.source_url && (
            <a className="source-link" href={source.source_url} target="_blank" rel="noreferrer">
              Open source <span aria-hidden="true">↗</span>
            </a>
          )}
        </div>
        <p className="source-excerpt">{source.text}</p>
        <div className="source-meta">
          {source.page_numbers?.length > 0 && <span>Page{source.page_numbers.length > 1 ? "s" : ""} {source.page_numbers.join(", ")}</span>}
          {source.matched_by?.length > 0 && <span>Matched by {source.matched_by.join(" + ")}</span>}
        </div>
      </div>
    </article>
  );
}
export function AnswerTurn({ turn, index, isLatest }) {
  const answer = turn.answer;
  return (
    <section className="conversation-turn">
      <article className="user-question">
        <span className="turn-number">{String(index + 1).padStart(2, "0")}</span>
        <div><p className="eyebrow">{isLatest ? "LATEST QUESTION" : "YOUR QUESTION"}</p><p>{turn.question}</p></div>
      </article>
      <article className={`answer-card ${answer.status === "REFUSED" ? "is-refused" : ""}`}>
        <div className="answer-label"><span className="answer-spark">✳</span> LEXSOURCE RESPONSE <span className={`result-badge ${answer.status === "ANSWERED" ? "answered" : "refused"}`}>{answer.status === "ANSWERED" ? "SOURCES VERIFIED" : "UNSUPPORTED"}</span></div>
        <p className="answer-text">{answer.answer}</p>
        {answer.refusal_reason && <p className="refusal-reason">{answer.refusal_reason}</p>}
        {answer.model && <p className="model-note">Generated with {answer.model} · checked against retrieved provision records</p>}
      </article>
      {answer.warnings?.length > 0 && <div className="warning-list">{answer.warnings.map((warning) => <p key={warning}>ⓘ {warning}</p>)}</div>}
      {answer.citations?.length > 0 && (
        <div className="sources-section turn-sources">
          <div className="section-heading"><div><p className="eyebrow">CITATION TRAIL</p><h2>Supporting provisions</h2></div><span>{answer.citations.length} {answer.citations.length === 1 ? "source" : "sources"}</span></div>
          <div className="source-list">{answer.citations.map((source, sourceIndex) => <SourceCard key={`${source.provision_id}-${source.document_version_id}`} source={source} index={sourceIndex} />)}</div>
        </div>
      )}
      {answer.status === "REFUSED" && answer.closest_matches?.length > 0 && (
        <details className="sources-section turn-sources related-provisions">
          <summary className="related-provisions-summary">
            <span><span className="eyebrow">CLOSEST CORPUS MATCHES</span><strong>Related provisions to review</strong></span>
            <span className="related-provisions-count">{answer.closest_matches.length} matches <span className="related-provisions-chevron" aria-hidden="true">⌄</span></span>
          </summary>
          <div className="source-list">{answer.closest_matches.map((source, sourceIndex) => <SourceCard key={`${source.provision_id}-${source.chunk_id}`} source={source} index={sourceIndex} />)}</div>
        </details>
      )}
    </section>
  );
}
export function NestedProvision({ node, depth = 0 }) {
  return (
    <details className="nested-provision" style={{ "--depth": depth }}>
      <summary>{node.provision_type}{node.provision_number ? ` ${node.provision_number}` : ""}</summary>
      <p>{node.text}</p>
      {node.children?.length > 0 && <div className="nested-children">{node.children.map((child, index) => <NestedProvision key={`${child.provision_type}-${child.provision_number}-${index}`} node={child} depth={depth + 1} />)}</div>}
    </details>
  );
}
