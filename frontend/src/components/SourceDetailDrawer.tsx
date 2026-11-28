"use client";

import React, { useEffect } from "react";
import { SupportingEvidenceItem, AnalyzedClaim } from "@/lib/types";
import {
  X,
  ExternalLink,
  Copy,
  Check,
  ShieldCheck,
  MapPin,
  Clock,
  Database,
  Hash,
  Layers,
  FileText,
  AlertTriangle,
  Fingerprint,
  Compass,
} from "lucide-react";
import { useToast } from "./ToastContext";

interface SourceDetailDrawerProps {
  evidence: SupportingEvidenceItem | null;
  isOpen: boolean;
  onClose: () => void;
  relatedClaims?: AnalyzedClaim[];
}

export default function SourceDetailDrawer({
  evidence,
  isOpen,
  onClose,
  relatedClaims = [],
}: SourceDetailDrawerProps) {
  const { showToast } = useToast();
  const [copiedId, setCopiedId] = React.useState(false);
  const [copiedHash, setCopiedHash] = React.useState(false);

  // Close on Escape key
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen || !evidence) return null;

  const copyToClipboard = (text: string, type: "id" | "hash") => {
    navigator.clipboard.writeText(text);
    if (type === "id") {
      setCopiedId(true);
      setTimeout(() => setCopiedId(false), 2000);
      showToast("Evidence ID Copied", text, "success");
    } else {
      setCopiedHash(true);
      setTimeout(() => setCopiedHash(false), 2000);
      showToast("SHA-256 Hash Copied", text, "success");
    }
  };

  // Determine taxonomy label
  const taxonomy = (evidence.normalized_data?.taxonomy as string) || "EMPIRICAL_PUBLIC_RECORD";
  const normData = evidence.normalized_data || {};

  // Extract coordinates if present
  const reqLat = normData.requested_latitude as number | undefined;
  const reqLon = normData.requested_longitude as number | undefined;
  const resLat = (normData.resolved_latitude as number | undefined) ?? (normData.latitude as number | undefined);
  const resLon = (normData.resolved_longitude as number | undefined) ?? (normData.longitude as number | undefined);

  return (
    <div className="fixed inset-0 z-50 overflow-hidden">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/60 backdrop-blur-sm transition-opacity"
        onClick={onClose}
      />

      {/* Slide-over panel */}
      <div className="fixed inset-y-0 right-0 max-w-full flex pl-10 pointer-events-auto">
        <div className="w-screen max-w-xl bg-[#090d16] border-l border-editorial-border shadow-2xl flex flex-col h-full text-ivory-100">
          {/* Drawer Header */}
          <div className="p-5 border-b border-editorial-border bg-[#0d121f] flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <div className="w-9 h-9 rounded bg-[#131b2e] border border-signal-600/50 flex items-center justify-center text-signal-400">
                <Database className="w-4 h-4" />
              </div>
              <div>
                <span className="text-[10px] font-mono uppercase tracking-widest text-signal-400 font-semibold block">
                  CANONICAL EVIDENCE RECORD
                </span>
                <h3 className="font-serif font-bold text-sm text-ivory-50 tracking-wide">
                  {evidence.provider}
                </h3>
              </div>
            </div>

            <div className="flex items-center space-x-2">
              {evidence.source_url && (
                <a
                  href={evidence.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="p-1.5 rounded hover:bg-editorial-surface text-ivory-400 hover:text-signal-400 transition-colors"
                  title="Open Source URL"
                >
                  <ExternalLink className="w-4 h-4" />
                </a>
              )}
              <button
                onClick={onClose}
                className="p-1.5 rounded hover:bg-editorial-surface text-ivory-400 hover:text-ivory-100 transition-colors cursor-pointer"
                title="Close Drawer (Esc)"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Drawer Content */}
          <div className="flex-1 overflow-y-auto p-6 space-y-6 text-xs font-sans">
            {/* Identity & Provenance Badges */}
            <div className="bg-[#0e1424] border border-editorial-border rounded-md p-4 space-y-3">
              <div>
                <span className="text-[10px] font-mono text-ivory-400 uppercase tracking-wider block mb-1">
                  Evidence Identifier (UUID)
                </span>
                <div className="flex items-center justify-between bg-[#080c14] border border-white/5 rounded px-2.5 py-1.5 font-mono text-[11px] text-signal-300">
                  <span className="truncate">{evidence.evidence_id}</span>
                  <button
                    onClick={() => copyToClipboard(evidence.evidence_id, "id")}
                    className="ml-2 text-ivory-400 hover:text-ivory-100 transition-colors cursor-pointer"
                    title="Copy Evidence ID"
                  >
                    {copiedId ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                  </button>
                </div>
              </div>

              {evidence.sha256_hash && (
                <div>
                  <span className="text-[10px] font-mono text-ivory-400 uppercase tracking-wider block mb-1">
                    Cryptographic Digest (SHA-256)
                  </span>
                  <div className="flex items-center justify-between bg-[#080c14] border border-white/5 rounded px-2.5 py-1.5 font-mono text-[11px] text-ivory-300">
                    <span className="truncate text-ivory-400">{evidence.sha256_hash}</span>
                    <button
                      onClick={() => copyToClipboard(evidence.sha256_hash!, "hash")}
                      className="ml-2 text-ivory-400 hover:text-ivory-100 transition-colors cursor-pointer"
                      title="Copy SHA-256"
                    >
                      {copiedHash ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                    </button>
                  </div>
                </div>
              )}

              <div className="grid grid-cols-2 gap-2 pt-2 border-t border-white/5 font-mono text-[11px]">
                <div>
                  <span className="text-ivory-400 block text-[10px]">CACHE STATUS</span>
                  <span
                    className={`font-semibold ${
                      evidence.cache_status === "LIVE_SUCCESS"
                        ? "text-emerald-400"
                        : evidence.cache_status?.includes("FALLBACK")
                        ? "text-amber-400"
                        : "text-ivory-300"
                    }`}
                  >
                    {evidence.cache_status || "AUTHENTIC_RECORD"}
                  </span>
                </div>
                <div>
                  <span className="text-ivory-400 block text-[10px]">TAXONOMY</span>
                  <span className="text-signal-400 font-semibold truncate block">{taxonomy}</span>
                </div>
              </div>
            </div>

            {/* Canonical Searchable Text / Narrative Summary */}
            <div>
              <h4 className="text-[11px] font-mono font-semibold uppercase tracking-wider text-ivory-300 mb-2 flex items-center space-x-1.5">
                <FileText className="w-3.5 h-3.5 text-signal-500" />
                <span>Canonical Searchable Synthesis</span>
              </h4>
              <div className="bg-[#0b0f19] border border-editorial-border rounded-md p-4 text-ivory-200 leading-relaxed font-serif text-[13px] whitespace-pre-wrap">
                {evidence.summary || "No canonical summary recorded for this empirical evidence item."}
              </div>
            </div>

            {/* Dual Geographic Coordinates Provenance */}
            {(reqLat !== undefined || resLat !== undefined) && (
              <div>
                <h4 className="text-[11px] font-mono font-semibold uppercase tracking-wider text-ivory-300 mb-2 flex items-center space-x-1.5">
                  <Compass className="w-3.5 h-3.5 text-signal-500" />
                  <span>Dual-Coordinate Provenance</span>
                </h4>
                <div className="bg-[#0e1424] border border-editorial-border rounded-md p-3.5 space-y-2.5 font-mono text-[11px]">
                  {reqLat !== undefined && reqLon !== undefined && (
                    <div className="flex justify-between items-center py-1 border-b border-white/5">
                      <span className="text-ivory-400">Requested Coordinates:</span>
                      <span className="text-ivory-100 font-semibold">
                        {reqLat.toFixed(6)}°, {reqLon.toFixed(6)}°
                      </span>
                    </div>
                  )}
                  {resLat !== undefined && resLon !== undefined && (
                    <div className="flex justify-between items-center py-1">
                      <span className="text-ivory-400">Resolved Model / Station Cell:</span>
                      <span className="text-signal-400 font-semibold">
                        {resLat.toFixed(6)}°, {resLon.toFixed(6)}°
                      </span>
                    </div>
                  )}
                  <p className="text-[10px] text-ivory-400 font-sans italic pt-1 border-t border-white/5">
                    Modelled reanalysis values are mapped to ECMWF 0.1° / GloFAS 0.05° resolution grid cells, distinct from in-situ point sensors.
                  </p>
                </div>
              </div>
            )}

            {/* Temporal Provenance */}
            <div>
              <h4 className="text-[11px] font-mono font-semibold uppercase tracking-wider text-ivory-300 mb-2 flex items-center space-x-1.5">
                <Clock className="w-3.5 h-3.5 text-signal-500" />
                <span>Temporal Provenance</span>
              </h4>
              <div className="bg-[#0e1424] border border-editorial-border rounded-md p-3.5 space-y-2 font-mono text-[11px]">
                <div className="flex justify-between">
                  <span className="text-ivory-400">Physical Event Window:</span>
                  <span className="text-ivory-200">
                    {evidence.event_timestamp_utc || "DOCUMENTED IN SUMMARY"}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-ivory-400">Crawler Ingestion Time:</span>
                  <span className="text-ivory-200">
                    {evidence.retrieval_timestamp_utc || "NOT RECORDED"}
                  </span>
                </div>
              </div>
            </div>

            {/* Related Claims Corroboration */}
            {relatedClaims.length > 0 && (
              <div>
                <h4 className="text-[11px] font-mono font-semibold uppercase tracking-wider text-ivory-300 mb-2 flex items-center space-x-1.5">
                  <Layers className="w-3.5 h-3.5 text-signal-500" />
                  <span>Corroborating Claims ({relatedClaims.length})</span>
                </h4>
                <div className="space-y-2">
                  {relatedClaims.map((claim) => (
                    <div
                      key={claim.claim_id}
                      className="bg-[#0e1424] border border-editorial-border rounded p-3 text-xs"
                    >
                      <div className="flex items-center space-x-2 mb-1">
                        <span className="text-[9px] font-mono uppercase px-1.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-800 text-emerald-400 font-semibold">
                          {claim.claim_type}
                        </span>
                        <span className="text-[10px] font-mono text-ivory-400">
                          {claim.claim_status}
                        </span>
                      </div>
                      <p className="font-serif text-ivory-200 leading-snug">
                        {claim.statement}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Attribution & Legal Notice */}
            <div className="p-3 bg-[#080c14] border border-white/5 rounded text-[11px] font-mono text-ivory-400 space-y-1">
              <div className="flex items-center space-x-1 text-ivory-300 font-semibold">
                <ShieldCheck className="w-3.5 h-3.5 text-signal-500" />
                <span>Attribution & Licensing</span>
              </div>
              <p>
                {evidence.attribution_text ||
                  evidence.specific_license ||
                  "Public domain / open empirical record under civic research fair use."}
              </p>
            </div>
          </div>

          {/* Drawer Footer Actions */}
          <div className="p-4 border-t border-editorial-border bg-[#0d121f] flex items-center justify-between">
            <span className="text-[10px] font-mono text-ivory-400">
              IMMUTABLE FORENSIC RECORD
            </span>
            <button
              onClick={onClose}
              className="px-4 py-1.5 rounded bg-editorial-surface hover:bg-editorial-border text-ivory-200 font-mono text-xs transition-colors cursor-pointer"
            >
              Close
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
