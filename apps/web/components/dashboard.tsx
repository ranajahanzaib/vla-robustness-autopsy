"use client";

import {
  Activity, AlertTriangle, ArrowRight, ArrowUpRight, Atom,
  BarChart3, Boxes, Check, CheckCircle2, ChevronDown, ChevronLeft, ChevronRight,
  CircleHelp, ClipboardList, Command, Database, Download, ExternalLink, Eye,
  FileBarChart2, FlaskConical, Gauge, Grid2X2, Layers3, ListFilter,
  Moon, Play, Plus, Radio, RefreshCw, Search, Settings2,
  ShieldAlert, SlidersHorizontal, Sun, Video, X,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { scaleLinear, interpolateRgb } from "d3";
import {
  createColumnHelper,
  stockFeatures,
  type ColumnDef,
} from "@tanstack/react-table";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { api, type Capabilities, type Experiment, type Registry, type RobustnessMetric, type Rollout, type Summary } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable } from "@/components/data-table";
import { RobustnessChart } from "@/components/robustness-chart";
import { SpatialStage } from "@/components/spatial-stage";

const nav = [
  { id: "overview", label: "Overview", icon: Gauge },
  { id: "experiments", label: "Experiments", icon: ClipboardList },
  { id: "matrix", label: "Robustness Matrix", icon: Grid2X2 },
  { id: "failures", label: "Failure Autopsy", icon: ShieldAlert },
  { id: "replay", label: "Replay Studio", icon: Video },
  { id: "tasks", label: "Task Intelligence", icon: Atom },
  { id: "perturbations", label: "Perturbation Lab", icon: FlaskConical },
  { id: "detectors", label: "Detector Validation", icon: Eye },
  { id: "verdict", label: "Engineering Verdict", icon: CheckCircle2 },
  { id: "reports", label: "Reports", icon: FileBarChart2 },
  { id: "datasets", label: "Datasets & Models", icon: Boxes },
  { id: "settings", label: "Settings", icon: Settings2 },
] as const;

type Section = (typeof nav)[number]["id"];

const familyNames: Record<string, string> = {
  camera: "Camera",
  robot_pose: "Robot initial pose",
  object_layout: "Object & layout",
  language: "Language",
  lighting: "Lighting",
  background: "Background",
  sensor_noise: "Sensor noise",
};

function percent(value: number | null | undefined) {
  return value == null ? "—" : `${(value * 100).toFixed(1)}%`;
}

function interval(value: [number, number] | null | undefined) {
  return value ? `${percent(value[0])} – ${percent(value[1])}` : "Not available";
}

function useStoredState<T extends string | boolean>(key: string, initial: T) {
  const subscribe = useCallback((callback: () => void) => {
    window.addEventListener("storage", callback);
    window.addEventListener("autopsy-preference-change", callback);
    return () => {
      window.removeEventListener("storage", callback);
      window.removeEventListener("autopsy-preference-change", callback);
    };
  }, []);
  const getSnapshot = useCallback(() => {
    const stored = localStorage.getItem(key);
    return stored === null ? initial : JSON.parse(stored) as T;
  }, [initial, key]);
  const getServerSnapshot = useCallback(() => initial, [initial]);
  const value = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
  const setValue = useCallback((next: T) => {
    localStorage.setItem(key, JSON.stringify(next));
    window.dispatchEvent(new Event("autopsy-preference-change"));
  }, [key]);
  return [value, setValue] as const;
}

export function Dashboard() {
  const queryClient = useQueryClient();
  const [section, setSection] = useState<Section>("overview");
  const [collapsed, setCollapsed] = useStoredState<boolean>("autopsy-nav-collapsed", false);
  const [theme, setTheme] = useStoredState<"dark" | "light">("autopsy-theme", "dark");
  const [severity, setSeverity] = useState("all");
  const [search, setSearch] = useState("");
  const [commandOpen, setCommandOpen] = useState(false);
  const [selectedId, setSelectedId] = useState("");
  const commandRef = useRef<HTMLInputElement>(null);

  const registryQuery = useQuery({ queryKey: ["registry"], queryFn: () => api<Registry>("/api/v1/experiments"), refetchInterval: 15_000 });
  const capabilitiesQuery = useQuery({ queryKey: ["capabilities"], queryFn: () => api<Capabilities>("/api/v1/capabilities") });
  const items = registryQuery.data?.items ?? [];
  const activeId = items.some((item) => item.id === selectedId) ? selectedId : items[0]?.id ?? "";
  const active = items.find((item) => item.id === activeId);
  const summaryQuery = useQuery({ queryKey: ["summary", activeId], queryFn: () => api<Summary>(`/api/v1/experiments/${encodeURIComponent(activeId)}/summary`), enabled: Boolean(activeId) });
  const rolloutsQuery = useQuery({ queryKey: ["rollouts", activeId], queryFn: () => api<{ items: Rollout[]; total: number }>(`/api/v1/rollouts?experiment_id=${encodeURIComponent(activeId)}&limit=200`), enabled: Boolean(activeId) });
  const capabilities = capabilitiesQuery.data;
  const summary = summaryQuery.data;
  const rollouts = rolloutsQuery.data?.items ?? [];

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
    document.documentElement.classList.toggle("light", theme === "light");
  }, [theme]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setCommandOpen((open) => !open);
      }
      if (event.key === "Escape") setCommandOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (commandOpen) commandRef.current?.focus();
  }, [commandOpen]);

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["registry"] });
    void queryClient.invalidateQueries({ queryKey: ["summary"] });
    void queryClient.invalidateQueries({ queryKey: ["rollouts"] });
  };

  const status = registryQuery.isError ? "API unavailable" : registryQuery.isPending ? "Connecting" : "Local API online";
  const sectionLabel = nav.find((item) => item.id === section)?.label ?? "Overview";

  return (
    <div className={`app-shell ${collapsed ? "nav-collapsed" : ""}`}>
      <a className="skip-link" href="#main">Skip to workspace</a>
      <aside className="sidebar" aria-label="Primary navigation">
        <div className="brand-row">
          <div className="brand-mark" aria-hidden="true"><span>V</span><i /></div>
          {!collapsed && <div className="brand-type"><strong>VLA <em>Autopsy</em></strong><small>ROBUSTNESS WORKSPACE</small></div>}
          <Button variant="ghost" size="icon" className="collapse-control" aria-label={collapsed ? "Expand navigation" : "Collapse navigation"} onClick={() => setCollapsed(!collapsed)}>{collapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}</Button>
        </div>
        <div className="workspace-label">{!collapsed && "RESEARCH WORKSPACE"}</div>
        <nav className="side-nav" aria-label="Workspace sections">
          {nav.map(({ id, label, icon: Icon }) => (
            <button key={id} type="button" className={`nav-link ${section === id ? "is-active" : ""}`} aria-current={section === id ? "page" : undefined} title={collapsed ? label : undefined} onClick={() => setSection(id)}>
              <Icon size={17} strokeWidth={1.8} /><span>{label}</span>{id === "failures" && summary?.failure_cases?.length ? <small className="nav-count">{summary.failure_cases.length}</small> : null}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-state"><span className={`state-dot ${registryQuery.isError ? "is-error" : ""}`} />{!collapsed && <span>{status}</span>}</div>
          {!collapsed && <div className="sidebar-foot">SIMULATION RESEARCH<br />NOT DEPLOYMENT CERTIFICATION</div>}
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <div className="breadcrumb"><span>VLA AUTOPSY</span><ChevronRight size={13} /><b>{sectionLabel.toUpperCase()}</b></div>
          <div className="top-controls">
            <label className="experiment-select-wrap">
              <span className="sr-only">Active experiment</span>
              <Activity size={14} />
              <select aria-label="Active experiment" value={activeId} onChange={(event) => setSelectedId(event.target.value)}>
                <option value="">No experiment selected</option>
                {items.map((item) => <option value={item.id} key={item.id}>{item.plan.config.name ?? item.id}</option>)}
              </select>
              <ChevronDown size={13} />
            </label>
            <Button variant="ghost" size="sm" className="command-button" onClick={() => setCommandOpen(true)}><Search size={14} /><span>Search</span><kbd>⌘ K</kbd></Button>
            <Button variant="ghost" size="icon" aria-label="Refresh workspace data" onClick={refresh}><RefreshCw size={15} /></Button>
            <Button variant="ghost" size="icon" aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`} onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>{theme === "dark" ? <Sun size={15} /> : <Moon size={15} />}</Button>
            <div className="freshness"><span className={`state-dot ${registryQuery.isError ? "is-error" : ""}`} /><span>{registryQuery.isError ? "OFFLINE" : "LIVE REGISTRY"}</span></div>
          </div>
        </header>

        <main id="main" className="workspace-main">
          <div className="context-strip">
            <span className="context-item"><span className="context-label">MODEL</span><b>{active?.plan.config.model?.repo_id ?? "No checkpoint selected"}</b></span>
            <span className="context-separator" />
            <span className="context-item"><span className="context-label">TASK SUITE</span><b>{active?.plan.config.environment?.id ?? "No suite selected"}</b></span>
            <span className="context-separator" />
            <span className="context-item"><span className="context-label">REVISION</span><code>{active?.manifest_hash.slice(0, 10) ?? "—"}</code></span>
            <span className="context-spacer" />
            <label className="filter-select"><ListFilter size={13} /><span className="context-label">SEVERITY</span><select value={severity} onChange={(event) => setSeverity(event.target.value)}><option value="all">All</option><option value="mild">Mild</option><option value="moderate">Moderate</option><option value="severe">Severe</option></select></label>
          </div>

          <AnimatePresence mode="wait">
            <motion.div key={section} initial={{ opacity: 0, y: 5 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }} transition={{ duration: 0.16 }}>
              <SectionView
                section={section}
                active={active}
                items={items}
                summary={summary}
                summaryLoading={summaryQuery.isPending}
                summaryError={summaryQuery.error instanceof Error ? summaryQuery.error.message : ""}
                rollouts={rollouts}
                rolloutsLoading={rolloutsQuery.isPending}
                capabilities={capabilities}
                capabilitiesLoading={capabilitiesQuery.isPending}
                severity={severity}
                search={search}
                setSearch={setSearch}
                refresh={refresh}
              />
            </motion.div>
          </AnimatePresence>

          <footer className="page-footer"><span><b>VLA AUTOPSY</b><i>·</i> EVIDENCE-LED ROBOTICS EVALUATION</span><span>Simulation evidence does not establish real-world success.</span><a href="/api/v1/capabilities" target="_blank" rel="noreferrer">API capabilities <ExternalLink size={12} /></a></footer>
        </main>
      </div>

      <AnimatePresence>
        {commandOpen && <motion.div className="command-scrim" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onMouseDown={(event) => { if (event.target === event.currentTarget) setCommandOpen(false); }}>
          <motion.div className="command-dialog" role="dialog" aria-modal="true" aria-labelledby="command-title" initial={{ opacity: 0, y: 8, scale: 0.99 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: 5 }}>
            <h2 id="command-title" className="sr-only">Search workspace</h2>
            <div className="command-input"><Search size={17} /><input ref={commandRef} placeholder="Search sections and experiments…" value={search} onChange={(event) => setSearch(event.target.value)} /><kbd>ESC</kbd><Button size="icon" variant="ghost" aria-label="Close search" onClick={() => setCommandOpen(false)}><X size={15} /></Button></div>
            <div className="command-results"><span className="eyebrow">SECTIONS</span>
              {nav.filter((item) => item.label.toLowerCase().includes(search.toLowerCase())).map(({ id, label, icon: Icon }) => <button key={id} type="button" onClick={() => { setSection(id); setCommandOpen(false); }}><Icon size={15} /><span>{label}</span><ArrowRight size={13} /></button>)}
              {items.filter((item) => (item.plan.config.name ?? item.id).toLowerCase().includes(search.toLowerCase())).map((item) => <button key={item.id} type="button" onClick={() => { setSelectedId(item.id); setSection("overview"); setCommandOpen(false); }}><Activity size={15} /><span>{item.plan.config.name ?? item.id}</span><code>{item.id}</code></button>)}
              {!nav.some((item) => item.label.toLowerCase().includes(search.toLowerCase())) && !items.some((item) => (item.plan.config.name ?? item.id).toLowerCase().includes(search.toLowerCase())) && <p className="command-no-results">No matching sections or experiments.</p>}
            </div>
            <div className="command-hint"><span><kbd>↵</kbd> open section</span><span><kbd>↑ ↓</kbd> navigate</span><span><kbd>ESC</kbd> close</span></div>
          </motion.div>
        </motion.div>}
      </AnimatePresence>
    </div>
  );
}

function SectionView(props: {
  section: Section;
  active?: Experiment;
  items: Experiment[];
  summary?: Summary;
  summaryLoading: boolean;
  summaryError: string;
  rollouts: Rollout[];
  rolloutsLoading: boolean;
  capabilities?: Capabilities;
  capabilitiesLoading: boolean;
  severity: string;
  search: string;
  setSearch(value: string): void;
  refresh(): void;
}) {
  const { section, active, summary, rollouts, capabilities, severity } = props;
  const metrics = (summary?.robustness_metrics ?? []).filter((metric) => severity === "all" || metric.severity === severity);
  switch (section) {
    case "overview": return <Overview {...props} metrics={metrics} />;
    case "experiments": return <ExperimentsView {...props} />;
    case "matrix": return <MatrixView metrics={metrics} />;
    case "failures": return <FailuresView rollouts={rollouts} loading={props.rolloutsLoading} />;
    case "replay": return <ReplayView rollouts={rollouts} loading={props.rolloutsLoading} />;
    case "tasks": return <TasksView summary={summary} loading={props.summaryLoading} />;
    case "perturbations": return <PerturbationLab onCreated={props.refresh} />;
    case "detectors": return <DetectorView />;
    case "verdict": return <VerdictView summary={summary} loading={props.summaryLoading} />;
    case "reports": return <ReportsView active={active} />;
    case "datasets": return <DatasetsView capabilities={capabilities} loading={props.capabilitiesLoading} />;
    case "settings": return <SettingsView />;
    default: return <Overview {...props} metrics={metrics} />;
  }
}

function PageHeading({ eyebrow, title, subtitle, right }: { eyebrow: string; title: string; subtitle: string; right?: React.ReactNode }) {
  return <div className="page-heading"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{subtitle}</p></div>{right}</div>;
}

function Overview({ active, items, summary, summaryLoading, summaryError, capabilities, capabilitiesLoading, metrics }: {
  active?: Experiment; items: Experiment[]; summary?: Summary; summaryLoading: boolean; summaryError: string;
  capabilities?: Capabilities; capabilitiesLoading: boolean; metrics: RobustnessMetric[];
}) {
  const nominal = summary?.baseline_metrics;
  const mostSensitive = [...metrics].filter((metric) => metric.paired_breakage_rate !== null).sort((a, b) => (b.paired_breakage_rate ?? -1) - (a.paired_breakage_rate ?? -1))[0];
  const failureN = Object.values(summary?.failure_class_counts ?? {}).reduce((sum, value) => sum + value, 0);
  const isFixture = summary?.provenance?.kind === "synthetic_test_fixture";
  return <>
    <PageHeading eyebrow="EVALUATION OVERVIEW" title="Robustness at a glance" subtitle="Observed outcomes, paired degradation and evidence quality for the selected evaluation." right={<Badge variant={summary?.results_available ? (isFixture ? "warning" : "success") : "warning"}><span className="status-dot" />{summary?.results_available ? (isFixture ? "SYNTHETIC FIXTURE" : "OBSERVED RESULTS") : "NO EXECUTED RESULTS"}</Badge>} />
    {!capabilities?.simulation.available && <div className="runtime-banner"><div className="banner-icon"><AlertTriangle size={17} /></div><div><strong>Policy execution is not available in this environment</strong><p>{capabilities?.simulation.reason ?? (capabilitiesLoading ? "Checking the local simulator runtime…" : "The simulator capability endpoint is unavailable.")}</p></div><Badge variant="warning">PLAN ONLY</Badge></div>}
    {summaryError && <div className="inline-error" role="alert"><CircleHelp size={15} />{summaryError}</div>}
    <section className="metric-grid" aria-label="Selected experiment metrics">
      <Metric label="Nominal success" value={percent(nominal?.rate)} detail={nominal ? `${nominal.successes} / ${nominal.n} valid rollouts · 95% CI ${interval(nominal.wilson_95)}` : "No valid nominal outcomes"} tone="cyan" loading={summaryLoading} />
      <Metric label="Paired breakage" value={mostSensitive ? percent(mostSensitive.paired_breakage_rate) : "—"} detail={mostSensitive ? `${familyNames[mostSensitive.perturbation] ?? mostSensitive.perturbation} · ${mostSensitive.paired_breakage_denominator} baseline successes` : "Requires valid matched pairs"} tone="amber" loading={summaryLoading} />
      <Metric label="Observed rollouts" value={String(summary?.source_rollout_count ?? 0)} detail={`${active?.planned_rollouts ?? 0} planned · ${summary?.valid_policy_outcomes ?? 0} valid outcomes`} tone="neutral" loading={summaryLoading} />
      <Metric label="Failure records" value={String(failureN)} detail={failureN ? `${Object.keys(summary?.failure_class_counts ?? {}).length} evidence-backed classes` : "No classified policy failures"} tone="rose" loading={summaryLoading} />
    </section>
    <section className="overview-grid">
      <Card className="chart-card">
        <CardHeader><div><div className="panel-eyebrow"><span className="tiny-signal" />ROBUSTNESS SIGNATURE</div><CardTitle>Success by controlled stressor</CardTitle><CardDescription>Each point uses matched observations for its perturbation and severity.</CardDescription></div><Badge variant="info"><BarChart3 size={12} />DATA DERIVED</Badge></CardHeader>
        <CardContent><RobustnessChart metrics={metrics} /><div className="chart-foot"><span><i className="legend-swatch cyan" />Perturbed success</span><span><i className="legend-swatch muted" />Missing cohorts remain unevaluated</span><span className="sample-foot">{summary?.matched_perturbation_pairs ?? 0} matched pairs</span></div></CardContent>
      </Card>
      <Card className="verdict-card">
        <CardHeader><div><div className="panel-eyebrow">ENGINEERING VERDICT</div><CardTitle>Evidence decision</CardTitle></div><CheckCircle2 size={17} className="muted-icon" /></CardHeader>
        <CardContent>
          <div className="verdict-state"><span className={`verdict-mark ${summary?.engineering_verdict.verdict === "insufficient_evidence" || !summary ? "is-warn" : ""}`}><ShieldAlert size={18} /></span><div><strong>{summary?.engineering_verdict.verdict.replaceAll("_", " ") ?? "Insufficient evidence"}</strong><small>Rule v{summary?.engineering_verdict.rule_version ?? "1"} · research criteria only</small></div></div>
          <div className="verdict-reasons">{(summary?.engineering_verdict.reasons ?? ["Ingest executed rollouts to evaluate configured acceptance criteria."]).slice(0, 3).map((reason) => <p key={reason}><span />{reason}</p>)}</div>
          <div className="verdict-bottom"><span>Deployment certification</span><Badge variant="warning">NEVER IMPLIED</Badge></div>
        </CardContent>
      </Card>
    </section>
    <section className="overview-lower">
      <Card>
        <CardHeader><div><div className="panel-eyebrow">PERTURBATION COVERAGE</div><CardTitle>Evaluation dimensions</CardTitle><CardDescription>Only observed matched cohorts receive a rate.</CardDescription></div><Layers3 size={16} className="muted-icon" /></CardHeader>
        <CardContent className="coverage-list">{Object.keys(familyNames).map((family) => {
          const row = metrics.filter((metric) => metric.perturbation === family && metric.paired_n > 0).sort((a, b) => ["mild", "moderate", "severe"].indexOf(a.severity) - ["mild", "moderate", "severe"].indexOf(b.severity))[0];
          return <div className="coverage-row" key={family}><span className="coverage-icon"><Atom size={13} /></span><span className="coverage-name">{familyNames[family]}</span>{row ? <><span className="coverage-rate">{percent(row.perturbed?.rate)}</span><Badge variant={row.paired_breakage_rate && row.paired_breakage_rate > 0.1 ? "warning" : "info"}>{row.severity} · n={row.paired_n}</Badge></> : <Badge>NOT EVALUATED</Badge>}</div>;
        })}</CardContent>
      </Card>
      <Card>
        <CardHeader><div><div className="panel-eyebrow">FAILURE EVIDENCE</div><CardTitle>Observed classifications</CardTitle><CardDescription>Rules require supporting rollout evidence.</CardDescription></div><ShieldAlert size={16} className="muted-icon" /></CardHeader>
        <CardContent>{Object.keys(summary?.failure_class_counts ?? {}).length ? <div className="failure-list">{Object.entries(summary!.failure_class_counts).sort((a, b) => b[1] - a[1]).map(([name, count]) => <div className="failure-row" key={name}><span className="failure-mark"><AlertTriangle size={13} /></span><span>{name.replaceAll("_", " ")}</span><strong>{count}</strong><div className="failure-bar"><i style={{ width: `${Math.max(6, 100 * count / failureN)}%` }} /></div></div>)}</div> : <EmptyState icon={<ShieldAlert size={18} />} title="No classified failures" description="Failure attribution stays unknown until the ingested records include supported event evidence." />}</CardContent>
      </Card>
    </section>
    <div className="overview-meta"><span><Database size={13} />Local SQLite registry</span><span><Radio size={13} />{items.length} experiment plans</span><span><SlidersHorizontal size={13} />{active?.plan.config.tasks?.length ?? 0} task candidates</span><span className="meta-note">Plan status never contributes to performance metrics.</span></div>
  </>;
}

function Metric({ label, value, detail, tone, loading }: { label: string; value: string; detail: string; tone: string; loading: boolean }) {
  return <Card className={`metric-card metric-${tone}`}><CardContent><div className="metric-top"><span>{label}</span><ArrowUpRight size={14} /></div><div className="metric-value" aria-live="polite">{loading ? <span className="skeleton" /> : value}</div><div className="metric-detail">{loading ? "Loading observed records" : detail}</div></CardContent></Card>;
}

function EmptyState({ icon, title, description, action }: { icon: React.ReactNode; title: string; description: string; action?: React.ReactNode }) {
  return <div className="empty-state"><div className="empty-icon">{icon}</div><strong>{title}</strong><p>{description}</p>{action}</div>;
}

const experimentColumn = createColumnHelper<typeof stockFeatures, Experiment>();
// Accessor columns in one table carry distinct result types (string and number).
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const experimentColumns: ColumnDef<typeof stockFeatures, Experiment, any>[] = [
  experimentColumn.accessor((row) => row.plan.config.name ?? row.id, { id: "name", header: "EXPERIMENT", cell: (info) => <div className="table-primary"><strong>{info.getValue()}</strong><code>{info.row.original.id}</code></div> }),
  experimentColumn.accessor((row) => row.plan.config.model?.repo_id ?? "Unspecified", { id: "model", header: "MODEL / SUITE", cell: (info) => <div>{info.getValue()}<small className="table-subtext">{info.row.original.plan.config.environment?.id ?? "Environment unverified"}</small></div> }),
  experimentColumn.accessor("status", { header: "STATUS", cell: (info) => <Badge variant={info.getValue() === "completed" ? "success" : "warning"}>{info.getValue().replaceAll("_", " ")}</Badge> }),
  experimentColumn.accessor("planned_rollouts", { header: "PLANNED", cell: (info) => <span className="tabular">{info.getValue()}</span> }),
  experimentColumn.accessor("observed_rollouts", { header: "OBSERVED", cell: (info) => <span className="tabular">{info.getValue()}</span> }),
  experimentColumn.accessor("created_at", { header: "CREATED", cell: (info) => new Date(`${info.getValue()}Z`).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) }),
];

function ExperimentsView({ items, search, setSearch }: { items: Experiment[]; search: string; setSearch(value: string): void }) {
  return <><PageHeading eyebrow="EXPERIMENT MANAGEMENT" title="Experiment registry" subtitle="Deterministic plans and ingested observations stored in the local SQLite registry." right={<Badge><ClipboardList size={12} />{items.length} PLANS</Badge>} /><div className="toolbar"><div className="toolbar-search"><Search size={14} /><input aria-label="Filter experiments" placeholder="Filter experiments" value={search} onChange={(event) => setSearch(event.target.value)} /></div><Badge variant="info">LOCAL ONLY</Badge></div><Card><CardContent className="table-card-content"><DataTable data={items} columns={experimentColumns} search={search} empty="No experiment plans are stored. Create a plan in the Perturbation Lab; planning does not execute the policy." /></CardContent></Card></>;
}

function MatrixView({ metrics }: { metrics: RobustnessMetric[] }) {
  const families = [...new Set([...Object.keys(familyNames), ...metrics.map((row) => row.perturbation)])];
  const severities = [...new Set(metrics.map((row) => row.severity))];
  const colorScale = scaleLinear().domain([0, 1]).range([0, 1]).clamp(true);
  const tint = (breakage: number | null) => breakage === null ? "var(--matrix-empty)" : interpolateRgb("#123c3d", "#853c4b")(colorScale(breakage));
  return <><PageHeading eyebrow="PAIRED OUTCOME ANALYSIS" title="Robustness matrix" subtitle="Breakage is computed only among matched pairs that succeeded at baseline. Cell labels retain the denominator." right={<Badge variant="violet"><Grid2X2 size={12} />COHORT VIEW</Badge>} />
    {!metrics.length ? <Card><CardContent><EmptyState icon={<Grid2X2 size={18} />} title="No paired cohorts to display" description="The matrix reports missing data as unevaluated. Ingest paired nominal and perturbed rollouts to populate it." /></CardContent></Card> : <Card><CardContent className="matrix-card-content"><div className="matrix-legend"><span><i style={{ background: tint(0.02) }} />Lower breakage</span><span><i style={{ background: tint(0.3) }} />Higher breakage</span><span><i className="matrix-blank" />Not evaluated</span></div><div className="matrix-scroll"><table className="matrix-table"><thead><tr><th scope="col">PERTURBATION</th>{severities.map((level) => <th scope="col" key={level}>{level.toUpperCase()}</th>)}</tr></thead><tbody>{families.map((family) => <tr key={family}><th scope="row">{familyNames[family] ?? family}<small>{family}</small></th>{severities.map((level) => { const metric = metrics.find((row) => row.perturbation === family && row.severity === level); return <td key={level}><div className="matrix-cell" style={{ backgroundColor: tint(metric?.paired_breakage_rate ?? null) }} aria-label={metric ? `${familyNames[family] ?? family}, ${level}: ${percent(metric.paired_breakage_rate)} paired breakage among ${metric.paired_breakage_denominator} baseline successes` : `${familyNames[family] ?? family}, ${level}: not evaluated`}><strong>{percent(metric?.paired_breakage_rate)}</strong><span>{metric ? `${metric.baseline_success_to_perturbed_failure} / ${metric.paired_breakage_denominator} base successes` : "Not evaluated"}</span><small>{metric ? `n=${metric.paired_n} matched` : "No matched cohort"}</small></div></td>; })}</tr>)}</tbody></table></div></CardContent></Card>}
  </>;
}

function FailuresView({ rollouts, loading }: { rollouts: Rollout[]; loading: boolean }) {
  const failures = rollouts.filter((item) => item.observation?.outcome_status === "policy_failure");
  return <><PageHeading eyebrow="ROLLOUT INVESTIGATION" title="Failure autopsy" subtitle="Recorded policy failures with rule-backed classifications and linked artifacts." right={<Badge variant={failures.length ? "danger" : "default"}><ShieldAlert size={12} />{failures.length} FAILURES</Badge>} />
    {loading ? <LoadingPanel label="Loading rollout records…" /> : !failures.length ? <Card><CardContent><EmptyState icon={<ShieldAlert size={18} />} title="No observed failure records" description="This workspace does not infer a failure from an unexecuted plan. Ingest policy-failure observations to open a forensic cohort." /></CardContent></Card> : <div className="failure-workspace"><Card><CardHeader><div><div className="panel-eyebrow">ROLLOUT COHORT</div><CardTitle>Policy failure records</CardTitle></div><Badge variant="danger">{failures.length} OBSERVED</Badge></CardHeader><CardContent><div className="rollout-list">{failures.map((item) => <div className="rollout-list-row" key={item.rollout_id}><div className="failure-mark"><AlertTriangle size={13} /></div><div><strong>{item.task_id}</strong><small>{item.perturbation ? familyNames[item.perturbation] ?? item.perturbation : "Nominal"} · {item.severity} · seed {item.seed}</small></div><Badge variant="danger">{item.observation?.classification?.primary_class?.replaceAll("_", " ") ?? "Unclassified"}</Badge><code>{item.rollout_id}</code></div>)}</div></CardContent></Card><Card><CardHeader><div><div className="panel-eyebrow">EVIDENCE BOUNDARY</div><CardTitle>Classification status</CardTitle></div></CardHeader><CardContent><p className="body-copy">A rollout status does not establish a specific cause. Classifications appear only when the ingestion record includes evidence matching a supported rule.</p><div className="detail-pair"><span>Failure onsets</span><b>{failures.filter((item) => item.observation?.classification?.onset_s != null).length} with timestamp</b></div><div className="detail-pair"><span>Video artifacts</span><b>{failures.filter((item) => item.observation?.video_artifact).length} linked</b></div><div className="detail-pair"><span>Telemetry artifacts</span><b>{failures.filter((item) => item.observation?.telemetry_artifact).length} linked</b></div></CardContent></Card></div>}
  </>;
}

function ReplayView({ rollouts, loading }: { rollouts: Rollout[]; loading: boolean }) {
  const withVideo = rollouts.filter((item) => item.observation?.video_artifact);
  return <><PageHeading eyebrow="SYNCHRONIZED EXECUTION REVIEW" title="Replay studio" subtitle="Compare recorded nominal and perturbed executions when video and telemetry artifacts are available." right={<Badge variant="violet"><Video size={12} />ARTIFACT-DRIVEN</Badge>} />
    <div className="replay-grid"><Card className="replay-player"><CardHeader><div><div className="panel-eyebrow">VIDEO REPLAY</div><CardTitle>Observed execution</CardTitle></div><Badge>{withVideo.length} VIDEO ARTIFACTS</Badge></CardHeader><CardContent>{loading ? <LoadingPanel label="Loading rollout artifacts…" /> : withVideo.length ? <div className="video-list">{withVideo.map((item) => <div key={item.rollout_id} className="video-row"><Play size={15} /><div><strong>{item.task_id}</strong><small>{item.perturbation ?? "Nominal"} · seed {item.seed}</small></div><code>{item.rollout_id}</code></div>)}</div> : <EmptyState icon={<Video size={19} />} title="No recorded video artifacts" description="Replay controls remain unavailable until an observation export references an accessible video artifact." />}</CardContent></Card>
      <Card className="replay-spatial"><CardHeader><div><div className="panel-eyebrow">SPATIAL INSPECTOR</div><CardTitle>Trajectory reconstruction</CardTitle></div><Badge>SIMPLIFIED GEOMETRY ONLY</Badge></CardHeader><CardContent><SpatialStage /></CardContent></Card></div>
    <div className="replay-note"><CircleHelp size={14} />No robot animation is synthesized from plan metadata. Spatial geometry appears only when exported telemetry supplies verified coordinates.</div>
  </>;
}

function TasksView({ summary, loading }: { summary?: Summary; loading: boolean }) {
  const tasks = Object.entries(summary?.task_metrics ?? {});
  return <><PageHeading eyebrow="TASK-LEVEL ANALYSIS" title="Task intelligence" subtitle="Nominal task competence and sample counts from observed policy outcomes." right={<Badge variant="info"><Atom size={12} />TASK COHORTS</Badge>} />{loading ? <LoadingPanel label="Loading task cohorts…" /> : tasks.length ? <div className="task-grid">{tasks.map(([name, metric]) => <Card key={name}><CardHeader><div><div className="panel-eyebrow">TASK COHORT</div><CardTitle>{name}</CardTitle></div><Badge variant="success">{metric.n} OUTCOMES</Badge></CardHeader><CardContent><div className="task-rate">{percent(metric.rate)}</div><p className="metric-detail">Nominal success · {metric.successes}/{metric.n} · 95% CI {interval(metric.wilson_95)}</p><div className="task-progress"><i style={{ width: `${metric.rate * 100}%` }} /></div><div className="task-foot"><span>Representative rollouts</span><b>Not selected</b></div></CardContent></Card>)}</div> : <Card><CardContent><EmptyState icon={<Atom size={18} />} title="No task outcomes available" description="Task intelligence requires observed policy rollouts. Plans and recorded demonstrations are not policy performance." /></CardContent></Card>}</>;
}

function PerturbationLab({ onCreated }: { onCreated(): void }) {
  const queryClient = useQueryClient();
  const [task, setTask] = useState("CloseFridge");
  const [seedCount, setSeedCount] = useState(5);
  const [family, setFamily] = useState("camera");
  const [severity, setSeverity] = useState("moderate");
  const [name, setName] = useState("local-plan");
  const mutation = useMutation({
    mutationFn: (config: Record<string, unknown>) => api("/api/v1/experiments", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ config }) }),
    onSuccess: () => { void queryClient.invalidateQueries({ queryKey: ["registry"] }); onCreated(); },
  });
  const config = useMemo(() => ({
    name,
    model: { repo_id: "lerobot/smolvla_robocasa", revision: null },
    environment: { id: "robocasa365", revision: null, status: "unverified" },
    tasks: [task],
    seeds: Array.from({ length: Math.max(1, Math.min(100, seedCount)) }, (_, index) => index + 1),
    perturbations: [family],
    severity,
    verdict_criteria: { minimum_valid_baseline_rollouts: 20, minimum_baseline_success_rate: 0.8, maximum_paired_breakage_rate: 0.1 },
  }), [family, name, seedCount, severity, task]);
  return <><PageHeading eyebrow="EXPERIMENT DESIGN" title="Perturbation lab" subtitle="Create a deterministic plan for local execution. Planning never launches model inference or simulation." right={<Badge variant="warning"><FlaskConical size={12} />PLAN ONLY</Badge>} />
    <div className="lab-grid"><Card><CardHeader><div><div className="panel-eyebrow">CONFIGURATION</div><CardTitle>Paired study parameters</CardTitle><CardDescription>One nominal and one perturbed case per seed.</CardDescription></div><SlidersHorizontal size={16} className="muted-icon" /></CardHeader><CardContent><div className="form-grid"><label className="form-field span-two"><span>Plan name</span><input value={name} onChange={(event) => setName(event.target.value)} /></label><label className="form-field"><span>Task candidate</span><select value={task} onChange={(event) => setTask(event.target.value)}>{["CloseFridge", "OpenCabinet", "OpenDrawer", "TurnOffStove"].map((option) => <option key={option}>{option}</option>)}</select></label><label className="form-field"><span>Perturbation family</span><select value={family} onChange={(event) => setFamily(event.target.value)}>{Object.entries(familyNames).map(([key, label]) => <option value={key} key={key}>{label}</option>)}</select></label><label className="form-field"><span>Severity</span><select value={severity} onChange={(event) => setSeverity(event.target.value)}>{["mild", "moderate", "severe"].map((option) => <option key={option}>{option}</option>)}</select></label><label className="form-field"><span>Seed blocks</span><input type="number" min={1} max={100} value={seedCount} onChange={(event) => setSeedCount(Number(event.target.value))} /></label></div><div className="plan-size"><div><span>Planned cases</span><strong>{Math.max(1, seedCount) * 2}</strong></div><div><span>Nominal</span><strong>{Math.max(1, seedCount)}</strong></div><div><span>Perturbed</span><strong>{Math.max(1, seedCount)}</strong></div><Badge variant="warning">NOT EXECUTED</Badge></div><div className="form-footnote"><AlertTriangle size={14} />Simulator compatibility is unverified. This action writes a plan only.</div>{mutation.isError && <div className="inline-error" role="alert">{mutation.error.message}</div>}{mutation.isSuccess && <div className="inline-success" role="status"><Check size={14} />Plan saved to the local registry.</div>}<Button disabled={mutation.isPending || !name.trim()} onClick={() => mutation.mutate(config)}><Plus size={15} />{mutation.isPending ? "Saving plan…" : "Save experiment plan"}</Button></CardContent></Card>
      <Card><CardHeader><div><div className="panel-eyebrow">MANIFEST PREVIEW</div><CardTitle>Deterministic input</CardTitle></div><Badge variant="info">JSON</Badge></CardHeader><CardContent><pre className="manifest-preview">{JSON.stringify(config, null, 2)}</pre><div className="manifest-caption"><CheckCircle2 size={14} />Rollout identities are derived from this configuration and its seed list.</div></CardContent></Card></div>
  </>;
}

function DetectorView() {
  return <><PageHeading eyebrow="CLASSIFIER QUALITY" title="Detector validation" subtitle="Compare automated event rules with reviewed annotations before interpreting failure labels." right={<Badge variant="warning"><Eye size={12} />NOT VALIDATED</Badge>} /><Card><CardContent><EmptyState icon={<Eye size={18} />} title="No annotation corpus is configured" description="The current event taxonomy is rule based. Annotation workflows, inter-rater agreement and detector accuracy are not implemented." /></CardContent></Card></>;
}

function VerdictView({ summary, loading }: { summary?: Summary; loading: boolean }) {
  const verdict = summary?.engineering_verdict;
  return <><PageHeading eyebrow="ENGINEERING REVIEW" title="Evidence-based verdict" subtitle="Project-configured acceptance criteria with explicit uncertainty and supporting sample counts." right={<Badge variant={verdict?.verdict === "eligible_for_further_deployment_validation" ? "success" : "warning"}><ShieldAlert size={12} />{(verdict?.verdict ?? "INSUFFICIENT EVIDENCE").replaceAll("_", " ").toUpperCase()}</Badge>} />{loading ? <LoadingPanel label="Calculating from recorded outcomes…" /> : <div className="verdict-layout"><Card><CardHeader><div><div className="panel-eyebrow">DECISION RULE v{verdict?.rule_version ?? "1"}</div><CardTitle>{(verdict?.verdict ?? "Insufficient evidence").replaceAll("_", " ")}</CardTitle><CardDescription>Research evaluation status · not physical deployment certification</CardDescription></div><Gauge size={17} className="muted-icon" /></CardHeader><CardContent><div className="criteria-list">{Object.entries(verdict?.criteria ?? {}).map(([key, value]) => <div className="criterion-row" key={key}><span>{key.replaceAll("_", " ")}</span><b>{typeof value === "number" && value <= 1 ? percent(value) : value}</b><Badge variant="default">CONFIGURED</Badge></div>)}</div>{!Object.keys(verdict?.criteria ?? {}).length && <EmptyState icon={<CircleHelp size={18} />} title="No acceptance criteria" description="This experiment does not define a complete decision rule." />}</CardContent></Card><Card><CardHeader><div><div className="panel-eyebrow">REASONS & LIMITATIONS</div><CardTitle>Decision trace</CardTitle></div></CardHeader><CardContent>{(verdict?.reasons ?? ["Ingest observed rollout data to evaluate this experiment."]).map((reason) => <div className="reason-row" key={reason}><span className="reason-bullet"><ArrowRight size={12} /></span><p>{reason}</p></div>)}</CardContent></Card></div>}</>;
}

function ReportsView({ active }: { active?: Experiment }) {
  const [exported, setExported] = useState<{ url: string; json_url: string; csv_url: string } | null>(null);
  const mutation = useMutation({ mutationFn: () => api<{ url: string; json_url: string; csv_url: string }>("/api/v1/reports/export", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ experiment_id: active?.id }) }), onSuccess: setExported });
  return <><PageHeading eyebrow="PORTABLE ANALYSIS" title="Reports" subtitle="Export a self-contained report from observed rollout data. Plans alone cannot produce a report." right={<Badge variant="info"><FileBarChart2 size={12} />STATIC EXPORT</Badge>} /><Card><CardHeader><div><div className="panel-eyebrow">SELECTED EXPERIMENT</div><CardTitle>{active?.plan.config.name ?? "No experiment selected"}</CardTitle><CardDescription>{active ? `${active.observed_rollouts} observed rollout records` : "Select a saved experiment from the top bar."}</CardDescription></div><Button disabled={!active || !active.observed_rollouts || mutation.isPending} onClick={() => mutation.mutate()}><Download size={14} />{mutation.isPending ? "Generating…" : "Generate report"}</Button></CardHeader><CardContent>{mutation.isError && <div className="inline-error" role="alert">{mutation.error.message}</div>}{exported ? <div className="report-links"><a href={exported.url} target="_blank" rel="noreferrer"><FileBarChart2 size={15} />Open HTML report<ExternalLink size={12} /></a><a href={exported.json_url} target="_blank" rel="noreferrer"><Download size={15} />Analysis JSON</a><a href={exported.csv_url} target="_blank" rel="noreferrer"><Download size={15} />Robustness CSV</a></div> : <EmptyState icon={<FileBarChart2 size={18} />} title="No report generated" description={active?.observed_rollouts ? "Generate a portable report from this experiment's recorded outcomes." : "Import observed results before creating an analytical report."} />}</CardContent></Card></>;
}

function DatasetsView({ capabilities, loading }: { capabilities?: Capabilities; loading: boolean }) {
  const rows = [
    ["SmolVLA RoboCasa checkpoint", "lerobot/smolvla_robocasa", "Candidate · local weights not validated"],
    ["RoboCasa365", "RoboCasa via LeRobot", "Task names documented · simulator unavailable"],
    ["DROID", "Single-camera trajectory slice", "Repository, revision, schema and license unverified"],
    ["MG_100", "RoboCasa demonstrations", "Demonstrations are not policy outcomes"],
  ];
  return <><PageHeading eyebrow="MODEL & DATA PROVENANCE" title="Datasets and models" subtitle="Candidate sources and their verification status. No weights or datasets are bundled." right={<Badge variant="warning"><Database size={12} />PROVENANCE REQUIRED</Badge>} /><Card><CardHeader><div><div className="panel-eyebrow">SOURCE REGISTER</div><CardTitle>Candidate resources</CardTitle></div>{!loading && <Badge variant={capabilities?.simulation.available ? "success" : "warning"}>{capabilities?.simulation.available ? "RUNTIME AVAILABLE" : "RUNTIME UNAVAILABLE"}</Badge>}</CardHeader><CardContent><div className="source-list">{rows.map(([title, source, status]) => <div className="source-row" key={source}><div className="source-icon"><Database size={15} /></div><div><strong>{title}</strong><small>{source}</small></div><span className="source-status">{status}</span><a href="../DATASETS.md" target="_blank" rel="noreferrer" aria-label={`Read source status for ${title}`}><ExternalLink size={13} /></a></div>)}</div></CardContent></Card></>;
}

function SettingsView() {
  return <><PageHeading eyebrow="WORKSPACE PREFERENCES" title="Settings" subtitle="Display preferences are stored in this browser. Experiment records remain in the local SQLite registry." right={<Badge><Settings2 size={12} />LOCAL</Badge>} /><div className="settings-grid"><Card><CardHeader><div><div className="panel-eyebrow">DATA SOURCE</div><CardTitle>Local API</CardTitle></div><Radio size={16} className="muted-icon" /></CardHeader><CardContent><p className="body-copy">The dashboard reads data from the local VLA Autopsy API. It binds to loopback and is not a multi-user service.</p><div className="detail-pair"><span>API path</span><code>/api/v1</code></div><div className="detail-pair"><span>Persistence</span><b>SQLite</b></div></CardContent></Card><Card><CardHeader><div><div className="panel-eyebrow">KEYBOARD</div><CardTitle>Workspace shortcuts</CardTitle></div><Command size={16} className="muted-icon" /></CardHeader><CardContent><div className="shortcut-row"><span>Open search</span><kbd>⌘ K</kbd></div><div className="shortcut-row"><span>Close dialog</span><kbd>ESC</kbd></div><div className="shortcut-row"><span>Navigate sections</span><b>Use sidebar or search</b></div></CardContent></Card></div></>;
}

function LoadingPanel({ label }: { label: string }) {
  return <Card><CardContent><div className="loading-panel"><span className="spinner" />{label}</div></CardContent></Card>;
}
