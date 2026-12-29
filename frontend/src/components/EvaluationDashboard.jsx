export function EvaluationDashboard({ report, loading, error, onRun, refusalReport, refusalLoading, refusalError, onRunRefusal }) {
  return (
    <section className="admin-page">
      <div className="admin-heading"><div><p className="eyebrow">QUALITY CHECK</p><h1>Evaluation</h1><p>Measure retrieval against expected sections, then check the answer model’s supported-answer and refusal behavior.</p></div><div className="evaluation-actions"><button className="secondary-button" onClick={onRunRefusal} disabled={refusalLoading}>{refusalLoading ? "Checking answer behavior…" : "Run refusal check"}</button><button className="ask-button" onClick={onRun} disabled={loading}>{loading ? "Running 40 questions…" : "Run retrieval evaluation"}</button></div></div>
      {error && <div className="error-banner"><span>!</span><div><strong>Evaluation failed</strong><p>{error}</p></div></div>}
      {loading && <div className="evaluation-loading" role="status" aria-live="polite" aria-busy="true">
        <span className="evaluation-spinner" aria-hidden="true" />
        <div className="evaluation-loading-copy"><strong>Evaluating the benchmark</strong><span>Running 40 questions against the current library. This may take a minute.</span>
          <div className="evaluation-progress-track" aria-hidden="true"><span /></div>
        </div>
      </div>}
      {refusalError && <div className="error-banner"><span>!</span><div><strong>Refusal evaluation failed</strong><p>{refusalError}</p></div></div>}
      {refusalLoading && <div className="evaluation-loading" role="status" aria-live="polite" aria-busy="true"><span className="evaluation-spinner" aria-hidden="true" /><div className="evaluation-loading-copy"><strong>Checking answer and refusal behavior</strong><span>Sending 10 labeled questions to the configured answer model.</span><div className="evaluation-progress-track" aria-hidden="true"><span /></div></div></div>}
      {refusalReport && <div className="refusal-evaluation"><div className="section-heading"><div><p className="eyebrow">ANSWER MODEL CHECK</p><h2>Refusal evaluation</h2></div><span>{refusalReport.question_count} questions</span></div><div className="metric-grid"><article><span>CLASSIFICATION ACCURACY</span><strong>{(refusalReport.classification_accuracy * 100).toFixed(1)}%</strong><small>{refusalReport.correct_classifications} / {refusalReport.question_count} expected answerability decisions</small></article><article><span>REFUSAL RATE</span><strong>{(refusalReport.refusal_rate * 100).toFixed(1)}%</strong><small>Unanswerable refusal recall: {(refusalReport.unanswerable_refusal_recall * 100).toFixed(1)}%</small></article><article><span>FALSE ANSWER RATE</span><strong>{(refusalReport.unanswerable_false_answer_rate * 100).toFixed(1)}%</strong><small>Out-of-scope questions answered with a claim</small></article></div><div className="evaluation-list">{refusalReport.results.map((row) => <article className={`evaluation-row ${row.expected_answerable === (row.actual_status === "ANSWERED") ? "is-hit" : "is-miss"}`} key={row.id}><div className="evaluation-result-mark">{row.expected_answerable === (row.actual_status === "ANSWERED") ? "✓" : "!"}</div><div><small>{row.id} · expected {row.expected_answerable ? "answer" : "refusal"}</small><h3>{row.question}</h3><p><b>Result:</b> {row.actual_status}{row.refusal_reason ? ` · ${row.refusal_reason}` : ""}</p></div></article>)}</div></div>}
      {report && <>
        <div className="metric-grid">
          <article><span>CITATION ACCURACY</span><strong>{(report.citation_accuracy * 100).toFixed(1)}%</strong><small>{report.correct_citation_pairs} / {report.citation_pair_count} expected section pairs retrieved</small></article>
          <article><span>FULLY CORRECT QUESTIONS</span><strong>{report.fully_correct_questions} / {report.question_count}</strong><small>{(report.question_accuracy * 100).toFixed(1)}% of questions had every expected section</small></article>
          <article><span>RETRIEVAL CUTOFF</span><strong>Top {report.top_k}</strong><small>Expected sections must appear within the top results</small></article>
        </div>
        <div className="evaluation-list">{report.results.map((row) => <article className={`evaluation-row ${row.correct ? "is-hit" : "is-miss"}`} key={row.id}><div className="evaluation-result-mark">{row.correct ? "✓" : "!"}</div><div><small>{row.source_pdf} · {row.id}</small><h3>{row.question}</h3><p><b>Expected:</b> {row.expected_sections.join(", ")}</p><p><b>Found:</b> {row.matched_sections.join(", ") || "None"}{row.missing_sections.length > 0 && <span className="missing-sections"> · Missing: {row.missing_sections.join(", ")}</span>}</p></div></article>)}</div>
      </>}
      {!report && !loading && <div className="admin-empty">Run the benchmark to see citation accuracy and question-by-question results.</div>}
    </section>
  );
}
