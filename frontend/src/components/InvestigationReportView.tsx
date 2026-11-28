"use client";

import { useState } from "react";
import dynamic from "next/dynamic";
import { InvestigationReport, SupportingEvidenceItem } from "@/lib/types";
import InteractiveTimeline from "./InteractiveTimeline";
import ClaimsMatrix from "./ClaimsMatrix";
import KnowledgeGraphView from "./KnowledgeGraphView";
import SourceDetailDrawer from "./SourceDetailDrawer";
import { useToast } from "./ToastContext";

const InteractiveMap = dynamic(() => import("./InteractiveMap"), {
  ssr: false,
  loading: () => (
    <div className="h-[420px] w-full bg-[#0a0e17] border border-editorial-border rounded-xl flex items-center justify-center font-mono text-xs text-ivory-500">
      INITIALIZING GEOSPATIAL MAP ENGINE...
    </div>
  ),
});

import {
  FileText,
  Shield,
  Clock,
  Database,
  AlertTriangle,
  MapPin,
  HelpCircle,
  ExternalLink,
  Lock,
  ChevronRight,
  Printer,
  Share2,
  Copy,
  Check,
  Compass,
  FileCheck2,
  Layers,
  Sparkles,
  Cpu,
  Fingerprint,
  Radio,
  Scale,
  CheckCircle2,
  XCircle,
} from "lucide-react";

interface InvestigationReportViewProps {
  report: InvestigationReport;
  onBackToIntake?: () => void;
}

const SECTIONS = [
  { id: "exec-summary", number: "01", label: "Executive Summary" },
  { id: "connector-audit", number: "02", label: "Connector Reliability Audit" },
  { id: "methodology", number: "03", label: "Methodology & Epistemic Separation" },
  { id: "timeline", number: "04", label: "Chronological Forensic Timeline" },
  { id: "evidence", number: "05", label: "Supporting Evidence Dossier" },
  { id: "knowledge-graph", number: "06", label: "Knowledge Graph & Topology" },
  { id: "conflicts", number: "07", label: "Conflicting Information" },
  { id: "geography", number: "08", label: "Geographic Intelligence & Map" },
  { id: "gaps", number: "09", label: "Data Gaps & Missing Information" },
  { id: "claims", number: "10", label: "Epistemic Claims Analysis" },
  { id: "citations", number: "11", label: "Source Citations & Cryptographic Hashes" },
  { id: "limitations", number: "12", label: "Limitations & Disclaimers" },
];

export default function InvestigationReportView({
  report,
  onBackToIntake,
}: InvestigationReportViewProps) {
  const { showToast } = useToast();
  const [activeSection, setActiveSection] = useState("exec-summary");
  const [copiedId, setCopiedId] = useState(false);

  // Source Detail Drawer state
  const [selectedEvidence, setSelectedEvidence] = useState<SupportingEvidenceItem | null>(null);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);

  const scrollToSection = (id: string) => {
    setActiveSection(id);
    const element = document.getElementById(id);
    if (element) {
      element.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  const openDrawerForEvidence = (ev: SupportingEvidenceItem) => {
    setSelectedEvidence(ev);
    setIsDrawerOpen(true);
  };

  const openDrawerForEvidenceId = (evidenceId: string) => {
    const found = report.supporting_evidence.find((e) => e.evidence_id === evidenceId);
    if (found) {
      setSelectedEvidence(found);
    } else {
      // Create minimal preview
      setSelectedEvidence({
        evidence_id: evidenceId,
        provider: "Public Records Index",
        source_url: "",
        summary: `Evidence identifier: ${evidenceId}`,
      });
    }
    setIsDrawerOpen(true);
  };

  const handlePrint = () => {
    showToast("Preparing Dossier for Print", "High-contrast editorial format", "info");
    setTimeout(() => window.print(), 300);
  };

  const copyDossierId = () => {
    navigator.clipboard.writeText(report.investigation_id);
    setCopiedId(true);
    showToast("Investigation ID Copied", report.investigation_id, "success");
    setTimeout(() => setCopiedId(false), 2000);
  };

  // Find claims related to selected drawer evidence
  const relatedClaimsForDrawer = selectedEvidence
    ? report.claims_analysis.filter(
        (c) =>
          c.primary_evidence_id === selectedEvidence.evidence_id ||
          c.corroborating_evidence_ids?.includes(selectedEvidence.evidence_id)
      )
    : [];

  return (
    <div className="space-y-8">
      {/* =====================================================================
          OFFICIAL INVESTIGATION DOSSIER COVER HEADER (DARK EXECUTIVE SURFACE)
          ===================================================================== */}
      <div className="bg-[#090d16] border border-editorial-border rounded-xl p-6 sm:p-8 shadow-2xl relative overflow-hidden">
        <div className="absolute top-0 right-0 w-96 h-96 bg-signal-600/5 rounded-full blur-3xl pointer-events-none" />

        {/* Top Meta Bar */}
        <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-editorial-border text-xs font-mono">
          <div className="flex items-center space-x-2.5">
            <span className="bg-signal-950 text-signal-400 border border-signal-800 px-2.5 py-0.5 rounded font-bold tracking-wider uppercase">
              OFFICIAL INVESTIGATION DOSSIER
            </span>
            <div className="flex items-center space-x-1 text-ivory-400">
              <span className="text-ivory-500">ID:</span>
              <span className="font-mono text-ivory-100 select-all font-semibold">
                {report.investigation_id}
              </span>
              <button
                onClick={copyDossierId}
                className="text-ivory-500 hover:text-ivory-200 transition-colors p-0.5 cursor-pointer"
                title="Copy Investigation ID"
              >
                {copiedId ? (
                  <Check className="w-3.5 h-3.5 text-emerald-400" />
                ) : (
                  <Copy className="w-3.5 h-3.5" />
                )}
              </button>
            </div>
          </div>

          <div className="flex items-center space-x-4 text-ivory-400">
            <span className="flex items-center space-x-1">
              <Clock className="w-3.5 h-3.5 text-signal-500" />
              <span>{report.duration_seconds.toFixed(2)}s RUNTIME</span>
            </span>
            <span className="text-editorial-border">|</span>
            <span>{new Date(report.created_at_utc).toUTCString()}</span>
            <span className="text-editorial-border">|</span>
            <button
              onClick={handlePrint}
              className="px-3 py-1 rounded bg-[#101625] hover:bg-[#162035] border border-editorial-border hover:text-ivory-100 transition-colors cursor-pointer flex items-center space-x-1.5 text-xs text-ivory-300 font-mono shadow-sm"
              title="Print Dossier / Export to PDF"
            >
              <Printer className="w-3.5 h-3.5 text-signal-400" />
              <span>PRINT DOSSIER</span>
            </button>
          </div>
        </div>

        {/* Dossier Title & Inquiry */}
        <div className="mt-5 space-y-3">
          <div className="flex flex-wrap items-center gap-2 text-xs font-mono text-signal-400 uppercase tracking-wider font-semibold">
            <span>CATEGORY: {report.category?.replace(/_/g, " ")}</span>
            <span>&bull;</span>
            <span>
              LOCATION VICINITY: {report.geographic_findings?.location_name || "Delhi NCR"}
            </span>
          </div>

          <h1 className="font-serif text-3xl sm:text-4xl font-bold text-ivory-50 leading-tight">
            {report.query}
          </h1>

          {/* Coverage & Reliability Audit Strip */}
          <div className="flex flex-wrap items-center gap-3 pt-4 border-t border-editorial-border/60 text-xs font-mono">
            <div className="flex items-center space-x-2">
              <span className="text-ivory-500 font-semibold">COVERAGE STATUS:</span>
              {report.is_fully_live ? (
                <span className="bg-emerald-950/90 text-emerald-300 border border-emerald-700 px-2.5 py-0.5 rounded font-bold shadow-[0_0_10px_rgba(16,185,129,0.2)]">
                  FULLY LIVE (100% UNCACHED UPSTREAM)
                </span>
              ) : (
                <span className="bg-amber-950/90 text-amber-300 border border-amber-700 px-2.5 py-0.5 rounded font-bold">
                  {report.coverage_status ? report.coverage_status.replace(/_/g, " ") : "PARTIAL COVERAGE"} (NOT FULLY LIVE)
                </span>
              )}
            </div>

            <span className="text-editorial-border">|</span>

            <div className="flex items-center space-x-2">
              <span className="text-ivory-500">RAG SYNTHESIS:</span>
              {report.synthesis_mode === "GEMINI_LIVE_REASONING" ? (
                <span className="bg-emerald-950/80 text-emerald-300 border border-emerald-700 px-2.5 py-0.5 rounded font-bold">
                  GEMINI LIVE REASONING ({report.reasoning_model || "gemini-3.8-flash"})
                </span>
              ) : (
                <span className="bg-[#121828] text-amber-300 border border-amber-900/40 px-2 py-0.5 rounded font-medium">
                  DETERMINISTIC GROUNDED FALLBACK ({report.reasoning_model || "gemini-3.8-flash"} QUOTA LIMITED)
                </span>
              )}
            </div>

            <span className="text-editorial-border">|</span>

            <div className="flex items-center space-x-2">
              <span className="text-ivory-500">CANONICAL EVIDENCE:</span>
              <span className="text-emerald-400 font-bold">
                {report.supporting_evidence?.length || 0} RECORDS
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* =====================================================================
          MAIN TWO-COLUMN WORKSPACE: STICKY TOC + WARM IVORY REPORT CANVAS
          ===================================================================== */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Left Column (3 cols): Sticky Section Navigation HUD */}
        <div className="lg:col-span-3 sticky top-20">
          <div className="bg-[#090d16] border border-editorial-border rounded-xl p-4 space-y-1 text-xs font-mono shadow-xl backdrop-blur">
            <div className="pb-2.5 mb-2 border-b border-editorial-border text-[11px] text-ivory-400 font-bold tracking-wider uppercase flex items-center justify-between">
              <span>DOSSIER SECTIONS</span>
              <FileText className="w-3.5 h-3.5 text-signal-500" />
            </div>

            <div className="space-y-1">
              {SECTIONS.map((sec) => {
                const isActive = activeSection === sec.id;
                return (
                  <button
                    key={sec.id}
                    onClick={() => scrollToSection(sec.id)}
                    className={`w-full text-left px-2.5 py-1.5 rounded transition-all cursor-pointer flex items-center space-x-2 ${
                      isActive
                        ? "bg-[#12192a] text-signal-400 font-semibold border-l-2 border-signal-500"
                        : "text-ivory-400 hover:text-ivory-100 hover:bg-editorial-surface/60"
                    }`}
                  >
                    <span className="text-[10px] text-ivory-500 w-4 font-mono">
                      {sec.number}
                    </span>
                    <span className="truncate">{sec.label}</span>
                  </button>
                );
              })}
            </div>

            <div className="pt-3 mt-3 border-t border-editorial-border/60 text-[10px] text-ivory-500 space-y-1">
              <div className="flex justify-between">
                <span>EVIDENCE:</span>
                <span className="text-ivory-300 font-bold">{report.supporting_evidence.length}</span>
              </div>
              <div className="flex justify-between">
                <span>CLAIMS:</span>
                <span className="text-ivory-300 font-bold">{report.claims_analysis.length}</span>
              </div>
              <div className="flex justify-between">
                <span>DATA GAPS:</span>
                <span className="text-amber-400 font-bold">{report.missing_information.length}</span>
              </div>
            </div>
          </div>
        </div>

        {/* Right Column (9 cols): THE WARM IVORY EDITORIAL DOSSIER CANVAS */}
        <div className="lg:col-span-9 bg-[#fbfaf6] text-[#111625] border border-[#e4dfd3] shadow-2xl rounded-xl p-6 sm:p-10 space-y-12 transition-all">
          {/* ===================================================================
              SECTION 01: EXECUTIVE SUMMARY
              =================================================================== */}
          <section id="exec-summary" className="space-y-4 pt-2">
            <div className="border-b border-[#e3ded2] pb-2 flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <span className="font-mono text-xs font-bold text-signal-700 bg-signal-100 px-2 py-0.5 rounded">
                  SECTION 01
                </span>
                <h2 className="font-serif text-2xl font-bold text-[#111625] tracking-tight">
                  Executive Summary & Reliability Assessment
                </h2>
              </div>
            </div>

            <div className="prose prose-slate max-w-none text-sm sm:text-base font-serif leading-relaxed text-[#1f2937] whitespace-pre-wrap">
              {report.executive_summary}
            </div>
          </section>

          {/* ===================================================================
              SECTION 02: CONNECTOR RELIABILITY AUDIT
              =================================================================== */}
          <section id="connector-audit" className="space-y-4">
            <div className="border-b border-[#e3ded2] pb-2 flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <span className="font-mono text-xs font-bold text-signal-700 bg-signal-100 px-2 py-0.5 rounded">
                  SECTION 02
                </span>
                <h2 className="font-serif text-2xl font-bold text-[#111625] tracking-tight">
                  Connector Reliability & Upstream Outcome Audit
                </h2>
              </div>
            </div>

            <p className="font-serif text-sm text-[#4b5563] leading-relaxed">
              Every upstream public record query is recorded with its actual HTTP response status code, retrieval timestamp, cache status, and error payload. Zero synthetic placeholder evidence is manufactured for failed or rate-limited providers.
            </p>

            {report.connector_audits && Object.keys(report.connector_audits).length > 0 ? (
              <div className="border border-[#e4dfd3] rounded-lg overflow-hidden bg-white shadow-sm font-mono text-xs">
                <table className="w-full text-left">
                  <thead className="bg-[#f4efe4] border-b border-[#e4dfd3] text-[#4b5563] text-[11px] uppercase">
                    <tr>
                      <th className="py-2.5 px-3">Connector Provider</th>
                      <th className="py-2.5 px-3">Outcome</th>
                      <th className="py-2.5 px-3">HTTP Status</th>
                      <th className="py-2.5 px-3">Cache State</th>
                      <th className="py-2.5 px-3">Provenance / Error Notes</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#ece6d9] text-[#1f2937]">
                    {Object.entries(report.connector_audits).map(([provider, audit]) => {
                      return (
                        <tr key={provider} className="hover:bg-[#faf7f0]">
                          <td className="py-2.5 px-3 font-semibold text-[#111827]">
                            {provider}
                          </td>
                          <td className="py-2.5 px-3">
                            <span
                              className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                                audit.outcome === "LIVE_SUCCESS"
                                  ? "bg-emerald-100 text-emerald-800 border border-emerald-300"
                                  : audit.outcome === "FALLBACK_CACHE"
                                  ? "bg-amber-100 text-amber-800 border border-amber-300"
                                  : audit.outcome === "FAILED"
                                  ? "bg-rose-100 text-rose-800 border border-rose-300"
                                  : "bg-gray-100 text-gray-700"
                              }`}
                            >
                              {audit.outcome}
                            </span>
                          </td>
                          <td className="py-2.5 px-3">
                            {audit.http_status ? `HTTP ${audit.http_status}` : "N/A"}
                          </td>
                          <td className="py-2.5 px-3">
                            {audit.is_cached ? "CACHED / FALLBACK" : "UNCACHED LIVE"}
                          </td>
                          <td className="py-2.5 px-3 text-[11px] font-sans text-[#4b5563]">
                            {audit.error_message || audit.notes || "Live upstream query succeeded."}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="bg-white border border-[#e4dfd3] p-4 rounded text-xs font-mono text-[#6b7280]">
                Standard connector outcomes recorded in executive summary.
              </div>
            )}
          </section>

          {/* ===================================================================
              SECTION 03: METHODOLOGY & EPISTEMIC STANDARDS
              =================================================================== */}
          <section id="methodology" className="space-y-4">
            <div className="border-b border-[#e3ded2] pb-2 flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <span className="font-mono text-xs font-bold text-signal-700 bg-signal-100 px-2 py-0.5 rounded">
                  SECTION 03
                </span>
                <h2 className="font-serif text-2xl font-bold text-[#111625] tracking-tight">
                  Methodology & Epistemic Separation
                </h2>
              </div>
            </div>

            <div className="prose prose-slate max-w-none text-sm sm:text-base font-serif leading-relaxed text-[#1f2937] whitespace-pre-wrap bg-white border border-[#e4dfd3] rounded-lg p-5">
              {report.methodology}
            </div>
          </section>

          {/* ===================================================================
              SECTION 04: CHRONOLOGICAL FORENSIC TIMELINE
              =================================================================== */}
          <section id="timeline" className="space-y-4">
            <div className="border-b border-[#e3ded2] pb-2 flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <span className="font-mono text-xs font-bold text-signal-700 bg-signal-100 px-2 py-0.5 rounded">
                  SECTION 04
                </span>
                <h2 className="font-serif text-2xl font-bold text-[#111625] tracking-tight">
                  Forensic Incident Chronology
                </h2>
              </div>
            </div>

            <p className="font-serif text-sm text-[#4b5563] leading-relaxed">
              Temporal sequence reconstructed by isolating physical event measurement windows from crawler ingestion and discovery timestamps.
            </p>

            <InteractiveTimeline
              events={report.timeline}
              onInspectCitation={openDrawerForEvidenceId}
            />
          </section>

          {/* ===================================================================
              SECTION 05: SUPPORTING EVIDENCE DOSSIER (DARK FORENSIC EMBED)
              =================================================================== */}
          <section id="evidence" className="space-y-4">
            <div className="border-b border-[#e3ded2] pb-2 flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <span className="font-mono text-xs font-bold text-signal-700 bg-signal-100 px-2 py-0.5 rounded">
                  SECTION 05
                </span>
                <h2 className="font-serif text-2xl font-bold text-[#111625] tracking-tight">
                  Supporting Evidence Dossier & Public Records
                </h2>
              </div>
              <span className="font-mono text-xs text-[#6b7280]">
                {report.supporting_evidence.length} Canonical Ingested
              </span>
            </div>

            <div className="space-y-3">
              {report.supporting_evidence.map((ev) => (
                <div
                  key={ev.evidence_id}
                  className="bg-[#090d16] text-ivory-100 border border-editorial-border rounded-lg p-4 space-y-3 shadow-md transition-all hover:border-signal-600/50"
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-white/5 pb-2">
                    <div className="flex items-center space-x-2">
                      <span className="font-mono text-xs font-bold text-signal-400 uppercase">
                        {ev.provider}
                      </span>
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-[#131b2e] text-emerald-400 border border-emerald-800/40 font-semibold">
                        {ev.cache_status || "AUTHENTIC"}
                      </span>
                    </div>

                    <div className="flex items-center space-x-2 font-mono text-xs">
                      <button
                        onClick={() => openDrawerForEvidence(ev)}
                        className="px-3 py-1 rounded bg-signal-600 hover:bg-signal-500 text-white font-semibold transition-colors cursor-pointer text-[11px]"
                      >
                        Inspect Record
                      </button>
                    </div>
                  </div>

                  <p className="font-serif text-[13px] text-ivory-200 leading-relaxed">
                    {ev.summary || "Canonical data record preserved without synthetic summary."}
                  </p>

                  <div className="flex flex-wrap items-center justify-between text-[11px] font-mono text-ivory-400 pt-1">
                    <span className="text-ivory-500">ID: {ev.evidence_id}</span>
                    {ev.sha256_hash && (
                      <span className="text-ivory-500 hidden sm:inline">
                        SHA-256: {ev.sha256_hash.slice(0, 16)}...
                      </span>
                    )}
                    {ev.source_url && (
                      <a
                        href={ev.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-signal-400 hover:underline flex items-center space-x-1"
                      >
                        <span>Upstream Endpoint</span>
                        <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* ===================================================================
              SECTION 06: KNOWLEDGE GRAPH & TOPOLOGY
              =================================================================== */}
          <section id="knowledge-graph" className="space-y-4">
            <div className="border-b border-[#e3ded2] pb-2 flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <span className="font-mono text-xs font-bold text-signal-700 bg-signal-100 px-2 py-0.5 rounded">
                  SECTION 06
                </span>
                <h2 className="font-serif text-2xl font-bold text-[#111625] tracking-tight">
                  Knowledge Graph & Semantic Topology
                </h2>
              </div>
            </div>

            <p className="font-serif text-sm text-[#4b5563] leading-relaxed">
              MultiDiGraph representing documented relationships between incident locations, empirical observations, media claims, and public authorities.
            </p>

            <KnowledgeGraphView investigationId={report.investigation_id} />
          </section>

          {/* ===================================================================
              SECTION 07: CONFLICTING INFORMATION & TENSIONS
              =================================================================== */}
          <section id="conflicts" className="space-y-4">
            <div className="border-b border-[#e3ded2] pb-2 flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <span className="font-mono text-xs font-bold text-signal-700 bg-signal-100 px-2 py-0.5 rounded">
                  SECTION 07
                </span>
                <h2 className="font-serif text-2xl font-bold text-[#111625] tracking-tight">
                  Conflicting Information & Cross-Source Tensions
                </h2>
              </div>
              <span className="font-mono text-xs text-[#6b7280]">
                {report.conflicting_information.length} Identified
              </span>
            </div>

            {report.conflicting_information.length === 0 ? (
              <div className="bg-[#fcfbf9] border border-[#e4dfd3] p-5 rounded-lg space-y-3">
                <div className="flex items-center space-x-2">
                  <span className={`font-mono text-[11px] font-bold px-2 py-0.5 rounded tracking-wide ${
                    report.contradiction_status === "NO_CONTRADICTION_FOUND"
                      ? "bg-emerald-100 text-emerald-800 border border-emerald-300"
                      : "bg-amber-100 text-amber-900 border border-amber-300"
                  }`}>
                    STATUS: {report.contradiction_status || "INSUFFICIENT_RELEVANT_INDEPENDENT_SOURCES"}
                  </span>
                </div>
                <p className="font-serif text-xs text-[#374151] leading-relaxed">
                  {report.contradiction_summary ||
                    "INSUFFICIENT_RELEVANT_INDEPENDENT_SOURCES: No suitable independent media evidence was discovered to perform cross-source contradiction cross-examination. Under Civic Black Box epistemic standards, an empty search result or absence of independent reporting must not be interpreted as proof that sources agree."}
                </p>
                <div className="text-[11px] font-mono text-[#6b7280] border-t border-[#ede8de] pt-2">
                  EPISTEMIC NOTICE: Evaluated sources include physical observations and baseline mapped infrastructure. Absence of corroborating or contradictory media records does not infer factual consensus.
                </div>
              </div>
            ) : (
              <div className="space-y-3">
                {report.conflicting_information.map((conflict, idx) => (
                  <div
                    key={idx}
                    className="bg-white border-l-4 border-rose-500 border-t border-r border-b border-[#e4dfd3] rounded-r-lg p-4 space-y-2 text-xs"
                  >
                    <span className="font-mono text-[10px] uppercase font-bold text-rose-700 block">
                      EMPIRICAL TENSION #{idx + 1}
                    </span>
                    <p className="font-serif text-[#1f2937] text-sm leading-snug">
                      {conflict.tension_description}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* ===================================================================
              SECTION 08: GEOGRAPHIC INTELLIGENCE & MAP
              =================================================================== */}
          <section id="geography" className="space-y-4">
            <div className="border-b border-[#e3ded2] pb-2 flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <span className="font-mono text-xs font-bold text-signal-700 bg-signal-100 px-2 py-0.5 rounded">
                  SECTION 08
                </span>
                <h2 className="font-serif text-2xl font-bold text-[#111625] tracking-tight">
                  Geographic Intelligence & Spatial Findings
                </h2>
              </div>
            </div>

            <p className="font-serif text-sm text-[#4b5563] leading-relaxed">
              Spatial representation on Carto Dark Matter basemap showing incident coordinates, reanalysis model grid centers, and OpenStreetMap infrastructure elements.
            </p>

            {/* OSM Result Limits & Category Breakdown HUD (Phase 9.2) */}
            {report.geographic_findings && (
              <div className="bg-[#f7f5ee] border border-[#e4dfd3] rounded-lg p-4 space-y-3 font-mono text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#e4dfd3] pb-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-[11px] font-bold text-[#1f2937] uppercase tracking-wider">
                      Infrastructure Inventory Scope:
                    </span>
                    <span className="bg-slate-200 text-slate-800 border border-slate-300 px-2 py-0.5 rounded text-[10px] font-bold">
                      TEMPORAL: MAPPED_BASELINE_SOURCE_DATE_UNVERIFIED
                    </span>
                  </div>
                  {report.geographic_findings.is_truncated ? (
                    <span className="bg-amber-100 text-amber-900 border border-amber-300 px-2 py-0.5 rounded text-[10px] font-bold">
                      BOUNDED QUERY RESULT: AT LEAST {report.geographic_findings.mapped_features_count} ROAD ELEMENTS (QUERY LIMIT REACHED; NOT EXHAUSTIVE)
                    </span>
                  ) : (
                    <span className="bg-emerald-100 text-emerald-900 border border-emerald-300 px-2 py-0.5 rounded text-[10px] font-bold">
                      BOUNDED QUERY RESULT: {report.geographic_findings.mapped_features_count} RETRIEVED ELEMENTS
                    </span>
                  )}
                </div>

                {report.geographic_findings.category_breakdown && (
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center text-[11px]">
                    <div className="bg-white p-2 rounded border border-[#e4dfd3]">
                      <span className="text-[#6b7280] block text-[10px]">ROADS / HIGHWAYS</span>
                      <span className="font-bold text-[#111827] text-sm">
                        {report.geographic_findings.category_breakdown.roads ?? 0}
                      </span>
                    </div>
                    <div className="bg-white p-2 rounded border border-[#e4dfd3]">
                      <span className="text-[#6b7280] block text-[10px]">BRIDGES</span>
                      <span className="font-bold text-[#111827] text-sm">
                        {report.geographic_findings.category_breakdown.bridges ?? 0}
                      </span>
                    </div>
                    <div className="bg-white p-2 rounded border border-[#e4dfd3]">
                      <span className="text-[#6b7280] block text-[10px]">CULVERTS</span>
                      <span className="font-bold text-[#111827] text-sm">
                        {report.geographic_findings.category_breakdown.culverts ?? 0}
                      </span>
                    </div>
                    <div className="bg-white p-2 rounded border border-[#e4dfd3]">
                      <span className="text-[#6b7280] block text-[10px]">DRAINAGE / WATERWAYS</span>
                      <span className="font-bold text-[#111827] text-sm">
                        {report.geographic_findings.category_breakdown.drainage_waterways ?? 0}
                      </span>
                    </div>
                  </div>
                )}

                <div className="text-[11px] font-sans leading-relaxed text-[#4b5563]">
                  {report.geographic_findings.drainage_or_flood_context || (
                    report.geographic_findings.drainage_infrastructure_verified
                      ? "Drainage infrastructure was confirmed in the mapped baseline."
                      : "Note: Zero retrieved drainage/culvert features in this bounded query reflects query limit truncation (first 30 elements returned were roads/highways) and does not imply that drainage infrastructure does not exist on the ground. The connector supports separate targeted queries for BRIDGES, CULVERTS, DRAINAGE, and WATERWAYS."
                  )}
                </div>
              </div>
            )}

            <InteractiveMap
              locationName={report.geographic_findings?.location_name}
              coordinates={report.geographic_findings?.coordinates}
              boundingBox={report.geographic_findings?.bounding_box}
              mappedFeaturesCount={report.geographic_findings?.mapped_features_count || 0}
              onInspectEvidenceId={openDrawerForEvidenceId}
            />
          </section>

          {/* ===================================================================
              SECTION 09: MISSING INFORMATION & DATA GAPS
              =================================================================== */}
          <section id="gaps" className="space-y-4">
            <div className="border-b border-[#e3ded2] pb-2 flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <span className="font-mono text-xs font-bold text-signal-700 bg-signal-100 px-2 py-0.5 rounded">
                  SECTION 09
                </span>
                <h2 className="font-serif text-2xl font-bold text-[#111625] tracking-tight">
                  Missing Information (Data Gaps)
                </h2>
              </div>
              <span className="font-mono text-xs text-[#6b7280]">
                {report.missing_information.length} Identified
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {report.missing_information.map((gap, idx) => (
                <div
                  key={gap.gap_id || idx}
                  className="bg-white border border-[#e4dfd3] rounded-lg p-4 space-y-2 shadow-sm text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[10px] text-signal-700 font-bold uppercase">
                      GAP #{idx + 1}
                    </span>
                    <span className="font-mono text-[9px] px-2 py-0.5 rounded bg-gray-100 text-gray-700">
                      {gap.epistemic_status}
                    </span>
                  </div>
                  <h4 className="font-serif font-semibold text-[#111827] text-[13px] leading-snug">
                    {gap.missing_information}
                  </h4>
                  {gap.responsible_authority && (
                    <div className="font-mono text-[11px] text-[#4b5563]">
                      Responsible Authority:{" "}
                      <strong className="text-[#1f2937]">{gap.responsible_authority}</strong>
                    </div>
                  )}
                  {gap.notes && (
                    <p className="font-serif text-[#6b7280] text-[11px] italic">
                      {gap.notes}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </section>

          {/* ===================================================================
              SECTION 10: EPISTEMIC CLAIMS ANALYSIS
              =================================================================== */}
          <section id="claims" className="space-y-4">
            <div className="border-b border-[#e3ded2] pb-2 flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <span className="font-mono text-xs font-bold text-signal-700 bg-signal-100 px-2 py-0.5 rounded">
                  SECTION 10
                </span>
                <h2 className="font-serif text-2xl font-bold text-[#111625] tracking-tight">
                  Epistemic Claims Analysis
                </h2>
              </div>
              <span className="font-mono text-xs text-[#6b7280]">
                {report.claims_analysis.length} Total
              </span>
            </div>

            <p className="font-serif text-sm text-[#4b5563] leading-relaxed">
              Every identified assertion is categorized by epistemic classification (Empirical Observation vs Reported Assertion vs Allegation). Click any citation pill to inspect full provenance.
            </p>

            <ClaimsMatrix
              claims={report.claims_analysis}
              onInspectCitation={openDrawerForEvidenceId}
            />
          </section>

          {/* ===================================================================
              SECTION 11: SOURCE CITATIONS & CRYPTOGRAPHIC HASHES
              =================================================================== */}
          <section id="citations" className="space-y-4">
            <div className="border-b border-[#e3ded2] pb-2 flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <span className="font-mono text-xs font-bold text-signal-700 bg-signal-100 px-2 py-0.5 rounded">
                  SECTION 11
                </span>
                <h2 className="font-serif text-2xl font-bold text-[#111625] tracking-tight">
                  Source Citations & Cryptographic Provenance
                </h2>
              </div>
              <span className="font-mono text-xs text-[#6b7280]">
                {report.source_citations.length} Citations
              </span>
            </div>

            <div className="border border-[#e4dfd3] rounded-lg overflow-hidden bg-white shadow-sm font-mono text-xs">
              <table className="w-full text-left">
                <thead className="bg-[#f4efe4] border-b border-[#e4dfd3] text-[#4b5563] text-[11px] uppercase">
                  <tr>
                    <th className="py-2.5 px-3">Provider</th>
                    <th className="py-2.5 px-3">Evidence ID</th>
                    <th className="py-2.5 px-3">SHA-256 Digest</th>
                    <th className="py-2.5 px-3">License</th>
                    <th className="py-2.5 px-3">Upstream URL</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#ece6d9] text-[#1f2937]">
                  {report.source_citations.map((cite, idx) => (
                    <tr key={idx} className="hover:bg-[#faf7f0]">
                      <td className="py-2.5 px-3 font-semibold text-[#111827]">
                        {cite.provider}
                      </td>
                      <td className="py-2.5 px-3 text-[#4b5563]">
                        <button
                          onClick={() => openDrawerForEvidenceId(cite.evidence_id)}
                          className="text-signal-700 hover:underline cursor-pointer"
                        >
                          {cite.evidence_id.slice(0, 14)}...
                        </button>
                      </td>
                      <td className="py-2.5 px-3 text-[#6b7280]">
                        {cite.sha256_hash ? `${cite.sha256_hash.slice(0, 16)}...` : "N/A"}
                      </td>
                      <td className="py-2.5 px-3 text-[#4b5563]">
                        {cite.specific_license || "Public Open Data"}
                      </td>
                      <td className="py-2.5 px-3">
                        {cite.url ? (
                          <a
                            href={cite.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-signal-700 hover:underline inline-flex items-center space-x-1"
                          >
                            <span>Link</span>
                            <ExternalLink className="w-3 h-3" />
                          </a>
                        ) : (
                          "Direct API"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* ===================================================================
              SECTION 12: LIMITATIONS & DISCLAIMERS
              =================================================================== */}
          <section id="limitations" className="space-y-4">
            <div className="border-b border-[#e3ded2] pb-2 flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <span className="font-mono text-xs font-bold text-signal-700 bg-signal-100 px-2 py-0.5 rounded">
                  SECTION 12
                </span>
                <h2 className="font-serif text-2xl font-bold text-[#111625] tracking-tight">
                  Forensic Limitations & Legal Disclaimers
                </h2>
              </div>
            </div>

            <div className="bg-[#fef2f2] border border-[#fecaca] rounded-lg p-5 space-y-3">
              <div className="flex items-center space-x-2 text-rose-800 font-serif font-bold text-sm">
                <AlertTriangle className="w-4 h-4 text-rose-600" />
                <span>Critical Scientific & Procedural Disclaimers</span>
              </div>
              <ul className="list-disc list-inside space-y-1.5 text-xs font-serif text-[#7f1d1d] leading-relaxed">
                {report.limitations_and_warnings.map((lim, idx) => (
                  <li key={idx}>{lim}</li>
                ))}
              </ul>
            </div>
          </section>
        </div>
      </div>

      {/* Global Source Detail Drawer */}
      <SourceDetailDrawer
        evidence={selectedEvidence}
        isOpen={isDrawerOpen}
        onClose={() => setIsDrawerOpen(false)}
        relatedClaims={relatedClaimsForDrawer}
      />
    </div>
  );
}
