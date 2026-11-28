"use client";

import React, { useState, useEffect } from "react";
import { SupportingEvidenceItem, InvestigationResponse } from "@/lib/types";
import { listInvestigations, getInvestigation } from "@/lib/api";
import {
  Database,
  Search,
  Filter,
  ExternalLink,
  Copy,
  Check,
  Compass,
  Clock,
  Layers,
  CloudRain,
  Waves,
  MapPin,
  Newspaper,
  Archive,
  RefreshCw,
} from "lucide-react";
import { useToast } from "./ToastContext";

interface EvidenceExplorerViewProps {
  onInspectEvidence: (item: SupportingEvidenceItem) => void;
  onSelectInvestigation: (invId: string) => void;
}

export default function EvidenceExplorerView({
  onInspectEvidence,
  onSelectInvestigation,
}: EvidenceExplorerViewProps) {
  const { showToast } = useToast();
  const [evidenceList, setEvidenceList] = useState<
    Array<{ evidence: SupportingEvidenceItem; investigationId: string; inquiry: string }>
  >([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedProvider, setSelectedProvider] = useState<string>("ALL");
  const [copiedId, setCopiedId] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;
    async function loadAllEvidence() {
      try {
        setLoading(true);
        const invs = await listInvestigations(6);
        const collected: Array<{
          evidence: SupportingEvidenceItem;
          investigationId: string;
          inquiry: string;
        }> = [];

        // Deduplicate by evidence_id
        const seenIds = new Set<string>();

        // Fetch full reports for the top investigations to index their canonical evidence
        for (const item of invs) {
          try {
            const fullInv = await getInvestigation(item.investigation_id);
            const evItems = fullInv.report?.supporting_evidence || [];
            for (const ev of evItems) {
              if (!seenIds.has(ev.evidence_id)) {
                seenIds.add(ev.evidence_id);
                collected.push({
                  evidence: ev,
                  investigationId: fullInv.investigation_id,
                  inquiry: fullInv.plan?.inquiry || fullInv.investigation_id,
                });
              }
            }
          } catch {
            // non-fatal
          }
        }

        if (isMounted) {
          setEvidenceList(collected);
        }
      } catch (err) {
        console.error("Failed to load evidence vault records:", err);
      } finally {
        if (isMounted) setLoading(false);
      }
    }
    loadAllEvidence();
    return () => {
      isMounted = false;
    };
  }, []);

  const copyId = (id: string) => {
    navigator.clipboard.writeText(id);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
    showToast("Evidence ID Copied", id, "success");
  };

  const providers = [
    { id: "ALL", label: "All Providers" },
    { id: "open-meteo", label: "Atmospheric (ECMWF)" },
    { id: "open-meteo-flood", label: "Hydrology (GloFAS)" },
    { id: "openstreetmap-overpass", label: "Infrastructure (OSM)" },
    { id: "gdelt-news", label: "Media Broadcast (GDELT)" },
    { id: "wayback-cdx", label: "Web Archives (Wayback)" },
  ];

  const filteredItems = evidenceList.filter((item) => {
    const matchesProvider =
      selectedProvider === "ALL" || item.evidence.provider === selectedProvider;
    const q = searchQuery.toLowerCase();
    const matchesQuery =
      !q ||
      item.evidence.evidence_id.toLowerCase().includes(q) ||
      item.evidence.provider.toLowerCase().includes(q) ||
      (item.evidence.summary && item.evidence.summary.toLowerCase().includes(q)) ||
      item.inquiry.toLowerCase().includes(q);
    return matchesProvider && matchesQuery;
  });

  const getProviderIcon = (provider: string) => {
    switch (provider) {
      case "open-meteo":
        return <CloudRain className="w-4 h-4 text-blue-400" />;
      case "open-meteo-flood":
        return <Waves className="w-4 h-4 text-cyan-400" />;
      case "openstreetmap-overpass":
        return <MapPin className="w-4 h-4 text-emerald-400" />;
      case "gdelt-news":
        return <Newspaper className="w-4 h-4 text-purple-400" />;
      case "wayback-cdx":
      case "wayback-snapshot":
        return <Archive className="w-4 h-4 text-amber-400" />;
      default:
        return <Database className="w-4 h-4 text-signal-400" />;
    }
  };

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="bg-editorial-card border border-editorial-border rounded-lg p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-signal-400 text-xs font-mono mb-1">
            <Database className="w-4 h-4" />
            <span className="uppercase tracking-widest font-semibold">
              EVIDENCE VAULT & INDEX
            </span>
          </div>
          <h2 className="font-serif font-bold text-xl text-ivory-50 tracking-wide">
            Extracted Public Records Repository
          </h2>
          <p className="text-xs text-ivory-400 font-sans mt-1 max-w-2xl leading-relaxed">
            Forensic cross-investigation registry of genuine public evidence ingested into MongoDB and vectorized in Qdrant (768-dim embeddings).
          </p>
        </div>

        <div className="flex items-center space-x-3 font-mono text-xs">
          <div className="bg-[#121828] border border-white/5 rounded px-3 py-2 text-center">
            <span className="text-[10px] text-ivory-400 block">TOTAL RECORDS</span>
            <span className="text-base font-bold text-signal-400">{evidenceList.length}</span>
          </div>
          <div className="bg-[#121828] border border-white/5 rounded px-3 py-2 text-center">
            <span className="text-[10px] text-ivory-400 block">DIMENSIONS</span>
            <span className="text-base font-bold text-emerald-400">768</span>
          </div>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        {/* Search */}
        <div className="relative flex-1 max-w-md">
          <Search className="w-4 h-4 text-ivory-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search records by ID, keyword, or summary..."
            className="w-full bg-[#0d121f] border border-editorial-border rounded-md pl-9 pr-4 py-2 text-xs text-ivory-100 placeholder:text-ivory-500 focus:outline-none focus:border-signal-500 font-sans"
          />
        </div>

        {/* Provider Filters */}
        <div className="flex flex-wrap items-center gap-1.5 font-mono text-xs">
          {providers.map((p) => (
            <button
              key={p.id}
              onClick={() => setSelectedProvider(p.id)}
              className={`px-3 py-1.5 rounded text-xs transition-colors cursor-pointer ${
                selectedProvider === p.id
                  ? "bg-signal-600 text-white font-semibold"
                  : "bg-[#0d121f] text-ivory-400 hover:text-ivory-100 border border-editorial-border"
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      {/* Records Table / List */}
      {loading ? (
        <div className="bg-[#0b0f19] border border-editorial-border rounded-lg p-12 text-center font-mono text-xs text-ivory-400">
          <RefreshCw className="w-5 h-5 animate-spin mx-auto text-signal-500 mb-2" />
          <span>Indexing canonical public records from MongoDB...</span>
        </div>
      ) : filteredItems.length === 0 ? (
        <div className="bg-[#0b0f19] border border-editorial-border rounded-lg p-12 text-center font-mono text-xs text-ivory-400">
          No empirical evidence records found matching your filters.
        </div>
      ) : (
        <div className="space-y-3">
          {filteredItems.map(({ evidence, investigationId, inquiry }) => {
            const isCopied = copiedId === evidence.evidence_id;
            return (
              <div
                key={evidence.evidence_id}
                className="bg-[#0a0e17] border border-editorial-border hover:border-signal-600/40 rounded-lg p-4 transition-all duration-200 space-y-3"
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-white/5 pb-2.5">
                  <div className="flex items-center space-x-2.5">
                    <div className="p-1.5 rounded bg-[#131b2e] border border-white/5">
                      {getProviderIcon(evidence.provider)}
                    </div>
                    <div>
                      <div className="flex items-center space-x-2">
                        <span className="font-mono text-xs font-bold text-ivory-100 uppercase">
                          {evidence.provider}
                        </span>
                        <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-[#141d30] text-signal-400 border border-signal-800/40">
                          {evidence.cache_status || "AUTHENTIC"}
                        </span>
                      </div>
                      <span className="text-[10px] text-ivory-500 font-mono">
                        Associated Case:{" "}
                        <button
                          onClick={() => onSelectInvestigation(investigationId)}
                          className="text-signal-400 hover:underline cursor-pointer"
                        >
                          {investigationId.slice(0, 16)}...
                        </button>
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center space-x-2 font-mono text-xs">
                    <button
                      onClick={() => copyId(evidence.evidence_id)}
                      className="px-2 py-1 rounded bg-[#101625] hover:bg-[#162035] text-ivory-300 hover:text-white border border-white/5 transition-colors flex items-center space-x-1 cursor-pointer text-[11px]"
                      title="Copy Evidence ID"
                    >
                      {isCopied ? (
                        <Check className="w-3 h-3 text-emerald-400" />
                      ) : (
                        <Copy className="w-3 h-3 text-ivory-400" />
                      )}
                      <span className="truncate max-w-[120px]">{evidence.evidence_id.slice(0, 14)}...</span>
                    </button>

                    <button
                      onClick={() => onInspectEvidence(evidence)}
                      className="px-3 py-1 rounded bg-signal-600 hover:bg-signal-500 text-white font-semibold transition-colors cursor-pointer text-[11px]"
                    >
                      Inspect Record
                    </button>
                  </div>
                </div>

                {/* Evidence Content Preview */}
                <p className="font-serif text-[13px] text-ivory-200 leading-relaxed">
                  {evidence.summary || "Empirical data payload recorded without canonical summary."}
                </p>

                {/* Footer metadata */}
                <div className="flex flex-wrap items-center justify-between text-[11px] font-mono text-ivory-400 pt-1">
                  <div className="flex items-center space-x-4">
                    {evidence.event_timestamp_utc && (
                      <span className="flex items-center space-x-1">
                        <Clock className="w-3 h-3 text-ivory-500" />
                        <span>Event: {evidence.event_timestamp_utc}</span>
                      </span>
                    )}
                    {evidence.sha256_hash && (
                      <span className="hidden md:inline text-ivory-500">
                        SHA-256: {evidence.sha256_hash.slice(0, 16)}...
                      </span>
                    )}
                  </div>

                  {evidence.source_url && (
                    <a
                      href={evidence.source_url}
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
            );
          })}
        </div>
      )}
    </div>
  );
}
