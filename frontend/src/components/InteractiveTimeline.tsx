"use client";

import { useState } from "react";
import { TimelineEvent } from "@/lib/types";
import {
  Calendar,
  Clock,
  ExternalLink,
  CloudRain,
  Waves,
  Building2,
  Newspaper,
  Archive,
  ChevronDown,
  ChevronUp,
  Tag,
  Radio,
  HelpCircle,
  FileText,
} from "lucide-react";

interface InteractiveTimelineProps {
  events: TimelineEvent[];
  onInspectCitation?: (evidenceId: string) => void;
}

export default function InteractiveTimeline({
  events,
  onInspectCitation,
}: InteractiveTimelineProps) {
  const [expandedIndices, setExpandedIndices] = useState<Set<number>>(new Set());

  if (!events || events.length === 0) {
    return (
      <div className="bg-[#0b0f19] border border-editorial-border rounded-lg p-8 text-center text-ivory-500 font-mono text-xs">
        NO RECONSTRUCTED TIMELINE EVENTS RECORDED
      </div>
    );
  }

  const toggleExpand = (idx: number) => {
    setExpandedIndices((prev) => {
      const next = new Set(prev);
      if (next.has(idx)) {
        next.delete(idx);
      } else {
        next.add(idx);
      }
      return next;
    });
  };

  const getEventIcon = (type: string) => {
    switch (type) {
      case "WEATHER_OBSERVATION":
        return <CloudRain className="w-4 h-4 text-sky-400" />;
      case "STREAMFLOW_OBSERVATION":
        return <Waves className="w-4 h-4 text-cyan-400" />;
      case "MAPPED_INFRASTRUCTURE":
        return <Building2 className="w-4 h-4 text-emerald-400" />;
      case "NEWS_REPORT":
        return <Newspaper className="w-4 h-4 text-amber-400" />;
      case "HISTORICAL_CAPTURE":
        return <Archive className="w-4 h-4 text-purple-400" />;
      default:
        return <Clock className="w-4 h-4 text-ivory-400" />;
    }
  };

  const getEventTypeLabel = (type: string) => {
    switch (type) {
      case "MODELLED_DATA_EXTREMA":
        return "MODELLED DATA EXTREMA";
      case "WEATHER_OBSERVATION":
        return "ATMOSPHERIC REANALYSIS";
      case "STREAMFLOW_OBSERVATION":
        return "HYDROLOGICAL ESTIMATE";
      case "MAPPED_INFRASTRUCTURE":
        return "MAPPED INFRASTRUCTURE BASELINE";
      case "NEWS_REPORT":
        return "PUBLIC NEWS DISCOVERY";
      case "HISTORICAL_CAPTURE":
        return "ARCHIVED WEB SNAPSHOT";
      default:
        return type;
    }
  };

  const classifyTemporalPrecision = (dateStr: string) => {
    if (dateStr.includes("Peak Precipitation") || dateStr.includes("Precipitation Extrema")) {
      return {
        label: "MODELLED DATA EXTREMA (PRECIPITATION)",
        badgeClass: "bg-sky-950/80 text-sky-300 border-sky-800",
        isCrawler: false,
      };
    }
    if (dateStr.includes("Peak River Discharge") || dateStr.includes("Discharge Extrema")) {
      return {
        label: "MODELLED DATA EXTREMA (RIVER DISCHARGE)",
        badgeClass: "bg-cyan-950/80 text-cyan-300 border-cyan-800",
        isCrawler: false,
      };
    }
    if (dateStr.includes("Modelled Extrema") || dateStr.includes("Peak")) {
      return {
        label: "MODELLED DATA EXTREMA",
        badgeClass: "bg-sky-950/80 text-sky-300 border-sky-800",
        isCrawler: false,
      };
    }
    if (dateStr.includes("(Reported Publication)")) {
      return {
        label: "JOURNALISTIC PUBLICATION",
        badgeClass: "bg-amber-950/80 text-amber-300 border-amber-800",
        isCrawler: false,
      };
    }
    if (dateStr.includes("(Historical Web Capture)")) {
      return {
        label: "ARCHIVED WEB CAPTURE",
        badgeClass: "bg-purple-950/80 text-purple-300 border-purple-800",
        isCrawler: false,
      };
    }
    if (dateStr.includes("(Retrieved)") || dateStr.toLowerCase().includes("retrieved")) {
      return {
        label: "CRAWLER INDEX TIME",
        badgeClass: "bg-purple-950/80 text-purple-300 border-purple-800",
        isCrawler: true,
      };
    }
    if (dateStr.includes("to") || dateStr.includes(" - ") || dateStr.includes("/")) {
      return {
        label: "DATE RANGE (AGGREGATE)",
        badgeClass: "bg-blue-950/80 text-blue-300 border-blue-800",
        isCrawler: false,
      };
    }
    if (dateStr.includes("T") || dateStr.includes(":")) {
      return {
        label: "EXACT TIME (UTC)",
        badgeClass: "bg-emerald-950/80 text-emerald-300 border-emerald-800",
        isCrawler: false,
      };
    }
    if (dateStr.toLowerCase().includes("unknown")) {
      return {
        label: "TIME UNKNOWN",
        badgeClass: "bg-stone-900 text-stone-400 border-stone-700",
        isCrawler: false,
      };
    }
    return {
      label: "DATE-ONLY MEASUREMENT",
      badgeClass: "bg-amber-950/80 text-amber-300 border-amber-800",
      isCrawler: false,
    };
  };

  return (
    <div className="space-y-4">
      {/* Precision Legend Bar */}
      <div className="p-3 bg-[#080c14] border border-white/5 rounded-md flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-ivory-400">
        <span className="text-signal-400 font-semibold uppercase text-[10px]">
          TEMPORAL PRECISION STANDARD:
        </span>
        <div className="flex flex-wrap items-center gap-3">
          <span className="inline-flex items-center space-x-1 text-emerald-400">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
            <span>Exact Timestamp</span>
          </span>
          <span className="inline-flex items-center space-x-1 text-amber-400">
            <span className="w-1.5 h-1.5 rounded-full bg-amber-400" />
            <span>Date-Only</span>
          </span>
          <span className="inline-flex items-center space-x-1 text-blue-400">
            <span className="w-1.5 h-1.5 rounded-full bg-blue-400" />
            <span>Date Range Window</span>
          </span>
          <span className="inline-flex items-center space-x-1 text-purple-400">
            <span className="w-1.5 h-1.5 rounded-full bg-purple-400" />
            <span>Crawler Index Time</span>
          </span>
        </div>
      </div>

      {/* Chronological Spine */}
      <div className="relative border-l-2 border-editorial-border pl-6 ml-4 space-y-5">
        {events.map((evt, idx) => {
          const isExpanded = expandedIndices.has(idx);
          const precision = classifyTemporalPrecision(evt.date_str);

          return (
            <div key={`${evt.evidence_id || "evt"}-${idx}`} className="relative group">
              {/* Timeline marker on vertical axis */}
              <div className="absolute -left-[33px] top-1.5 w-6 h-6 rounded-full bg-[#0a0e17] border border-editorial-border group-hover:border-signal-500 flex items-center justify-center shadow-md transition-colors">
                {getEventIcon(evt.event_type)}
              </div>

              {/* Event Card */}
              <div
                className={`border border-editorial-border rounded-lg p-4 transition-all duration-200 ${
                  isExpanded ? "bg-[#0d1322] border-signal-600/40" : "bg-[#0a0e17] hover:bg-[#0c101a]"
                }`}
              >
                <div
                  onClick={() => toggleExpand(idx)}
                  className="cursor-pointer flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-ivory-100">
                      {evt.date_str}
                    </span>

                    <span
                      className={`text-[9px] font-mono px-2 py-0.5 rounded border uppercase font-semibold ${precision.badgeClass}`}
                    >
                      {precision.label}
                    </span>

                    <span className="text-[10px] font-mono text-ivory-500 uppercase">
                      {getEventTypeLabel(evt.event_type)}
                    </span>
                  </div>

                  <div className="flex items-center space-x-2 font-mono text-xs self-end sm:self-center">
                    <span className="text-signal-400 text-[11px] font-semibold">
                      {evt.source_provider}
                    </span>
                    {isExpanded ? (
                      <ChevronUp className="w-4 h-4 text-ivory-400" />
                    ) : (
                      <ChevronDown className="w-4 h-4 text-ivory-400" />
                    )}
                  </div>
                </div>

                {/* Event Description */}
                <p className="font-serif text-[13px] text-ivory-200 mt-2 leading-relaxed">
                  {evt.event_description}
                </p>

                {/* Expandable Evidence Citation & Deep Details */}
                {isExpanded && (
                  <div className="mt-3 pt-3 border-t border-white/5 space-y-2 text-xs font-mono">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center space-x-2">
                        <span className="text-ivory-500">CANONICAL CITATION:</span>
                        {evt.evidence_id ? (
                          <button
                            onClick={() => onInspectCitation?.(evt.evidence_id)}
                            className="text-signal-400 hover:text-signal-300 underline cursor-pointer text-[11px]"
                            title="Inspect Evidence Record"
                          >
                            [{evt.evidence_id.slice(0, 16)}...]
                          </button>
                        ) : (
                          <span className="text-ivory-500 italic">None attributed</span>
                        )}
                      </div>

                      {evt.source_url && (
                        <a
                          href={evt.source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-ivory-400 hover:text-white flex items-center space-x-1 text-[11px]"
                        >
                          <span>Upstream Endpoint</span>
                          <ExternalLink className="w-3 h-3 text-signal-400" />
                        </a>
                      )}
                    </div>

                    {precision.isCrawler && (
                      <p className="text-[10px] text-purple-300 font-sans italic pt-1 border-t border-white/5">
                        Notice: This timestamp records when the automated crawler indexed the public document or gazette, not necessarily the moment of physical occurrence.
                      </p>
                    )}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
