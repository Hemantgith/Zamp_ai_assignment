import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  ArrowDownToLine,
  ArrowRight,
  BadgeCheck,
  Banknote,
  Check,
  CheckCircle2,
  ChevronDown,
  CircleHelp,
  Clock3,
  CloudUpload,
  FileCheck2,
  FileText,
  Fingerprint,
  Gauge,
  LayoutDashboard,
  LoaderCircle,
  LockKeyhole,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  Upload,
  X,
} from "lucide-react";
const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

async function requestJson(path, init) {
  const response = await fetch(`${API_URL}${path}`, init);
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const message = body?.detail || `Request failed (${response.status})`;
    throw new Error(typeof message === "string" ? message : JSON.stringify(message));
  }
  return response.json();
}

function money(amount, currency = "USD") {
  if (amount == null || !Number.isFinite(amount)) return "—";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    maximumFractionDigits: 2,
  }).format(amount);
}

function label(value) {
  return value
    .toLowerCase()
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

function statusStyle(status) {
  if (status === "AUTO_APPROVE") return "approved";
  if (status === "REJECT") return "rejected";
  return "review";
}

function ruleValue(value) {
  if (value == null) return "—";
  if (typeof value === "string") return value;
  if (typeof value === "number") return value.toLocaleString("en-US");
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return JSON.stringify(value);
}

function App() {
  const [scenarios, setScenarios] = useState([]);
  const [ledger, setLedger] = useState(null);
  const [result, setResult] = useState(null);
  const [activeScenario, setActiveScenario] = useState("");
  const [activeTab, setActiveTab] = useState("decision");
  const [loadingScenario, setLoadingScenario] = useState("");
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [apiOnline, setApiOnline] = useState(false);
  const inputRef = useRef(null);

  const runScenario = useCallback(async (scenarioId) => {
    setActiveScenario(scenarioId);
    setLoadingScenario(scenarioId);
    setError("");
    try {
      const data = await requestJson(
        `/invoices/run-scenario/${encodeURIComponent(scenarioId)}`,
        { method: "POST" },
      );
      setResult(data);
    } catch (issue) {
      setError(issue instanceof Error ? issue.message : "Could not run scenario.");
    } finally {
      setLoadingScenario("");
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([
      requestJson("/scenarios"),
      requestJson("/ledger"),
    ])
      .then(([scenarioData, ledgerData]) => {
        if (!active) return;
        setScenarios(scenarioData);
        setLedger(ledgerData);
        setApiOnline(true);
        if (scenarioData[0]) void runScenario(scenarioData[0].scenario_id);
      })
      .catch((issue) => {
        if (!active) return;
        setApiOnline(false);
        setError(
          issue instanceof Error
            ? `${issue.message}. Start the FastAPI backend at ${API_URL}.`
            : `Could not connect to the backend at ${API_URL}.`,
        );
      });
    return () => {
      active = false;
    };
  }, [runScenario]);

  const processFile = async (file) => {
    if (!file) return;
    if (file.type !== "application/pdf" && !file.name.toLowerCase().endsWith(".pdf")) {
      setError("Choose a PDF file to process.");
      return;
    }
    const formData = new FormData();
    formData.append("file", file);
    setUploading(true);
    setError("");
    setActiveScenario("");
    try {
      const data = await requestJson("/invoices/process", {
        method: "POST",
        body: formData,
      });
      setResult(data);
      setActiveTab("decision");
    } catch (issue) {
      setError(issue instanceof Error ? issue.message : "Could not process this PDF.");
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  const handleDrop = (event) => {
    event.preventDefault();
    setDragging(false);
    void processFile(event.dataTransfer.files[0]);
  };

  const decision = result?.decision;
  const fields = result?.extraction.fields;
  const matchedPO = result?.matching.matched_po;
  const duplicate = result?.matching.duplicate_check;
  const activeScenarioData = scenarios.find((item) => item.scenario_id === activeScenario);
  const isBusy = Boolean(loadingScenario || uploading);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-lockup">
          <div className="brand-mark"><Activity size={19} strokeWidth={2.5} /></div>
          <div>
            <div className="brand-name">ledger<span>ly</span></div>
            <div className="brand-caption">FINANCE OPERATIONS</div>
          </div>
        </div>

        <div className="workspace-switcher">
          <div className="workspace-avatar">AC</div>
          <div className="workspace-text">
            <strong>Acme Corporation</strong>
            <span>Accounts payable</span>
          </div>
          <ChevronDown size={16} className="muted-icon" />
        </div>

        <div className="sidebar-section-label">WORKSPACE</div>
        <button className="nav-item active"><LayoutDashboard size={17} /> Decision workbench <span className="nav-active-dot" /></button>
        <button className={`nav-item ${activeTab === "ledger" ? "selected" : ""}`} onClick={() => setActiveTab("ledger")}>
          <Banknote size={17} /> Procurement ledger
        </button>

        <div className="scenario-header">
          <div>
            <div className="sidebar-section-label">TRY A SCENARIO</div>
            <p>Explore the decision engine</p>
          </div>
          <span className="scenario-count">{scenarios.length || "—"}</span>
        </div>
        <div className="scenario-list">
          {scenarios.map((scenario, index) => {
            const selected = activeScenario === scenario.scenario_id;
            const loading = loadingScenario === scenario.scenario_id;
            return (
              <button
                className={`scenario-card ${selected ? "scenario-selected" : ""}`}
                key={scenario.scenario_id}
                onClick={() => void runScenario(scenario.scenario_id)}
                disabled={isBusy}
              >
                <span className={`scenario-icon icon-${index}`}>
                  {index === 0 ? <BadgeCheck size={16} /> : index === 1 ? <RefreshCw size={15} /> : index === 2 ? <AlertTriangle size={15} /> : index === 3 ? <Search size={15} /> : index === 4 ? <Banknote size={15} /> : <Fingerprint size={15} />}
                </span>
                <span className="scenario-info">
                  <strong>{scenario.name}</strong>
                  <small>{scenario.tests}</small>
                </span>
                {loading ? <LoaderCircle size={15} className="spin muted-icon" /> : selected ? <span className="selected-check"><Check size={13} /></span> : <ArrowRight size={14} className="scenario-arrow" />}
              </button>
            );
          })}
        </div>

        <div
          className={`upload-card ${dragging ? "drag-active" : ""}`}
          onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,application/pdf"
            className="sr-only"
            onChange={(event) => void processFile(event.target.files?.[0])}
          />
          <div className="upload-icon"><CloudUpload size={19} /></div>
          <strong>Process an invoice</strong>
          <span>Drop a PDF here or upload from your device.</span>
          <button className="upload-button" onClick={() => inputRef.current?.click()} disabled={isBusy}>
            {uploading ? <LoaderCircle size={14} className="spin" /> : <Upload size={14} />}
            {uploading ? "Processing..." : "Choose PDF"}
          </button>
          <small>PDF · MAX 15 MB</small>
        </div>

        <div className="sidebar-footer">
          <div className={`connection-dot ${apiOnline ? "online" : ""}`} />
          <span>{apiOnline ? "Decision engine connected" : "Waiting for decision engine"}</span>
          <LockKeyhole size={13} className="footer-lock" />
        </div>
      </aside>

      <main className="main-panel">
        <header className="topbar">
          <div className="breadcrumbs">
            <span>Accounts payable</span><span className="crumb-slash">/</span>
            <strong>{activeTab === "ledger" ? "Procurement ledger" : "Decision workbench"}</strong>
          </div>
          <div className="topbar-right">
            <span className={`service-status ${apiOnline ? "" : "service-offline"}`}>
              <span className="status-pulse" /> {apiOnline ? "All systems operational" : "Backend offline"}
            </span>
            <div className="user-avatar">HM</div>
          </div>
        </header>

        <div className="page-content">
          {error && (
            <div className="error-banner" role="alert">
              <AlertCircle size={17} />
              <span>{error}</span>
              <button onClick={() => setError("")} aria-label="Dismiss error"><X size={15} /></button>
            </div>
          )}

          {activeTab === "ledger" ? (
            <LedgerPanel ledger={ledger} onBack={() => setActiveTab("decision")} />
          ) : (
            <>
              <div className="page-heading">
                <div>
                  <div className="eyebrow"><Sparkles size={13} /> INTELLIGENT INVOICE REVIEW</div>
                  <h1>Decision workbench</h1>
                  <p>From invoice to confident decision — every step accounted for.</p>
                </div>
                <div className="heading-actions">
                  {result?.filename && (
                    <div className="file-chip"><FileText size={15} /><span>{result.filename}</span></div>
                  )}
                  <button className="secondary-button" onClick={() => result?.scenario_id && void runScenario(result.scenario_id)} disabled={!result?.scenario_id || isBusy}>
                    <RefreshCw size={14} className={isBusy ? "spin" : ""} /> Rerun
                  </button>
                </div>
              </div>

              {isBusy && !result ? (
                <div className="loading-card"><LoaderCircle className="spin" /><span>Analyzing invoice against procurement policy…</span></div>
              ) : result ? (
                <>
                  <div className={`decision-banner ${decision ? statusStyle(decision.status) : "review"}`}>
                    <div className="decision-banner-top">
                      <div className="decision-status-group">
                        <div className="decision-symbol">
                          {decision?.status === "AUTO_APPROVE" ? <CheckCircle2 size={22} /> : decision?.status === "REJECT" ? <X size={22} /> : <CircleHelp size={22} />}
                        </div>
                        <div>
                          <div className="decision-overline">RECOMMENDED DECISION</div>
                          <h2>{decision?.status.replaceAll("_", " ")}</h2>
                        </div>
                      </div>
                      <div className="decision-metrics">
                        <div className="metric-pill"><Gauge size={15} /><span>{Math.round((decision?.confidence || 0) * 100)}% confidence</span></div>
                        <div className="risk-label">RISK <strong>{decision?.risk_level}</strong></div>
                      </div>
                    </div>
                    <p className="decision-rationale">{decision?.rationale}</p>
                    <div className="reason-codes">
                      {decision?.reason_codes.map((code) => <span className="reason-chip" key={code}>{label(code)}</span>)}
                    </div>
                  </div>

                  <div className="summary-grid">
                    <SummaryCard icon={<Banknote size={17} />} label="INVOICE TOTAL" value={money(fields?.total, fields?.currency || "USD")} note={`${fields?.currency || "Currency"} · ${fields?.invoice_number || "No invoice ID"}`} />
                    <SummaryCard icon={<FileCheck2 size={17} />} label="PURCHASE ORDER" value={matchedPO?.po_number || "No PO matched"} note={result.matching.match_type === "INFERRED_PO" ? "Inferred · confirmation needed" : result.matching.match_type === "EXPLICIT_PO" ? "Explicit reference matched" : "Unmatched"} />
                    <SummaryCard icon={<Clock3 size={17} />} label="PO BALANCE LEFT" value={money(result.matching.remaining_balance, matchedPO?.currency)} note={result.matching.balance_math} />
                    <SummaryCard icon={<ShieldCheck size={17} />} label="DUPLICATE CHECK" value={duplicate?.exact_duplicate ? "Exact duplicate" : duplicate?.possible_duplicate ? "Possible duplicate" : "No match found"} note={duplicate?.evidence[0] || "No matching invoice in lookback window"} tone={duplicate?.possible_duplicate || duplicate?.exact_duplicate ? "warning" : "normal"} />
                  </div>

                  <div className="section-tabs">
                    <button className="section-tab active" onClick={() => setActiveTab("decision")}><Activity size={15} /> Decision analysis</button>
                    <button className="section-tab" onClick={() => setActiveTab("ledger")}><Banknote size={15} /> Procurement ledger <span>{ledger?.purchase_orders.length ?? ""}</span></button>
                    <div className="tab-spacer" />
                    <span className="analysis-id">ANALYSIS <b>{activeScenarioData ? activeScenarioData.scenario_id.toUpperCase() : "CUSTOM UPLOAD"}</b></span>
                  </div>

                  <div className="analysis-grid">
                    <section className="panel extraction-panel">
                      <PanelHeading icon={<FileText size={16} />} title="Extracted fields" detail={label(result.extraction.source_method)} badgeClass="source-badge" />
                      <div className="extraction-fields">
                        <FieldRow name="Vendor" value={fields?.vendor_name} confidence={confidenceFor(result, "vendor_name")} missing={result.extraction.missing_fields.includes("vendor_name")} />
                        <FieldRow name="Invoice number" value={fields?.invoice_number} confidence={confidenceFor(result, "invoice_number")} missing={result.extraction.missing_fields.includes("invoice_number")} />
                        <FieldRow name="Invoice date" value={fields?.invoice_date} confidence={confidenceFor(result, "invoice_date")} missing={result.extraction.missing_fields.includes("invoice_date")} />
                        <FieldRow name="Currency" value={fields?.currency} confidence={confidenceFor(result, "currency")} missing={result.extraction.missing_fields.includes("currency")} />
                        <FieldRow name="PO number" value={fields?.po_number || (result.matching.match_type === "INFERRED_PO" ? `Inferred · ${matchedPO?.po_number}` : null)} confidence={confidenceFor(result, "po_number")} missing={result.extraction.missing_fields.includes("po_number")} inferred={result.matching.match_type === "INFERRED_PO"} />
                        <FieldRow name="Subtotal" value={fields?.subtotal != null ? money(fields.subtotal, fields.currency || "USD") : null} confidence={confidenceFor(result, "subtotal")} missing={result.extraction.missing_fields.includes("subtotal")} />
                        <FieldRow name="Tax" value={fields?.tax != null ? money(fields.tax, fields.currency || "USD") : null} confidence={confidenceFor(result, "tax")} missing={result.extraction.missing_fields.includes("tax")} />
                        <FieldRow name="Invoice total" value={fields?.total != null ? money(fields.total, fields.currency || "USD") : null} confidence={confidenceFor(result, "total")} missing={result.extraction.missing_fields.includes("total")} />
                        <FieldRow name="Tax treatment" value={fields?.tax_treatment ? label(fields.tax_treatment) : null} confidence={confidenceFor(result, "tax_treatment")} missing={result.extraction.missing_fields.includes("tax_treatment")} ambiguous={result.extraction.ambiguous_fields.includes("tax_treatment")} />
                      </div>
                      {fields?.lines && fields.lines.length > 0 && (
                        <div className="line-items">
                          <div className="line-items-heading">INVOICE LINE ITEMS <span>{fields.lines.length}</span></div>
                          {fields.lines.map((line, index) => (
                            <div className="line-item" key={`${line.description}-${index}`}>
                              <span>{line.description}</span>
                              <strong>{money(line.amount, fields.currency || "USD")}</strong>
                            </div>
                          ))}
                        </div>
                      )}
                      {result.extraction.text_excerpt && result.extraction.source_method !== "FIXTURE" && (
                        <details className="source-excerpt">
                          <summary>View extracted source text</summary>
                          <pre>{result.extraction.text_excerpt}</pre>
                        </details>
                      )}
                    </section>

                    <section className="panel reconciliation-panel">
                      <PanelHeading icon={<Search size={16} />} title="PO reconciliation" detail={result.matching.match_type === "INFERRED_PO" ? "Inference basis" : "Match & balance"} badgeClass="neutral-badge" />
                      <div className={`match-callout ${result.matching.match_type === "INFERRED_PO" ? "match-inferred" : ""}`}>
                        <div className="match-callout-icon">{result.matching.match_type === "INFERRED_PO" ? <Search size={16} /> : <CheckCircle2 size={16} />}</div>
                        <div>
                          <strong>{label(result.matching.match_type)}</strong>
                          <span>{matchedPO ? `${matchedPO.po_number} · ${matchedPO.vendor_name}` : "No matching PO found"}</span>
                        </div>
                      </div>
                      {matchedPO && (
                        <div className="balance-equation">
                          <div className="balance-values">
                            <div><span>PO VALUE</span><strong>{money(matchedPO.amount, matchedPO.currency)}</strong></div>
                            <span className="math-operator">−</span>
                            <div><span>PREVIOUSLY APPROVED</span><strong>{money(result.matching.approved_prior_amount, matchedPO.currency)}</strong></div>
                            <span className="math-operator">=</span>
                            <div className="balance-current"><span>REMAINING</span><strong>{money(result.matching.remaining_balance, matchedPO.currency)}</strong></div>
                          </div>
                          <div className="balance-progress-track"><div style={{ width: `${Math.min(100, Math.max(0, ((matchedPO.amount - (result.matching.remaining_balance || 0)) / (matchedPO.amount || 1)) * 100))}%` }} /></div>
                          <p>{result.matching.balance_math}</p>
                        </div>
                      )}
                      {result.matching.inference_basis.length > 0 && (
                        <div className="inference-list">
                          {result.matching.inference_basis.map((basis) => <div key={basis}><Check size={13} />{basis}</div>)}
                        </div>
                      )}
                      <div className="duplicate-detail">
                        <div className="duplicate-heading"><Fingerprint size={15} /><strong>Duplicate detection</strong><span className={`mini-status ${duplicate?.possible_duplicate || duplicate?.exact_duplicate ? "mini-warning" : ""}`}>{duplicate?.possible_duplicate || duplicate?.exact_duplicate ? "REVIEW" : "CLEAR"}</span></div>
                        {duplicate?.evidence.length ? duplicate.evidence.map((item) => <p className="duplicate-evidence" key={item}><AlertTriangle size={13} />{item}</p>) : <p className="muted-copy">No exact or near-duplicate invoices detected for this vendor.</p>}
                      </div>
                      {result.matching.candidate_pos.length > 0 && (
                        <details className="candidate-list">
                          <summary>Other vendor PO candidates <span>{result.matching.candidate_pos.length}</span></summary>
                          {result.matching.candidate_pos.map((candidate) => (
                            <div className="candidate-row" key={candidate.po_number}>
                              <strong>{candidate.po_number}</strong>
                              <span>{money(candidate.remaining_balance)} left</span>
                              <span>{Math.round(candidate.score * 100)}% match</span>
                            </div>
                          ))}
                        </details>
                      )}
                    </section>
                  </div>

                  <section className="panel rules-panel">
                    <div className="rules-heading-row">
                      <PanelHeading icon={<ShieldCheck size={16} />} title="Policy rule evaluation" detail="Every check, transparently scored" badgeClass="neutral-badge" />
                      <div className="rules-count"><span className="pass-dot" /> {result.rules.filter((rule) => rule.passed).length} passed <span className="fail-dot" /> {result.rules.filter((rule) => !rule.passed).length} need attention</div>
                    </div>
                    <div className="rules-table-wrap">
                      <table className="rules-table">
                        <thead><tr><th>RULE</th><th>EXPECTED</th><th>ACTUAL</th><th>VARIANCE</th><th>STATUS</th></tr></thead>
                        <tbody>
                          {result.rules.map((rule) => <RuleRow key={rule.rule_id} rule={rule} />)}
                        </tbody>
                      </table>
                    </div>
                  </section>

                  <div className="audit-footer">
                    <div><LockKeyhole size={13} /> Audit trail complete <span>·</span> {result.pipeline.length} pipeline stages recorded</div>
                    <button onClick={() => {
                      const blob = new Blob([JSON.stringify(result, null, 2)], { type: "application/json" });
                      const url = URL.createObjectURL(blob);
                      const anchor = document.createElement("a");
                      anchor.href = url;
                      anchor.download = `${fields?.invoice_number || "invoice"}-decision.json`;
                      anchor.click();
                      URL.revokeObjectURL(url);
                    }}><ArrowDownToLine size={13} /> Export audit JSON</button>
                  </div>
                </>
              ) : (
                <div className="empty-state"><FileText size={28} /><h2>Ready to review an invoice</h2><p>Choose a scenario or upload a PDF to see the full decision trace.</p></div>
              )}
            </>
          )}
        </div>
      </main>
    </div>
  );
}

function SummaryCard({ icon, label: title, value, note, tone = "normal" }) {
  return (
    <div className={`summary-card ${tone === "warning" ? "summary-warning" : ""}`}>
      <div className="summary-top"><span className="summary-icon">{icon}</span><span>{title}</span></div>
      <strong className="summary-value">{value}</strong>
      <small title={note}>{note}</small>
    </div>
  );
}

function PanelHeading({ icon, title, detail, badgeClass }) {
  return (
    <div className="panel-heading">
      <div className="panel-title"><span className="panel-heading-icon">{icon}</span><h3>{title}</h3></div>
      <span className={badgeClass}>{detail}</span>
    </div>
  );
}

function confidenceFor(result, field) {
  return result.extraction.field_confidence.find((item) => item.field === field);
}

function FieldRow({ name, value, confidence, missing, inferred, ambiguous }) {
  const lowConfidence = Boolean(confidence && confidence.confidence > 0 && confidence.confidence < 0.8);
  const statusText = inferred ? "INFERRED" : ambiguous ? "AMBIGUOUS" : missing || !value ? "MISSING" : lowConfidence ? `${Math.round(confidence.confidence * 100)}%` : null;
  return (
    <div className={`field-row ${missing || !value ? "field-missing" : ""}`}>
      <span className="field-name">{name}</span>
      <span className="field-value">{value || <em>Not found</em>}</span>
      {statusText && <span className={`field-flag ${inferred ? "flag-inferred" : ambiguous || missing || !value ? "flag-warning" : ""}`}>{statusText}</span>}
      {!statusText && confidence && <span className="field-confidence">{Math.round(confidence.confidence * 100)}%</span>}
    </div>
  );
}

function RuleRow({ rule }) {
  return (
    <tr>
      <td><div className="rule-name">{rule.rule}</div><div className="rule-reason">{rule.reason}</div></td>
      <td>{ruleValue(rule.expected)}</td>
      <td>{ruleValue(rule.actual)}</td>
      <td>{rule.variance == null ? "—" : `${rule.variance > 0 ? "+" : ""}${(rule.variance * 100).toFixed(2)}%`}</td>
      <td>
        <span className={`rule-status ${rule.passed ? "rule-pass" : "rule-fail"}`}>
          {rule.passed ? <CheckCircle2 size={13} /> : <AlertCircle size={13} />}
          {rule.passed ? "Passed" : "Review"}
        </span>
      </td>
    </tr>
  );
}

function LedgerPanel({ ledger, onBack }) {
  if (!ledger) {
    return <div className="loading-card"><LoaderCircle className="spin" /><span>Loading procurement ledger…</span></div>;
  }
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow"><Banknote size={13} /> PROCUREMENT DATA</div>
          <h1>Procurement ledger</h1>
          <p>Purchase orders, vendor approvals, and prior invoice activity.</p>
        </div>
        <button className="secondary-button" onClick={onBack}><ArrowRight size={14} className="arrow-back" /> Back to decision</button>
      </div>
      <div className="ledger-stats">
        <SummaryCard icon={<Banknote size={17} />} label="OPEN PURCHASE ORDERS" value={String(ledger.purchase_orders.filter((po) => po.status === "OPEN").length)} note="Available for invoice matching" />
        <SummaryCard icon={<BadgeCheck size={17} />} label="APPROVED VENDORS" value={String(ledger.vendors.filter((vendor) => vendor.approved).length)} note={`${ledger.vendors.length} vendors in master`} />
        <SummaryCard icon={<FileCheck2 size={17} />} label="HISTORICAL INVOICES" value={String(ledger.prior_invoices.length)} note="Approved or pending records" />
      </div>
      <section className="panel ledger-panel">
        <PanelHeading icon={<Banknote size={16} />} title="Purchase orders" detail={`${ledger.purchase_orders.length} records`} badgeClass="neutral-badge" />
        <div className="rules-table-wrap">
          <table className="rules-table ledger-table">
            <thead><tr><th>PO NUMBER</th><th>VENDOR</th><th>COMMITTED</th><th>LINE ITEMS</th><th>STATUS</th></tr></thead>
            <tbody>{ledger.purchase_orders.map((po) => (
              <tr key={po.po_number}>
                <td><strong className="ledger-po">{po.po_number}</strong></td>
                <td>{po.vendor_name}</td>
                <td>{money(po.amount, po.currency)}</td>
                <td>{po.lines.length} items · {po.tax_treatment.replaceAll("_", " ").toLowerCase()}</td>
                <td><span className="rule-status rule-pass"><CheckCircle2 size={13} />{label(po.status)}</span></td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      </section>
      <div className="analysis-grid ledger-grid">
        <section className="panel ledger-panel">
          <PanelHeading icon={<BadgeCheck size={16} />} title="Vendor master" detail={`${ledger.vendors.length} vendors`} badgeClass="neutral-badge" />
          <div className="vendor-list">{ledger.vendors.map((vendor) => (
            <div className="vendor-row" key={vendor.vendor_id}>
              <div className="vendor-initials">{vendor.name.split(/\s+/).slice(0, 2).map((part) => part[0]).join("")}</div>
              <div className="vendor-text"><strong>{vendor.name}</strong><span>{vendor.vendor_id} · {vendor.currency}</span></div>
              <span className={`vendor-status ${vendor.approved ? "vendor-approved" : "vendor-unapproved"}`}>{vendor.approved ? "APPROVED" : "NOT APPROVED"}</span>
            </div>
          ))}</div>
        </section>
        <section className="panel ledger-panel">
          <PanelHeading icon={<Clock3 size={16} />} title="Prior invoices" detail="Historical activity" badgeClass="neutral-badge" />
          <div className="prior-list">{ledger.prior_invoices.map((invoice) => (
            <div className="prior-row" key={`${invoice.vendor_id}-${invoice.invoice_number}`}>
              <div className="prior-icon"><FileText size={15} /></div>
              <div className="prior-text"><strong>{invoice.invoice_number}</strong><span>{invoice.vendor_name} · {invoice.invoice_date}</span><small>{invoice.po_number || "No PO"}</small></div>
              <div className="prior-amount"><strong>{money(invoice.amount)}</strong><span>{label(invoice.status)}</span></div>
            </div>
          ))}</div>
        </section>
      </div>
    </>
  );
}

export default App;
