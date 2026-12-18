import ResearchAudit from "./ResearchAudit";
import { useState, useEffect, useCallback } from "react";
import {
  fetchProject,
  fetchDemoFlow,
  fetchComparison,
  fetchQwenConfig,
  fetchDataQuality,
  fetchModules,
  fetchTickerProfile,
  fetchProviderHealth,
  fetchValidationTimeline,
  fetchMacroMini,
  fetchMarketPulseMini,
  fetchFiccMini,
  type ProjectInfo,
  type DemoFlow,
  type ComparisonResult,
  type QwenConfig,
  type DataQualityReport,
  type ModuleSnapshotGridData,
  type TickerProfile,
  type ProviderHealthData,
  type ValidationTimelineData,
  type MacroMiniPanelData,
  type MarketPulseMiniPanelData,
  type FiccMiniPanelData,
} from "./api";
import OverlayComparisonPanel from "./components/equity/OverlayComparisonPanel";
import DataQualityPanel from "./components/DataQualityPanel";
import ModuleSnapshotGrid from "./components/ModuleSnapshotGrid";
import TickerProfilePanel from "./components/TickerProfilePanel";
import ProviderHealthPanel from "./components/ProviderHealthPanel";
import ValidationTimeline from "./components/ValidationTimeline";
import MacroMiniPanel from "./components/MacroMiniPanel";
import MarketPulseMiniPanel from "./components/MarketPulseMiniPanel";
import FiccMiniPanel from "./components/FiccMiniPanel";
import FiveModelResearchCockpit from "./components/llm/FiveModelResearchCockpit";
import MacroRiskContextPanel from "./components/macro/MacroRiskContextPanel";
import ResearchOpsConsole from "./components/research-ops/ResearchOpsConsole";
import DataLineageExplorer from "./components/data-lineage/DataLineageExplorer";
import PaperGatewayDemo from "./components/paper-gateway/PaperGatewayDemo";
import BtcThreeLayerStack from "./components/btc/BtcThreeLayerStack";

const TICKERS = ["MA", "NVDA"];

type TabId =
  | "audit"
  | "overview"
  | "llm"
  | "macro"
  | "research-ops"
  | "data-lineage"
  | "paper-gateway"
  | "btc";

const TABS: { id: TabId; label: string }[] = [
  { id: "overview", label: "Equity samples" },
  { id: "macro", label: "Macro Risk" },
  { id: "research-ops", label: "Research Ops" },
  { id: "data-lineage", label: "Data Lineage" },
  { id: "paper-gateway", label: "Paper Gateway" },
  { id: "btc", label: "BTC Stack" },
];

function App() {
  const [project, setProject] = useState<ProjectInfo | null>(null);
  const [demoFlow, setDemoFlow] = useState<DemoFlow | null>(null);
  const [qwenCfg, setQwenCfg] = useState<QwenConfig | null>(null);
  const [dataQuality, setDataQuality] = useState<DataQualityReport | null>(null);
  const [modules, setModules] = useState<ModuleSnapshotGridData | null>(null);
  const [providerHealth, setProviderHealth] = useState<ProviderHealthData | null>(null);
  const [timeline, setTimeline] = useState<ValidationTimelineData | null>(null);
  const [macro, setMacro] = useState<MacroMiniPanelData | null>(null);
  const [marketPulse, setMarketPulse] = useState<MarketPulseMiniPanelData | null>(null);
  const [ficc, setFicc] = useState<FiccMiniPanelData | null>(null);
  const [selected, setSelected] = useState<string>("");
  const [comparison, setComparison] = useState<ComparisonResult | null>(null);
  const [tickerProfile, setTickerProfile] = useState<TickerProfile | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<TabId>("audit");

  useEffect(() => {
    if (activeTab !== "overview") return;
    fetchProject().then(setProject).catch(() => {});
    fetchDemoFlow().then(setDemoFlow).catch(() => {});
    fetchQwenConfig().then(setQwenCfg).catch(() => {});
    fetchDataQuality().then(setDataQuality).catch(() => {});
    fetchModules().then(setModules).catch(() => {});
    fetchProviderHealth().then(setProviderHealth).catch(() => {});
    fetchValidationTimeline().then(setTimeline).catch(() => {});
    fetchMacroMini().then(setMacro).catch(() => {});
    fetchMarketPulseMini().then(setMarketPulse).catch(() => {});
    fetchFiccMini().then(setFicc).catch(() => {});
  }, [activeTab]);

  const handleCompare = useCallback(async () => {
    if (!selected) return;
    setLoading(true);
    setError(null);
    setTickerProfile(null);
    try {
      const [comp, profile] = await Promise.all([
        fetchComparison(selected),
        fetchTickerProfile(selected).catch(() => null),
      ]);
      setComparison(comp);
      setTickerProfile(profile);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  }, [selected]);

  const ev = comparison?.evidence;

  return (
    <div className={activeTab === "audit" ? "lab light" : "lab"}>
      <header className="mast">
        <div>
          <h1><img src="/pantheon.webp" alt="" />Pantheon Research Lab</h1>
          <nav data-testid="main-nav" aria-label="Research tools">
            <button aria-pressed={activeTab === "audit"} onClick={() => setActiveTab("audit")}>Research audit</button>
            <button aria-pressed={activeTab === "llm"} onClick={() => setActiveTab("llm")}>Five models</button>
            <select aria-label="More examples" value={TABS.some(t => t.id === activeTab) ? activeTab : ""}
              onChange={e => setActiveTab(e.target.value as TabId)}>
              <option disabled value="">Examples</option>
              {TABS.map(t => <option key={t.id} value={t.id}>{t.label}</option>)}
            </select>
          </nav>
        </div>
      </header>
      <main className="app">
      {activeTab === "audit" && <ResearchAudit />}
      {activeTab === "llm" && <FiveModelResearchCockpit />}
      {activeTab === "macro" && <MacroRiskContextPanel />}
      {activeTab === "research-ops" && <ResearchOpsConsole />}
      {activeTab === "data-lineage" && <DataLineageExplorer />}
      {activeTab === "paper-gateway" && <PaperGatewayDemo />}
      {activeTab === "btc" && <BtcThreeLayerStack />}

      {activeTab === "overview" && (
      <div className="view" data-testid="view-overview">
      {/* Four-layer architecture */}
      <section className="card">
        <h2>Four-Layer Architecture</h2>
        <div className="arch-layers">
          {(project?.architecture_layers ||
            demoFlow?.architecture_layers || [
              "Strategy",
              "Information",
              "Signal",
              "Trading",
            ]).map((layer, i, arr) => (
            <div key={layer} className="arch-layer">
              <span className="layer-num">{i + 1}</span>
              <span className="layer-name">{layer}</span>
              {i < arr.length - 1 && <span className="arch-arrow">→</span>}
            </div>
          ))}
        </div>
        <p className="arch-desc">
          Strategy → Information (evidence pack) → Signal (dual-LLM overlay) →
          Trading — every signal gated by human review.
        </p>
      </section>

      {/* System scope — module snapshot grid */}
      {modules && (
        <section className="card">
          <h2>System Scope — Module Snapshots</h2>
          <p className="section-lead">
            Explore sample research inputs and availability across markets.
          </p>
          <ModuleSnapshotGrid grid={modules} />
        </section>
      )}

      {/* Multi-asset context mini panels */}
      {(macro || marketPulse || ficc) && (
        <section className="card">
          <h2>Multi-Asset Context (Context-Only)</h2>
          <p className="section-lead">
            Illustrative panels showing the shape of Pantheon Research's Macro, TA, and FICC modules.
            Not investment advice. Values are bundled samples, not live feeds.
          </p>
          <div className="mini-panels-grid">
            {macro && <MacroMiniPanel data={macro} />}
            {marketPulse && <MarketPulseMiniPanel data={marketPulse} />}
            {ficc && <FiccMiniPanel data={ficc} />}
          </div>
        </section>
      )}

      {/* Provider Health */}
      {providerHealth && (
        <section className="card">
          <ProviderHealthPanel data={providerHealth} />
        </section>
      )}

      {/* Qwen config */}
      {qwenCfg && (
        <section className="card">
          <h2>Qwen Integration</h2>
          <div className="alibaba-grid">
            <div className="alibaba-item">
              <span className="label">Model</span>
              <span className="value">{qwenCfg.model}</span>
            </div>
            <div className="alibaba-item">
              <span className="label">Base URL</span>
              <span className="value cfg-url">{qwenCfg.base_url}</span>
            </div>
            <div className="alibaba-item">
              <span className="label">Prompt / Schema</span>
              <span className="value">
                {qwenCfg.prompt_version} · {qwenCfg.output_schema_version}
              </span>
            </div>
            <div className="alibaba-item">
              <span className="label">Integration</span>
              <span className="value">{qwenCfg.integration_type}</span>
            </div>
          </div>
        </section>
      )}

      {/* Research-Ops mini: data quality */}
      {dataQuality && (
        <section className="card">
          <h2>Research-Ops · Data Quality</h2>
          <DataQualityPanel report={dataQuality} />
        </section>
      )}

      {/* Validation Timeline */}
      {timeline && (
        <section className="card">
          <ValidationTimeline data={timeline} />
        </section>
      )}

      {/* Ticker panel */}
      <section className="card">
        <h2>Run a Dual-Model Comparison</h2>
        <div className="ticker-panel">
          {TICKERS.map((t) => (
            <button
              key={t}
              className={`ticker-btn ${selected === t ? "selected" : ""}`}
              onClick={() => setSelected(t)}
            >
              {t}
            </button>
          ))}
          <button
            className="run-btn"
            onClick={handleCompare}
            disabled={!selected || loading}
          >
            {loading ? "Analyzing…" : "Run Comparison"}
          </button>
        </div>
        {error && <div className="error-box">{error}</div>}
      </section>

      {/* Ticker Profile (production-feel) */}
      {tickerProfile && (
        <section className="card">
          <h2>Ticker Profile</h2>
          <TickerProfilePanel profile={tickerProfile} />
        </section>
      )}

      {/* Evidence pack */}
      {ev && (
        <section className="card">
          <h2>
            Evidence Pack — {ev.company_name} ({ev.ticker})
          </h2>
          <p className="meta">
            {ev.exchange} · {ev.sector} · {ev.industry}
            {comparison?.evidence_hash && (
              <>
                {" "}
                · <code className="oc-hash">{comparison.evidence_hash.slice(0, 22)}…</code>
              </>
            )}
          </p>
          <p>{ev.summary}</p>
          <div className="metrics-grid">
            {ev.pe_ratio != null && <span>P/E: {ev.pe_ratio}</span>}
            {ev.pb_ratio != null && <span>P/B: {ev.pb_ratio}</span>}
            {ev.roic_pct != null && <span>ROIC: {ev.roic_pct}%</span>}
            {ev.fcf_ttm_usd != null && (
              <span>FCF: ${ev.fcf_ttm_usd.toLocaleString()}</span>
            )}
            {ev.revenue_growth_yoy_pct != null && (
              <span>Rev Growth: {ev.revenue_growth_yoy_pct}%</span>
            )}
            {ev.gross_margin_pct != null && (
              <span>Gross Margin: {ev.gross_margin_pct}%</span>
            )}
            {ev.net_margin_pct != null && (
              <span>Net Margin: {ev.net_margin_pct}%</span>
            )}
            {ev.debt_to_equity != null && <span>D/E: {ev.debt_to_equity}</span>}
          </div>
        </section>
      )}

      {/* Dual-model comparison */}
      {comparison && (
        <section className="card">
          <h2>Qwen vs DeepSeek — Overlay Comparison</h2>
          <OverlayComparisonPanel comparison={comparison} />
        </section>
      )}

      {/* Safety statement */}
      <section className="card safety-card">
        <h2>Safety Statement</h2>
        <p className="safety-text">
          LLMs do not execute trades; a human remains the portfolio manager.
        </p>
        <p className="safety-text">
          Lab examples use demonstration data. Results do not reproduce production ratings.
        </p>
      </section>
      </div>
      )}

      <footer>
        <p>
          Apache-2.0 · Pantheon Research Lab ·{" "}
          <a
            href="https://github.com/0xjacobzhao-byte/pantheon-research-lab"
            target="_blank"
            rel="noopener noreferrer"
          >
            GitHub
          </a>
        </p>
      </footer>
      </main>
    </div>
  );
}

export default App;
