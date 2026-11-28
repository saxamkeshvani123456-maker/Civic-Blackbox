"use client";

import { useState } from "react";
import { AnalyzedClaim, ClaimType } from "@/lib/types";
import {
  ShieldCheck,
  AlertCircle,
  ExternalLink,
  Quote,
  Link2,
  CheckCircle2,
  HelpCircle,
  AlertTriangle,
  Layers,
  ChevronDown,
  ChevronUp,
  Info,
  Scale,
} from "lucide-react";

interface ClaimsMatrixProps {
  claims: AnalyzedClaim[];
  onInspectCitation?: (evidenceId: string) => void;
}

export default function ClaimsMatrix({ claims, onInspectCitation }: ClaimsMatrixProps) {
  const [activeFilter, setActiveFilter] = useState<"ALL" | ClaimType>("ALL");
  const [expandedClaimId, setExpandedClaimId] = useState<string | null>(null);

  if (!claims || claims.length === 0) {
    return (
      <div className="bg-[#0b0f19] border border-editorial-border rounded-lg p-8 text-center text-ivory-500 font-mono text-xs">
        NO EXTRACTED CLAIMS AVAILABLE FOR THIS DOSSIER
      </div>
    );
  }

  const filteredClaims =
    activeFilter === "ALL"
      ? claims
      : claims.filter((c) => c.claim_type === activeFilter);

  const toggleExpand = (id: string) => {
    setExpandedClaimId((prev) => (prev === id ? null : id));
  };

  const getClaimTypeBadge = (type: ClaimType) => {
    switch (type) {
      case "MODELLED_REANALYSIS":
        return (
          <span className="bg-sky-950/80 text-sky-300 border border-sky-700 text-[10px] font-mono px-2 py-0.5 rounded uppercase tracking-wider font-bold inline-flex items-center space-x-1">
            <span className="w-1.5 h-1.5 rounded-full bg-sky-400" />
            <span>MODELLED REANALYSIS (ECMWF)</span>
          </span>
        );
      case "MODELLED_HYDROLOGICAL_ESTIMATE":
        return (
          <span className="bg-cyan-950/80 text-cyan-300 border border-cyan-700 text-[10px] font-mono px-2 py-0.5 rounded uppercase tracking-wider font-bold inline-flex items-center space-x-1">
            <span className="w-1.5 h-1.5 rounded-full bg-cyan-400" />
            <span>HYDROLOGICAL ESTIMATE (GLOFAS)</span>
          </span>
        );
      case "MAPPED_GEOSPATIAL_BASELINE":
        return (
          <span className="bg-emerald-950/80 text-emerald-300 border border-emerald-700 text-[10px] font-mono px-2 py-0.5 rounded uppercase tracking-wider font-bold inline-flex items-center space-x-1">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
            <span>MAPPED BASELINE (OSM)</span>
          </span>
        );
      case "DIRECT_SENSOR_MEASUREMENT":
        return (
          <span className="bg-teal-950/80 text-teal-300 border border-teal-700 text-[10px] font-mono px-2 py-0.5 rounded uppercase tracking-wider font-bold inline-flex items-center space-x-1">
            <span className="w-1.5 h-1.5 rounded-full bg-teal-400" />
            <span>DIRECT SENSOR MEASUREMENT</span>
          </span>
        );
      case "REPORTED_MEDIA_ASSERTION":
      case "REPORTED_CLAIM":
        return (
          <span className="bg-amber-950/80 text-amber-300 border border-amber-700 text-[10px] font-mono px-2 py-0.5 rounded uppercase tracking-wider font-bold inline-flex items-center space-x-1">
            <span className="w-1.5 h-1.5 rounded-full bg-amber-400" />
            <span>REPORTED MEDIA ASSERTION</span>
          </span>
        );
      case "ARCHIVED_DOCUMENT":
        return (
          <span className="bg-purple-950/80 text-purple-300 border border-purple-700 text-[10px] font-mono px-2 py-0.5 rounded uppercase tracking-wider font-bold inline-flex items-center space-x-1">
            <span className="w-1.5 h-1.5 rounded-full bg-purple-400" />
            <span>ARCHIVED DOCUMENT</span>
          </span>
        );
      case "CITIZEN_SUBMISSION":
        return (
          <span className="bg-orange-950/80 text-orange-300 border border-orange-700 text-[10px] font-mono px-2 py-0.5 rounded uppercase tracking-wider font-bold inline-flex items-center space-x-1">
            <span className="w-1.5 h-1.5 rounded-full bg-orange-400" />
            <span>CITIZEN SUBMISSION</span>
          </span>
        );
      case "ALLEGATION":
        return (
          <span className="bg-rose-950/80 text-rose-300 border border-rose-700 text-[10px] font-mono px-2 py-0.5 rounded uppercase tracking-wider font-bold inline-flex items-center space-x-1">
            <span className="w-1.5 h-1.5 rounded-full bg-rose-400" />
            <span>UNVERIFIED ALLEGATION</span>
          </span>
        );
      case "HYPOTHESIS":
        return (
          <span className="bg-indigo-950/80 text-indigo-300 border border-indigo-700 text-[10px] font-mono px-2 py-0.5 rounded uppercase tracking-wider font-bold inline-flex items-center space-x-1">
            <span className="w-1.5 h-1.5 rounded-full bg-indigo-400" />
            <span>WORKING HYPOTHESIS</span>
          </span>
        );
      case "OBSERVATION":
        return (
          <span className="bg-emerald-950/80 text-emerald-300 border border-emerald-700 text-[10px] font-mono px-2 py-0.5 rounded uppercase tracking-wider font-bold inline-flex items-center space-x-1">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
            <span>EMPIRICAL OBSERVATION</span>
          </span>
        );
      default:
        return (
          <span className="bg-editorial-surface text-ivory-400 border border-editorial-border text-[10px] font-mono px-2 py-0.5 rounded uppercase font-bold">
            UNKNOWN
          </span>
        );
    }
  };

  const modelCount = claims.filter((c) => ["MODELLED_REANALYSIS", "MODELLED_HYDROLOGICAL_ESTIMATE", "OBSERVATION"].includes(c.claim_type)).length;
  const mappedCount = claims.filter((c) => c.claim_type === "MAPPED_GEOSPATIAL_BASELINE").length;
  const reportedCount = claims.filter((c) => ["REPORTED_MEDIA_ASSERTION", "REPORTED_CLAIM"].includes(c.claim_type)).length;
  const allegationCount = claims.filter((c) => c.claim_type === "ALLEGATION").length;
  const archivedCount = claims.filter((c) => c.claim_type === "ARCHIVED_DOCUMENT").length;
  const hypothesisCount = claims.filter((c) => c.claim_type === "HYPOTHESIS").length;

  return (
    <div className="space-y-4">
      {/* Category Filter Pills */}
      <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-editorial-border text-xs font-mono">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            onClick={() => setActiveFilter("ALL")}
            className={`px-3 py-1.5 rounded transition-all cursor-pointer ${
              activeFilter === "ALL"
                ? "bg-editorial-surface text-signal-400 border border-editorial-border font-bold shadow-sm"
                : "text-ivory-400 hover:text-ivory-100 hover:bg-editorial-surface/60"
            }`}
          >
            ALL CLAIMS ({claims.length})
          </button>

          {modelCount > 0 && (
            <button
              onClick={() => setActiveFilter(claims.find(c => ["MODELLED_REANALYSIS", "MODELLED_HYDROLOGICAL_ESTIMATE", "OBSERVATION"].includes(c.claim_type))?.claim_type || "OBSERVATION")}
              className="px-3 py-1.5 rounded transition-all cursor-pointer text-sky-400 hover:text-sky-200 hover:bg-editorial-surface/60 border border-sky-900/50"
            >
              MODELS & REANALYSIS ({modelCount})
            </button>
          )}

          {mappedCount > 0 && (
            <button
              onClick={() => setActiveFilter("MAPPED_GEOSPATIAL_BASELINE")}
              className="px-3 py-1.5 rounded transition-all cursor-pointer text-emerald-400 hover:text-emerald-200 hover:bg-editorial-surface/60 border border-emerald-900/50"
            >
              MAPPED BASELINE ({mappedCount})
            </button>
          )}

          {reportedCount > 0 && (
            <button
              onClick={() => setActiveFilter(claims.find(c => ["REPORTED_MEDIA_ASSERTION", "REPORTED_CLAIM"].includes(c.claim_type))?.claim_type || "REPORTED_CLAIM")}
              className="px-3 py-1.5 rounded transition-all cursor-pointer text-amber-400 hover:text-amber-200 hover:bg-editorial-surface/60 border border-amber-900/50"
            >
              MEDIA REPORTED ({reportedCount})
            </button>
          )}

          {allegationCount > 0 && (
            <button
              onClick={() => setActiveFilter("ALLEGATION")}
              className="px-3 py-1.5 rounded transition-all cursor-pointer text-rose-400 hover:text-rose-200 hover:bg-editorial-surface/60 border border-rose-900/50"
            >
              ALLEGATIONS ({allegationCount})
            </button>
          )}

          {archivedCount > 0 && (
            <button
              onClick={() => setActiveFilter("ARCHIVED_DOCUMENT")}
              className="px-3 py-1.5 rounded transition-all cursor-pointer text-purple-400 hover:text-purple-200 hover:bg-editorial-surface/60 border border-purple-900/50"
            >
              ARCHIVES ({archivedCount})
            </button>
          )}

          {hypothesisCount > 0 && (
            <button
              onClick={() => setActiveFilter("HYPOTHESIS")}
              className={`px-3 py-1.5 rounded transition-all cursor-pointer ${
                activeFilter === "HYPOTHESIS"
                  ? "bg-purple-950/90 text-purple-300 border border-purple-700 font-bold shadow-sm"
                  : "text-ivory-400 hover:text-ivory-100 hover:bg-editorial-surface/60"
              }`}
            >
              HYPOTHESES ({hypothesisCount})
            </button>
          )}
        </div>

        <span className="text-[11px] text-ivory-500 hidden sm:inline">
          {filteredClaims.length} item(s) displayed
        </span>
      </div>

      {/* Epistemic Calibration Banner */}
      <div className="p-3 bg-[#080c14] border border-white/5 rounded-md flex items-center space-x-2.5 text-[11px] font-mono text-ivory-400">
        <Scale className="w-4 h-4 text-signal-500 shrink-0" />
        <span>
          <strong>Epistemic Separation Standard:</strong> Empirical observations represent numerical sensor/reanalysis data; reported assertions are media statements; neither semantic similarity nor network proximity constitutes judicial proof.
        </span>
      </div>

      {/* Editorial Claims Table / List */}
      <div className="border border-editorial-border rounded-lg overflow-hidden divide-y divide-editorial-border bg-[#0a0e17]">
        {filteredClaims.map((claim, idx) => {
          const isExpanded = expandedClaimId === claim.claim_id;
          const hasContradictions = claim.conflicting_evidence_ids && claim.conflicting_evidence_ids.length > 0;
          const hasCorroborations = claim.corroborating_evidence_ids && claim.corroborating_evidence_ids.length > 0;

          return (
            <div
              key={claim.claim_id || idx}
              className={`transition-colors ${
                isExpanded ? "bg-[#0d1322]" : "hover:bg-[#0c101a]"
              }`}
            >
              {/* Main Row */}
              <div
                onClick={() => toggleExpand(claim.claim_id)}
                className="p-4 cursor-pointer flex flex-col md:flex-row md:items-center justify-between gap-3"
              >
                <div className="flex-1 space-y-1.5 min-w-0 pr-2">
                  <div className="flex flex-wrap items-center gap-2">
                    {getClaimTypeBadge(claim.claim_type)}

                    <span className="text-[10px] font-mono text-ivory-500 uppercase">
                      ID: {claim.claim_id.slice(0, 12)}
                    </span>

                    <span className="text-[10px] font-mono text-ivory-400">
                      via <strong className="text-ivory-200">{claim.source_provider}</strong>
                    </span>

                    {claim.evidence_grounding_verified && (
                      <span className="text-[9px] font-mono uppercase bg-emerald-950/60 border border-emerald-800 text-emerald-400 px-1.5 py-0.2 rounded font-semibold inline-flex items-center space-x-1">
                        <CheckCircle2 className="w-2.5 h-2.5" />
                        <span>GROUNDED</span>
                      </span>
                    )}
                  </div>

                  <p className="font-serif text-[13px] text-ivory-100 font-semibold leading-snug">
                    {claim.statement}
                  </p>
                </div>

                <div className="flex items-center space-x-3 shrink-0 self-end md:self-center font-mono text-xs">
                  <span className={`text-[11px] font-mono px-2 py-0.5 rounded border ${
                    claim.claim_status === "CORROBORATED"
                      ? "bg-emerald-950/80 text-emerald-300 border-emerald-700 font-bold"
                      : claim.claim_status === "CONFLICTING"
                      ? "bg-rose-950/80 text-rose-300 border-rose-700 font-bold"
                      : claim.claim_status === "INSUFFICIENT_RELEVANT_EVIDENCE" || claim.claim_status === "NOT_ASSESSABLE"
                      ? "bg-amber-950/80 text-amber-300 border-amber-800"
                      : "text-ivory-400 bg-[#121828] border-white/5"
                  }`}>
                    {claim.claim_status.replace(/_/g, " ")}
                  </span>

                  <button
                    className="p-1 rounded text-ivory-400 hover:text-ivory-100 transition-colors"
                    title={isExpanded ? "Collapse Details" : "Expand Details"}
                  >
                    {isExpanded ? (
                      <ChevronUp className="w-4 h-4 text-signal-400" />
                    ) : (
                      <ChevronDown className="w-4 h-4" />
                    )}
                  </button>
                </div>
              </div>

              {/* Expanded Detail Panel */}
              {isExpanded && (
                <div className="px-5 pb-5 pt-2 border-t border-editorial-border/60 bg-[#090d16] space-y-4 text-xs font-sans">
                  {/* Verbatim quote */}
                  {claim.verbatim_quote && (
                    <div className="bg-[#0e1424] border-l-2 border-signal-500 p-3 rounded-r text-ivory-200 font-serif italic text-xs leading-relaxed">
                      <span className="font-mono not-italic text-[10px] text-signal-400 block mb-1">
                        DOCUMENTED SOURCE VERBATIM QUOTE:
                      </span>
                      &ldquo;{claim.verbatim_quote}&rdquo;
                    </div>
                  )}

                  {/* Confidence explanation */}
                  <div className="space-y-1">
                    <span className="font-mono text-[10px] text-ivory-400 uppercase tracking-wider block">
                      Forensic Grounding Evaluation:
                    </span>
                    <p className="font-serif text-ivory-300 leading-relaxed text-[12px]">
                      {claim.confidence_explanation}
                    </p>
                  </div>

                  {/* Evidence Citations Row */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2 border-t border-white/5 font-mono text-[11px]">
                    {/* Primary & Corroborating Evidence */}
                    <div className="space-y-1.5">
                      <span className="text-emerald-400 font-semibold uppercase text-[10px] flex items-center space-x-1">
                        <CheckCircle2 className="w-3 h-3" />
                        <span>Supporting Citations ({claim.corroborating_evidence_ids?.length || 1})</span>
                      </span>
                      <div className="flex flex-wrap gap-1.5">
                        {claim.primary_evidence_id && (
                          <button
                            onClick={() => onInspectCitation?.(claim.primary_evidence_id)}
                            className="px-2 py-0.5 rounded bg-[#101b2a] border border-emerald-800 text-emerald-300 hover:bg-emerald-950 transition-colors cursor-pointer text-[10px]"
                            title="Inspect Primary Evidence"
                          >
                            [Primary: {claim.primary_evidence_id.slice(0, 12)}...]
                          </button>
                        )}
                        {claim.corroborating_evidence_ids?.map((cid) => (
                          <button
                            key={cid}
                            onClick={() => onInspectCitation?.(cid)}
                            className="px-2 py-0.5 rounded bg-[#101b2a] border border-emerald-800 text-emerald-300 hover:bg-emerald-950 transition-colors cursor-pointer text-[10px]"
                            title="Inspect Corroborating Evidence"
                          >
                            [{cid.slice(0, 12)}...]
                          </button>
                        ))}
                      </div>
                    </div>

                    {/* Conflicting Citations */}
                    <div className="space-y-1.5">
                      <span className="text-rose-400 font-semibold uppercase text-[10px] flex items-center space-x-1">
                        <AlertTriangle className="w-3 h-3" />
                        <span>Conflicting Citations ({claim.conflicting_evidence_ids?.length || 0})</span>
                      </span>
                      {hasContradictions ? (
                        <div className="flex flex-wrap gap-1.5">
                          {claim.conflicting_evidence_ids.map((cid) => (
                            <button
                              key={cid}
                              onClick={() => onInspectCitation?.(cid)}
                              className="px-2 py-0.5 rounded bg-[#2a1015] border border-rose-800 text-rose-300 hover:bg-rose-950 transition-colors cursor-pointer text-[10px]"
                              title="Inspect Conflicting Evidence"
                            >
                              [{cid.slice(0, 12)}...]
                            </button>
                          ))}
                        </div>
                      ) : (
                        <span className="text-ivory-500 text-[11px] italic">
                          Zero empirical counter-evidence detected.
                        </span>
                      )}
                    </div>
                  </div>

                  {/* Contradiction notes if present */}
                  {claim.contradiction_notes && (
                    <div className="p-2.5 bg-rose-950/40 border border-rose-900/60 rounded text-rose-200 text-xs font-serif">
                      <strong className="font-mono text-[10px] text-rose-400 uppercase block mb-0.5">
                        Identified Tension / Discrepancy:
                      </strong>
                      {claim.contradiction_notes}
                    </div>
                  )}

                  {/* Upstream source link */}
                  {claim.source_url && (
                    <div className="pt-2 flex justify-end">
                      <a
                        href={claim.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center space-x-1 text-signal-400 hover:underline font-mono text-[11px]"
                      >
                        <span>Upstream Citation Link</span>
                        <ExternalLink className="w-3 h-3" />
                      </a>
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
