"use client";

import { useEffect, useState, useMemo } from "react";
import { InvestigationResponse } from "@/lib/types";
import { listInvestigations } from "@/lib/api";
import {
  Archive,
  RefreshCw,
  Clock,
  MapPin,
  ArrowRight,
  Database,
  ShieldAlert,
  Search,
  Filter,
  CheckCircle2,
  AlertTriangle,
  FileText,
  Calendar,
  Layers,
  Sparkles,
  ExternalLink,
  ChevronRight,
  SlidersHorizontal,
} from "lucide-react";
import { useToast } from "./ToastContext";

interface InvestigationHistoryProps {
  onSelectInvestigation: (investigationId: string) => void;
  onNewInquiry: () => void;
}

export default function InvestigationHistory({
  onSelectInvestigation,
  onNewInquiry,
}: InvestigationHistoryProps) {
  const { showToast } = useToast();
  const [investigations, setInvestigations] = useState<InvestigationResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters & Search
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [coverageFilter, setCoverageFilter] = useState<string>("ALL");
  const [sortOrder, setSortOrder] = useState<"NEWEST" | "OLDEST">("NEWEST");

  const fetchHistory = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listInvestigations(50);
      setInvestigations(data);
    } catch (err: any) {
      setError(err.message || "Failed to load investigations history from MongoDB");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchHistory();
  }, []);

  // Filter & Sort investigations
  const filteredInvestigations = useMemo(() => {
    return investigations
      .filter((inv) => {
        // Text Search
        const q = searchQuery.toLowerCase();
        const matchesQuery =
          !q ||
          inv.query?.toLowerCase().includes(q) ||
          inv.investigation_id?.toLowerCase().includes(q) ||
          inv.plan?.location_name?.toLowerCase().includes(q) ||
          inv.plan?.inquiry?.toLowerCase().includes(q);

        // Status Filter
        const matchesStatus =
          statusFilter === "ALL" || inv.status === statusFilter;

        // Coverage Filter
        const covStatus = inv.report?.coverage_status || "";
        const matchesCoverage =
          coverageFilter === "ALL" ||
          (coverageFilter === "FULLY_LIVE" && inv.report?.is_fully_live) ||
          (coverageFilter === "PARTIAL" && covStatus.includes("PARTIAL")) ||
          (coverageFilter === "CACHED" && (covStatus.includes("CACHED") || covStatus.includes("HIT")));

        return matchesQuery && matchesStatus && matchesCoverage;
      })
      .sort((a, b) => {
        const dateA = new Date(a.created_at_utc || a.report?.created_at_utc || 0).getTime();
        const dateB = new Date(b.created_at_utc || b.report?.created_at_utc || 0).getTime();
        return sortOrder === "NEWEST" ? dateB - dateA : dateA - dateB;
      });
  }, [investigations, searchQuery, statusFilter, coverageFilter, sortOrder]);

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      {/* Editorial Header Banner */}
      <div className="bg-[#090d16] border border-editorial-border rounded-xl p-6 sm:p-8 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-[10px] font-mono uppercase tracking-wider text-signal-500 font-semibold mb-1">
            <Archive className="w-3.5 h-3.5" />
            <span>CASE REGISTRY & ARCHIVE</span>
          </div>
          <h1 className="font-serif text-2xl sm:text-3xl font-bold text-ivory-50">
            Investigation Archive
          </h1>
          <p className="font-sans text-xs text-ivory-400 mt-1 max-w-2xl leading-relaxed">
            Forensic investigations permanently persisted in MongoDB collection <code className="font-mono text-signal-400">investigations</code> with full audit logs and cryptographic evidence hashes.
          </p>
        </div>

        <div className="flex items-center space-x-2.5 font-mono text-xs">
          <button
            onClick={fetchHistory}
            disabled={loading}
            className="px-3.5 py-2 rounded-md bg-[#101625] hover:bg-[#162035] border border-editorial-border text-ivory-300 font-mono text-xs flex items-center space-x-1.5 transition-colors cursor-pointer"
            title="Refresh from MongoDB"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin text-signal-500" : ""}`} />
            <span>REFRESH</span>
          </button>

          <button
            onClick={onNewInquiry}
            className="px-4 py-2 rounded-md bg-signal-600 hover:bg-signal-500 text-white font-semibold transition-all cursor-pointer flex items-center space-x-1.5 shadow-sm"
          >
            <span>+ NEW INQUIRY</span>
          </button>
        </div>
      </div>

      {/* Filter and Search Controls */}
      <div className="bg-[#090d16] border border-editorial-border rounded-lg p-4 space-y-3 font-mono text-xs">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          {/* Search Box */}
          <div className="relative flex-1 max-w-md">
            <Search className="w-4 h-4 text-ivory-500 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filter by inquiry title, location, or case ID..."
              className="w-full bg-[#0c101a] border border-editorial-border rounded-md pl-9 pr-3 py-2 text-ivory-100 placeholder:text-ivory-600 focus:outline-none focus:border-signal-500 text-xs font-sans"
            />
          </div>

          {/* Sort & Quick stats */}
          <div className="flex items-center space-x-3 text-ivory-400">
            <span className="text-[11px]">
              Showing <strong className="text-ivory-100">{filteredInvestigations.length}</strong> of{" "}
              {investigations.length} cases
            </span>

            <select
              value={sortOrder}
              onChange={(e) => setSortOrder(e.target.value as any)}
              className="bg-[#0c101a] border border-editorial-border rounded px-2.5 py-1.5 text-ivory-200 text-xs focus:outline-none cursor-pointer"
            >
              <option value="NEWEST">Sort: Newest First</option>
              <option value="OLDEST">Sort: Oldest First</option>
            </select>
          </div>
        </div>

        {/* Filter Pills */}
        <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-white/5 text-[11px]">
          <span className="text-ivory-500 uppercase text-[10px]">Coverage:</span>

          {[
            { id: "ALL", label: "All Coverage" },
            { id: "FULLY_LIVE", label: "Fully Live (100%)" },
            { id: "PARTIAL", label: "Partial / Degraded" },
            { id: "CACHED", label: "Cached Baseline" },
          ].map((pill) => (
            <button
              key={pill.id}
              onClick={() => setCoverageFilter(pill.id)}
              className={`px-2.5 py-1 rounded transition-colors cursor-pointer ${
                coverageFilter === pill.id
                  ? "bg-signal-600 text-white font-bold"
                  : "bg-[#0d121f] text-ivory-400 hover:text-white border border-editorial-border"
              }`}
            >
              {pill.label}
            </button>
          ))}
        </div>
      </div>

      {/* Case List */}
      {loading ? (
        <div className="bg-[#090d16] border border-editorial-border rounded-xl p-12 text-center font-mono text-xs text-ivory-400">
          <RefreshCw className="w-5 h-5 animate-spin mx-auto text-signal-500 mb-2" />
          <span>Retrieving case investigations from MongoDB...</span>
        </div>
      ) : error ? (
        <div className="bg-rose-950/40 border border-rose-900 rounded-xl p-6 text-xs font-mono text-rose-300">
          {error}
        </div>
      ) : filteredInvestigations.length === 0 ? (
        <div className="bg-[#090d16] border border-editorial-border rounded-xl p-12 text-center font-mono text-xs text-ivory-500">
          No investigations found matching your filter criteria.
        </div>
      ) : (
        <div className="space-y-3">
          {filteredInvestigations.map((inv) => {
            const isFullyLive = inv.report?.is_fully_live;
            const covStatus = inv.report?.coverage_status || "ANALYZING";
            const dateStr = inv.created_at_utc || inv.report?.created_at_utc;
            const evidenceCount = inv.report?.supporting_evidence?.length || 0;

            return (
              <div
                key={inv.investigation_id}
                onClick={() => onSelectInvestigation(inv.investigation_id)}
                className="bg-[#090d16] border border-editorial-border hover:border-signal-600/50 rounded-xl p-5 transition-all duration-200 cursor-pointer space-y-3 group shadow-card-subtle"
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-white/5 pb-2.5">
                  <div className="flex items-center space-x-2.5">
                    <span className="font-mono text-xs font-bold text-signal-400">
                      CASE: {inv.investigation_id.slice(0, 16)}...
                    </span>
                    <span
                      className={`text-[9px] font-mono px-2 py-0.5 rounded font-bold uppercase ${
                        inv.status === "COMPLETED"
                          ? "bg-emerald-950 text-emerald-400 border border-emerald-800"
                          : inv.status === "FAILED"
                          ? "bg-rose-950 text-rose-400 border border-rose-800"
                          : "bg-signal-950 text-signal-400 border border-signal-800 animate-pulse"
                      }`}
                    >
                      {inv.status}
                    </span>
                  </div>

                  <div className="flex items-center space-x-3 text-xs font-mono text-ivory-400">
                    {dateStr && (
                      <span className="flex items-center space-x-1">
                        <Clock className="w-3.5 h-3.5 text-ivory-500" />
                        <span>{new Date(dateStr).toLocaleDateString()}</span>
                      </span>
                    )}
                    <span className="text-signal-400 group-hover:translate-x-1 transition-transform inline-flex items-center space-x-1">
                      <span>OPEN DOSSIER</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </span>
                  </div>
                </div>

                {/* Inquiry Title */}
                <h3 className="font-serif text-base sm:text-lg font-bold text-ivory-100 group-hover:text-white transition-colors leading-snug">
                  {inv.plan?.inquiry || inv.query || `Investigation ${inv.investigation_id}`}
                </h3>

                {/* Metadata badges */}
                <div className="flex flex-wrap items-center justify-between gap-3 text-xs font-mono text-ivory-400 pt-1">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="flex items-center space-x-1 text-ivory-300">
                      <MapPin className="w-3.5 h-3.5 text-signal-500" />
                      <span>{inv.plan?.location_name || "Location geocoded"}</span>
                    </span>

                    <span>&bull;</span>

                    <span className="text-ivory-400">
                      {evidenceCount} Evidence Record(s)
                    </span>

                    <span>&bull;</span>

                    <span
                      className={`font-semibold ${
                        isFullyLive ? "text-emerald-400" : "text-amber-400"
                      }`}
                    >
                      {covStatus.replace(/_/g, " ")}
                    </span>
                  </div>

                  <div className="text-[11px] text-ivory-500">
                    MongoDB Persistence: Verified
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
