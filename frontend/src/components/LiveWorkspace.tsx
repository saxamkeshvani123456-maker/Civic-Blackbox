"use client";

import { useEffect, useState, useMemo } from "react";
import {
  InvestigationResponse,
  InvestigationProgressEvent,
  InvestigationStep,
  InvestigationStatus,
} from "@/lib/types";
import { subscribeInvestigationStream, getInvestigation } from "@/lib/api";
import {
  Activity,
  CheckCircle2,
  AlertCircle,
  Clock,
  Database,
  ArrowRight,
  Layers,
  ShieldCheck,
  RefreshCw,
  Terminal,
  FileText,
  Copy,
  Check,
  Cpu,
  Search,
  ExternalLink,
  ChevronRight,
  AlertTriangle,
  Radio,
  MapPin,
  Calendar,
  CloudRain,
  Waves,
  Building2,
  Newspaper,
  Archive,
} from "lucide-react";
import { useToast } from "./ToastContext";

interface LiveWorkspaceProps {
  investigationId: string;
  initialData?: InvestigationResponse | null;
  onViewReport: (investigationId: string) => void;
}

interface PipelineStageDef {
  stageNumber: number;
  id: string;
  title: string;
  description: string;
  stepTypes: string[];
}

const PIPELINE_STAGES: PipelineStageDef[] = [
  {
    stageNumber: 1,
    id: "scoping",
    title: "1. Incident Scope & Geocoding",
    description: "Parsing inquiry into spatio-temporal bounds and incident classifications.",
    stepTypes: ["PLANNING", "INITIALIZATION", "GEOLOCATION_PARSE"],
  },
  {
    stageNumber: 2,
    id: "selection",
    title: "2. Selecting Public Connectors",
    description: "Evaluating required physical and institutional datasets (weather, flood, OSM, news, archive).",
    stepTypes: ["CONNECTOR_SELECTION", "TOOL_SELECTION"],
  },
  {
    stageNumber: 3,
    id: "querying",
    title: "3. Querying Public Datasets",
    description: "Executing live upstream queries with bounded retries and cryptographic payload hashing.",
    stepTypes: ["CONNECTOR_QUERY", "LIVE_FETCH", "CACHE_FETCH"],
  },
  {
    stageNumber: 4,
    id: "retrieval",
    title: "4. Retrieving Historical Records",
    description: "Extracting verified observations, reanalysis grids, infrastructure geometry, and web snapshots.",
    stepTypes: ["HISTORICAL_EXTRACTION", "WAYBACK_EXTRACTION", "OSM_EXTRACTION"],
  },
  {
    stageNumber: 5,
    id: "ingestion",
    title: "5. Ingesting & Embedding Evidence",
    description: "Computing deterministic telemetry and generating 768-dimensional Gemini embeddings in Qdrant.",
    stepTypes: ["EVIDENCE_INGESTION", "VECTOR_EMBEDDING"],
  },
  {
    stageNumber: 6,
    id: "semantic",
    title: "6. Performing Semantic Retrieval",
    description: "Executing cosine vector search to retrieve relevant evidence records for citation grounding.",
    stepTypes: ["RAG_RETRIEVAL", "SEMANTIC_SEARCH"],
  },
  {
    stageNumber: 7,
    id: "gaps",
    title: "7. Identifying Claims & Data Gaps",
    description: "Detecting missing administrative notifications, offline rain gauges, and unrecorded telemetry.",
    stepTypes: ["GAP_IDENTIFICATION", "CLAIM_EXTRACTION"],
  },
  {
    stageNumber: 8,
    id: "contradictions",
    title: "8. Detecting Contradictions & Tensions",
    description: "Cross-corroborating media reports against numerical sensor reanalysis and mapped baselines.",
    stepTypes: ["CONTRADICTION_DETECTION", "CROSS_SOURCE_ANALYSIS"],
  },
  {
    stageNumber: 9,
    id: "synthesis",
    title: "9. Building Investigation Dossier",
    description: "Compiling 12-section official dossier with NetworkX knowledge graph and Leaflet spatial map.",
    stepTypes: ["REPORT_SYNTHESIS", "COMPILATION"],
  },
];

interface EvaluatedStage extends PipelineStageDef {
  state: "PENDING" | "RUNNING" | "COMPLETED" | "FAILED";
  message: string;
  details?: Record<string, unknown>;
  timestamp?: string | null;
  matchingSteps: InvestigationStep[];
}

export default function LiveWorkspace({
  investigationId,
  initialData,
  onViewReport,
}: LiveWorkspaceProps) {
  const { showToast } = useToast();
  const [investigation, setInvestigation] = useState<InvestigationResponse | null>(
    initialData || null
  );
  const [steps, setSteps] = useState<InvestigationStep[]>(
    initialData?.steps || []
  );
  const [status, setStatus] = useState<InvestigationStatus>(
    initialData?.status || "PLANNING"
  );
  const [liveMessages, setLiveMessages] = useState<string[]>([]);
  const [isCompleted, setIsCompleted] = useState<boolean>(
    initialData?.status === "COMPLETED"
  );
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState(false);

  // Subscribe to live SSE stream
  useEffect(() => {
    let isSubscribed = true;

    // Refresh full investigation object
    getInvestigation(investigationId)
      .then((inv) => {
        if (isSubscribed) {
          setInvestigation(inv);
          if (inv.steps) setSteps(inv.steps);
          if (inv.status) {
            setStatus(inv.status);
            if (inv.status === "COMPLETED") setIsCompleted(true);
          }
        }
      })
      .catch((err) => {
        console.warn("Initial investigation fetch notice:", err);
      });

    const unsubscribe = subscribeInvestigationStream(investigationId, {
      onEvent: (event: InvestigationProgressEvent) => {
        if (!isSubscribed) return;

        if (event.message) {
          setLiveMessages((prev) => [
            ...prev,
            `[${new Date().toLocaleTimeString()}] ${event.message}`,
          ]);
        }

        if (event.step) {
          setSteps((prev) => {
            const existingIdx = prev.findIndex(
              (s) => s.step_number === event.step!.step_number
            );
            if (existingIdx >= 0) {
              const updated = [...prev];
              updated[existingIdx] = event.step!;
              return updated;
            }
            return [...prev, event.step!];
          });
        }

        if (event.status) {
          setStatus(event.status);
          if (event.status === "COMPLETED") {
            setIsCompleted(true);
            showToast("Investigation Completed", "Full dossier is ready for inspection", "success");
            getInvestigation(investigationId)
              .then((inv) => {
                if (isSubscribed) setInvestigation(inv);
              })
              .catch(() => {});
          } else if (event.status === "FAILED") {
            setErrorMsg(event.message || "Autonomous investigation terminated prematurely.");
            showToast("Investigation Failed", event.message, "warning");
          }
        }
      },
      onError: (err: Error) => {
        if (!isSubscribed) return;
        // Non-fatal stream closure
      },
    });

    return () => {
      isSubscribed = false;
      unsubscribe();
    };
  }, [investigationId, showToast]);

  const copyId = () => {
    navigator.clipboard.writeText(investigationId);
    setCopiedId(true);
    showToast("Investigation ID Copied", investigationId, "success");
    setTimeout(() => setCopiedId(false), 2000);
  };

  // Evaluate the 9 pipeline stages
  const evaluatedStages: EvaluatedStage[] = useMemo(() => {
    return PIPELINE_STAGES.map((def, idx) => {
      const matching = steps.filter((s) => def.stepTypes.includes(s.step_type));
      const hasFailed = matching.some((s) => s.status === "FAILED");
      const hasSuccess = matching.some((s) => s.status === "SUCCESS");
      const hasRunning = matching.some((s) => s.status === "RUNNING");

      let state: "PENDING" | "RUNNING" | "COMPLETED" | "FAILED" = "PENDING";
      let msg = def.description;
      let timestamp = matching[matching.length - 1]?.timestamp_utc || null;

      if (hasFailed) {
        state = "FAILED";
        msg = matching.find((s) => s.status === "FAILED")?.description || "Stage encountered errors.";
      } else if (hasSuccess) {
        state = "COMPLETED";
        msg = matching[matching.length - 1]?.description || "Stage completed successfully.";
      } else if (hasRunning) {
        state = "RUNNING";
        msg = matching.find((s) => s.status === "RUNNING")?.description || "Executing upstream operations...";
      } else if (isCompleted) {
        state = "COMPLETED";
        msg = "Stage completed.";
      } else if (idx === 0 && steps.length === 0) {
        state = "RUNNING";
        msg = "Parsing inquiry requirements...";
      }

      return {
        ...def,
        state,
        message: msg,
        timestamp,
        matchingSteps: matching,
      };
    });
  }, [steps, isCompleted]);

  // Extract connector outcomes if report or steps present
  const connectorAudits = investigation?.report?.connector_audits || {};
  const coverageStatus = investigation?.report?.coverage_status || "ANALYZING_COVERAGE";
  const evidenceCount = investigation?.report?.supporting_evidence?.length || 0;

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      {/* =====================================================================
          HEADER COMMAND CONSOLE
          ===================================================================== */}
      <div className="bg-[#090d16] border border-editorial-border rounded-xl p-6 sm:p-8 shadow-2xl relative overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-editorial-border text-xs font-mono">
          <div className="flex items-center space-x-2.5">
            <span className="bg-signal-950 text-signal-400 border border-signal-800 px-2.5 py-0.5 rounded font-bold tracking-wider uppercase">
              ACTIVE COMMAND WORKSPACE
            </span>
            <div className="flex items-center space-x-1 text-ivory-400">
              <span className="text-ivory-500">CASE ID:</span>
              <span className="font-mono text-ivory-100 font-semibold">{investigationId}</span>
              <button
                onClick={copyId}
                className="text-ivory-500 hover:text-ivory-200 transition-colors p-0.5 cursor-pointer"
                title="Copy Case ID"
              >
                {copiedId ? (
                  <Check className="w-3.5 h-3.5 text-emerald-400" />
                ) : (
                  <Copy className="w-3.5 h-3.5" />
                )}
              </button>
            </div>
          </div>

          <div className="flex items-center space-x-3 font-mono text-xs">
            {isCompleted ? (
              <span className="bg-emerald-950/90 text-emerald-300 border border-emerald-700 px-2.5 py-1 rounded font-bold flex items-center space-x-1.5">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                <span>INVESTIGATION COMPLETED</span>
              </span>
            ) : status === "FAILED" ? (
              <span className="bg-rose-950/90 text-rose-300 border border-rose-700 px-2.5 py-1 rounded font-bold flex items-center space-x-1.5">
                <AlertCircle className="w-3.5 h-3.5 text-rose-400" />
                <span>INVESTIGATION TERMINATED</span>
              </span>
            ) : (
              <span className="bg-signal-950/90 text-signal-400 border border-signal-800 px-2.5 py-1 rounded font-bold flex items-center space-x-1.5">
                <span className="w-2 h-2 rounded-full bg-signal-400 animate-pulse" />
                <span>AUTONOMOUS AGENT ACTIVE</span>
              </span>
            )}

            {isCompleted && (
              <button
                onClick={() => onViewReport(investigationId)}
                className="px-4 py-1.5 rounded bg-signal-600 hover:bg-signal-500 text-white font-semibold transition-all cursor-pointer flex items-center space-x-1.5 shadow-glow"
              >
                <span>OPEN FULL DOSSIER</span>
                <ArrowRight className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>

        {/* Title & Metadata Strip */}
        <div className="mt-5 space-y-3">
          <div className="flex flex-wrap items-center gap-3 text-xs font-mono text-signal-400 uppercase">
            <span className="flex items-center space-x-1">
              <MapPin className="w-3.5 h-3.5" />
              <span>{investigation?.plan?.location_name || "Location resolved"}</span>
            </span>
            <span>&bull;</span>
            <span className="flex items-center space-x-1">
              <Calendar className="w-3.5 h-3.5" />
              <span>
                {investigation?.plan?.start_date || "2024-07-01"} &rarr;{" "}
                {investigation?.plan?.end_date || "2024-07-05"}
              </span>
            </span>
            <span>&bull;</span>
            <span className="text-ivory-400">
              Coverage:{" "}
              <strong className="text-ivory-200">
                {coverageStatus.replace(/_/g, " ")}
              </strong>
            </span>
          </div>

          <h1 className="font-serif text-2xl sm:text-3xl font-bold text-ivory-50 leading-tight">
            {investigation?.plan?.inquiry || investigation?.query || `Investigation ${investigationId}`}
          </h1>
        </div>
      </div>

      {/* =====================================================================
          UPSTREAM CONNECTOR OUTCOMES AUDIT STRIP
          ===================================================================== */}
      {Object.keys(connectorAudits).length > 0 && (
        <div className="bg-[#090d16] border border-editorial-border rounded-xl p-5 space-y-3">
          <div className="flex items-center justify-between text-xs font-mono">
            <span className="font-bold text-ivory-300 uppercase tracking-wider flex items-center space-x-1.5">
              <ShieldCheck className="w-4 h-4 text-signal-500" />
              <span>Public Connector Outcomes Audit</span>
            </span>
            <span className="text-[11px] text-ivory-500">
              Zero synthetic evidence policy enforced
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5 font-mono text-[11px]">
            {Object.entries(connectorAudits).map(([prov, audit]) => {
              const isLive = audit.outcome === "LIVE_SUCCESS";
              const isFallback = audit.outcome === "FALLBACK_CACHE";
              const isFailed = audit.outcome === "FAILED";

              return (
                <div
                  key={prov}
                  className={`p-3 rounded border flex flex-col justify-between space-y-1.5 ${
                    isLive
                      ? "bg-emerald-950/30 border-emerald-800/60 text-emerald-200"
                      : isFallback
                      ? "bg-amber-950/30 border-amber-800/60 text-amber-200"
                      : isFailed
                      ? "bg-rose-950/30 border-rose-800/60 text-rose-200"
                      : "bg-[#0c101a] border-editorial-border text-ivory-400"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold truncate text-[10px] text-ivory-100">{prov}</span>
                    <span
                      className={`text-[9px] px-1.5 py-0.2 rounded font-bold uppercase ${
                        isLive
                          ? "bg-emerald-900 text-emerald-300"
                          : isFallback
                          ? "bg-amber-900 text-amber-300"
                          : isFailed
                          ? "bg-rose-900 text-rose-300"
                          : "bg-gray-800 text-gray-400"
                      }`}
                    >
                      {audit.outcome}
                    </span>
                  </div>

                  <p className="text-[10px] text-ivory-400 truncate">
                    {audit.http_status ? `HTTP ${audit.http_status}` : "Direct Cache"} ·{" "}
                    {audit.is_cached ? "Cached" : "Live Uncached"}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* =====================================================================
          9-STAGE INVESTIGATION SEQUENCE TRACKER
          ===================================================================== */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left 8 Cols: 9-Stage Pipeline */}
        <div className="lg:col-span-8 bg-[#090d16] border border-editorial-border rounded-xl p-6 space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-editorial-border text-xs font-mono">
            <span className="font-bold text-ivory-200 uppercase tracking-wider flex items-center space-x-2">
              <Layers className="w-4 h-4 text-signal-500" />
              <span>9-Stage Forensic Execution Pipeline</span>
            </span>
            <span className="text-[11px] text-ivory-500">
              {evaluatedStages.filter((s) => s.state === "COMPLETED").length} of 9 Complete
            </span>
          </div>

          <div className="space-y-3">
            {evaluatedStages.map((stage) => {
              const isRunning = stage.state === "RUNNING";
              const isCompletedStage = stage.state === "COMPLETED";
              const isFailedStage = stage.state === "FAILED";

              return (
                <div
                  key={stage.id}
                  className={`p-3.5 rounded-lg border transition-all ${
                    isRunning
                      ? "bg-[#111726] border-signal-500/60 shadow-md ring-1 ring-signal-500/30"
                      : isCompletedStage
                      ? "bg-[#0b0f19] border-white/5"
                      : isFailedStage
                      ? "bg-rose-950/30 border-rose-900/60"
                      : "bg-[#080c14] border-white/5 opacity-60"
                  }`}
                >
                  <div className="flex items-center justify-between text-xs font-mono mb-1">
                    <div className="flex items-center space-x-2">
                      {isCompletedStage ? (
                        <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                      ) : isRunning ? (
                        <span className="w-3.5 h-3.5 rounded-full border-2 border-signal-500 border-t-transparent animate-spin shrink-0" />
                      ) : isFailedStage ? (
                        <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
                      ) : (
                        <div className="w-3.5 h-3.5 rounded-full border border-ivory-600 shrink-0" />
                      )}
                      <span className="font-semibold text-ivory-100">{stage.title}</span>
                    </div>

                    <span
                      className={`text-[9px] uppercase px-1.5 py-0.2 rounded font-bold ${
                        isCompletedStage
                          ? "bg-emerald-950 text-emerald-400 border border-emerald-800"
                          : isRunning
                          ? "bg-signal-950 text-signal-400 border border-signal-800 animate-pulse"
                          : isFailedStage
                          ? "bg-rose-950 text-rose-400 border border-rose-800"
                          : "text-ivory-600"
                      }`}
                    >
                      {stage.state}
                    </span>
                  </div>

                  <p className="font-serif text-[12px] text-ivory-300 ml-6 leading-relaxed">
                    {stage.message}
                  </p>
                </div>
              );
            })}
          </div>
        </div>

        {/* Right 4 Cols: Live SSE Activity Terminal */}
        <div className="lg:col-span-4 bg-[#090d16] border border-editorial-border rounded-xl p-5 flex flex-col justify-between space-y-4">
          <div className="space-y-2">
            <div className="flex items-center justify-between pb-2 border-b border-editorial-border text-xs font-mono">
              <span className="font-bold text-ivory-300 uppercase tracking-wider flex items-center space-x-1.5">
                <Terminal className="w-4 h-4 text-signal-500" />
                <span>Live Event Stream</span>
              </span>
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            </div>

            <div className="bg-[#05080e] border border-white/5 rounded-md p-3 h-[420px] overflow-y-auto font-mono text-[11px] text-ivory-300 space-y-2">
              {liveMessages.length === 0 ? (
                <div className="text-ivory-600 italic">
                  Awaiting SSE progress stream events from backend...
                </div>
              ) : (
                liveMessages.map((msg, idx) => (
                  <div key={idx} className="border-b border-white/5 pb-1 leading-snug">
                    {msg}
                  </div>
                ))
              )}
            </div>
          </div>

          {/* Quick Action Button */}
          {isCompleted && (
            <button
              onClick={() => onViewReport(investigationId)}
              className="w-full py-3 rounded-md bg-signal-600 hover:bg-signal-500 text-white font-mono text-xs font-bold tracking-wider transition-all cursor-pointer flex items-center justify-center space-x-2 shadow-glow"
            >
              <FileText className="w-4 h-4" />
              <span>VIEW 12-SECTION DOSSIER</span>
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
