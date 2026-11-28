"use client";

import { useState, useEffect, useRef } from "react";
import {
  IncidentCategory,
  InvestigationStartRequest,
  InvestigationResponse,
  HealthData,
} from "@/lib/types";
import { startInvestigation, checkBackendHealth } from "@/lib/api";
import LandingHeroVisual from "./LandingHeroVisual";
import {
  Search,
  MapPin,
  Calendar,
  Layers,
  ShieldAlert,
  ArrowRight,
  CloudRain,
  Waves,
  Building2,
  Newspaper,
  Archive,
  Info,
  AlertCircle,
  Sparkles,
  Database,
  Cpu,
  Fingerprint,
  FileCheck2,
  Workflow,
  Network,
  Clock,
  ExternalLink,
  ChevronRight,
  CheckCircle2,
  Sliders,
  Target,
} from "lucide-react";
import { useToast } from "./ToastContext";

interface InvestigationIntakeProps {
  onInvestigationStarted: (response: InvestigationResponse) => void;
  onExploreArchive?: () => void;
}

type InvestigationScope = "RAPID_ASSESSMENT" | "STANDARD_FORENSIC" | "DEEP_CORROBORATION";

const CATEGORIES: { id: IncidentCategory; label: string; description: string }[] = [
  {
    id: "NATURAL_DISASTER_FLOODING",
    label: "Flooding & Inundation",
    description: "River overtopping, monsoon surges, urban drainage collapse",
  },
  {
    id: "WATER_DRAINAGE_FAILURE",
    label: "Stormwater & Drainage Failure",
    description: "Culvert blockages, stormwater pump failures, sewer overflows",
  },
  {
    id: "ROAD_BRIDGE_DAMAGE",
    label: "Roads & Bridge Structural Damage",
    description: "Flyover structural cracks, arterial highway washouts, culvert cave-ins",
  },
  {
    id: "ENVIRONMENTAL_POLLUTION",
    label: "Environmental Contamination",
    description: "Industrial effluence, river toxic spills, hazardous waste burning",
  },
  {
    id: "PUBLIC_INFRASTRUCTURE_FAILURE",
    label: "Municipal Infrastructure Deficiencies",
    description: "Power substation inundation, water treatment halts, utility lapses",
  },
  {
    id: "PROJECT_DELAY",
    label: "Civic Project Delays & Overruns",
    description: "Delayed drainage master plans, desilting tender contract disputes",
  },
  {
    id: "PUBLIC_SERVICE_ISSUE",
    label: "Public Service & Sanitation Lapses",
    description: "Solid waste accumulation, municipal emergency response failures",
  },
];

const SCOPES: { id: InvestigationScope; label: string; description: string; steps: number }[] = [
  {
    id: "RAPID_ASSESSMENT",
    label: "Rapid Baseline",
    description: "Queries core atmospheric and streamflow models for fast environmental anchoring.",
    steps: 4,
  },
  {
    id: "STANDARD_FORENSIC",
    label: "Standard Investigation (Recommended)",
    description: "Full multi-source triangulation: ECMWF, GloFAS, OSM baselines, and GDELT public media.",
    steps: 6,
  },
  {
    id: "DEEP_CORROBORATION",
    label: "Deep Multi-Source Reconstruction",
    description: "Exhaustive cross-connector analysis including Wayback Machine archived gazettes and tenders.",
    steps: 8,
  },
];

const EVIDENCE_SOURCES = [
  {
    provider: "Open-Meteo Reanalysis",
    focus: "Atmospheric Telemetry",
    taxonomy: "MODELLED_REANALYSIS",
    details: "Hourly precipitation sums and surface 2m ambient temperatures from ECMWF IFS and ERA5 reanalysis.",
    license: "CC BY 4.0",
    resolution: "9 km model grid",
    icon: CloudRain,
    accent: "#0ea5e9",
  },
  {
    provider: "Copernicus GloFAS",
    focus: "Hydrological Streamflow",
    taxonomy: "MODELLED_HYDROLOGICAL_ESTIMATE",
    details: "Volumetric daily mean river discharge (m³/s) and integrated cumulative volume from GloFAS v4.",
    license: "CC BY 4.0 (Copernicus)",
    resolution: "0.05° river network",
    icon: Waves,
    accent: "#06b6d4",
  },
  {
    provider: "OpenStreetMap Overpass",
    focus: "Infrastructure Geometry",
    taxonomy: "MAPPED_GEOSPATIAL_BASELINE",
    details: "Documented physical bridges, highways, culverts, and waterways indexed from verified spatial elements.",
    license: "ODbL 1.0",
    resolution: "Polygon / Way nodes",
    icon: Building2,
    accent: "#10b981",
  },
  {
    provider: "GDELT Project 2.0",
    focus: "Public Media Discovery",
    taxonomy: "PUBLIC_NEWS_REPORT",
    details: "Automated media discovery and news event indexing preserving crawler discovery timestamps.",
    license: "Public Domain / CC0",
    resolution: "Global news monitoring",
    icon: Newspaper,
    accent: "#f59e0b",
  },
  {
    provider: "Wayback Machine",
    focus: "Archived Gazettes & Snapshots",
    taxonomy: "ARCHIVED_DOCUMENT_SNAPSHOT",
    details: "Archived municipal tenders, emergency notifications, and administrative circulars from web.archive.org.",
    license: "Archival Fair Use",
    resolution: "Immutable CDX timestamps",
    icon: Archive,
    accent: "#a855f7",
  },
];

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Inquiry Scoping & Spatial Geocoding",
    description: "Parses user query into target coordinates, temporal bounds, and incident category classifications.",
  },
  {
    step: "02",
    title: "Autonomous Tool Selection",
    description: "The autonomous agent determines which public connectors apply to the physical inquiry domain.",
  },
  {
    step: "03",
    title: "Public Dataset Querying & Caching",
    description: "Queries live upstream APIs with bounded retries, recording exact HTTP status and cache provenance.",
  },
  {
    step: "04",
    title: "768-Dim Vector Ingestion (Qdrant)",
    description: "Derives deterministic telemetry and generates genuine Gemini embeddings stored in persistent vectors.",
  },
  {
    step: "05",
    title: "Contradiction & Gap Detection",
    description: "Cross-examines reported news against numerical sensor models, surfacing cross-source tensions.",
  },
  {
    step: "06",
    title: "Grounded Investigative Dossier",
    description: "Compiles a 12-section forensic report with NetworkX topology, Leaflet mapping, and exact citations.",
  },
];

export default function InvestigationIntake({
  onInvestigationStarted,
  onExploreArchive,
}: InvestigationIntakeProps) {
  const { showToast } = useToast();
  const [query, setQuery] = useState("");
  const [locationHint, setLocationHint] = useState("");
  const [startDate, setStartDate] = useState("2024-07-01");
  const [endDate, setEndDate] = useState("2024-07-05");
  const [category, setCategory] = useState<IncidentCategory>(
    "NATURAL_DISASTER_FLOODING"
  );
  const [scope, setScope] = useState<InvestigationScope>("STANDARD_FORENSIC");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [healthData, setHealthData] = useState<HealthData | null>(null);

  const intakeFormRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    checkBackendHealth().then((h) => setHealthData(h));
  }, []);

  const scrollToForm = () => {
    if (intakeFormRef.current) {
      intakeFormRef.current.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim() || query.length < 5) {
      setErrorMessage("Please enter an incident inquiry statement of at least 5 characters.");
      return;
    }

    setIsSubmitting(true);
    setErrorMessage(null);

    const selectedScopeConfig = SCOPES.find((s) => s.id === scope) || SCOPES[1];

    const payload: InvestigationStartRequest = {
      query: query.trim(),
      location_hint: locationHint.trim() || undefined,
      start_date: startDate.trim() || undefined,
      end_date: endDate.trim() || undefined,
      category_override: category,
      max_steps: selectedScopeConfig.steps,
    };

    try {
      showToast("Launching Autonomous Agent", "Parsing inquiry and geocoding...", "info");
      const response = await startInvestigation(payload);
      showToast("Investigation Dispatched", `ID: ${response.investigation_id.slice(0, 12)}`, "success");
      onInvestigationStarted(response);
    } catch (err: any) {
      console.error("Investigation start failed:", err);
      setErrorMessage(
        err.message || "Failed to initiate autonomous investigation. Please verify the backend daemon is running."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  // Blueprint preloads (clearly marked as suggestions only)
  const handlePreloadDelhiExample = () => {
    setQuery("Delhi Yamuna river flooding and municipal drainage overflow July 2024");
    setLocationHint("Delhi");
    setStartDate("2024-07-01");
    setEndDate("2024-07-05");
    setCategory("NATURAL_DISASTER_FLOODING");
    setScope("STANDARD_FORENSIC");
    showToast("Blueprint Loaded", "Delhi Yamuna River Breach (July 2024)", "info");
    scrollToForm();
  };

  const handlePreloadBridgeExample = () => {
    setQuery("Barapullah flyover structural bridge inspection and arterial road damage");
    setLocationHint("Barapullah");
    setStartDate("2024-06-01");
    setEndDate("2024-06-15");
    setCategory("ROAD_BRIDGE_DAMAGE");
    setScope("STANDARD_FORENSIC");
    showToast("Blueprint Loaded", "Barapullah Flyover Structural Inspection", "info");
    scrollToForm();
  };

  const handlePreloadBengaluruExample = () => {
    setQuery("Bengaluru Bellandur lake overflow, stormwater drainage failure and road waterlogging during May 2024");
    setLocationHint("Bengaluru");
    setStartDate("2024-05-18");
    setEndDate("2024-05-24");
    setCategory("WATER_DRAINAGE_FAILURE");
    setScope("STANDARD_FORENSIC");
    showToast("Blueprint Loaded", "Bengaluru Outer Ring Road Waterlogging", "info");
    scrollToForm();
  };

  return (
    <div className="space-y-16">
      {/* =====================================================================
          SECTION 1: HERO (PRESERVES EXACT TEST KEYWORDS)
          ===================================================================== */}
      <section className="relative pt-6 sm:pt-10 pb-8 border-b border-editorial-border/60">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-center">
          {/* Left Column: Headlines & Actions */}
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center space-x-2 text-[11px] font-mono uppercase bg-editorial-surface text-signal-400 border border-editorial-border px-3 py-1 rounded-full shadow-sm">
              <ShieldAlert className="w-3.5 h-3.5 text-signal-500" />
              <span className="font-semibold tracking-wider">
                CIVIC INTELLIGENCE / INVESTIGATIVE SYSTEM
              </span>
            </div>

            <div className="space-y-3">
              <h1 className="font-serif text-4xl sm:text-6xl font-bold text-ivory-50 tracking-tight leading-[1.08]">
                Every Incident <br />
                <span className="text-transparent bg-clip-text bg-gradient-to-r from-ivory-100 via-ivory-300 to-signal-400">
                  Leaves Evidence.
                </span>
              </h1>

              <p className="font-serif text-base sm:text-lg text-ivory-300 leading-relaxed max-w-2xl">
                An autonomous civic investigation platform that transforms fragmented public information into traceable evidence, connected intelligence and accountable reports. Reconstruct civic events through public records, environmental observations, and cryptographic source provenance.
              </p>
            </div>

            {/* Primary & Secondary CTAs */}
            <div className="flex flex-wrap items-center gap-3.5 pt-2">
              <button
                type="button"
                onClick={scrollToForm}
                className="px-6 py-3 rounded-md bg-signal-600 hover:bg-signal-500 text-white font-mono text-xs font-bold tracking-wider flex items-center space-x-2 transition-all shadow-glow hover:shadow-glow-lg cursor-pointer"
              >
                <span>START INVESTIGATION</span>
                <ArrowRight className="w-4 h-4" />
              </button>

              {onExploreArchive && (
                <button
                  type="button"
                  onClick={onExploreArchive}
                  className="px-5 py-3 rounded-md bg-editorial-surface hover:bg-editorial-card border border-editorial-border text-ivory-200 font-mono text-xs font-semibold tracking-wider transition-colors cursor-pointer flex items-center space-x-2"
                >
                  <Archive className="w-4 h-4 text-signal-400" />
                  <span>EXPLORE INVESTIGATION ARCHIVE</span>
                </button>
              )}
            </div>

            {/* Verified Test Cases Pill Bar */}
            <div className="pt-3 border-t border-editorial-border/40 space-y-2">
              <div className="text-[10px] font-mono text-ivory-500 uppercase tracking-wider flex items-center space-x-1.5">
                <Sparkles className="w-3 h-3 text-signal-500" />
                <span>SUGGESTED INVESTIGATION BLUEPRINTS (PROMPT TEMPLATES ONLY):</span>
              </div>
              <div className="flex flex-wrap gap-2 text-xs font-mono">
                <button
                  type="button"
                  onClick={handlePreloadDelhiExample}
                  className="bg-editorial-card/90 hover:bg-editorial-cardHover text-ivory-300 hover:text-ivory-100 border border-editorial-border px-3 py-1.5 rounded transition-all cursor-pointer text-left flex items-center space-x-1.5"
                >
                  <span className="w-1.5 h-1.5 rounded-full bg-cyan-400" />
                  <span>Delhi Yamuna River Flooding (July 2024)</span>
                </button>

                <button
                  type="button"
                  onClick={handlePreloadBridgeExample}
                  className="bg-editorial-card/90 hover:bg-editorial-cardHover text-ivory-300 hover:text-ivory-100 border border-editorial-border px-3 py-1.5 rounded transition-all cursor-pointer text-left flex items-center space-x-1.5"
                >
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                  <span>Barapullah Flyover Damage</span>
                </button>

                <button
                  type="button"
                  onClick={handlePreloadBengaluruExample}
                  className="bg-editorial-card/90 hover:bg-editorial-cardHover text-ivory-300 hover:text-ivory-100 border border-editorial-border px-3 py-1.5 rounded transition-all cursor-pointer text-left flex items-center space-x-1.5"
                >
                  <span className="w-1.5 h-1.5 rounded-full bg-amber-400" />
                  <span>Bengaluru Bellandur Overflow</span>
                </button>
              </div>
            </div>
          </div>

          {/* Right Column: Bespoke Forensic Intelligence Visual */}
          <div className="lg:col-span-5 flex justify-center">
            <LandingHeroVisual />
          </div>
        </div>
      </section>

      {/* =====================================================================
          SECTION 2: LIVE BACKEND HEALTH & METRICS STRIP
          ===================================================================== */}
      <section className="bg-editorial-card border border-editorial-border rounded-xl p-5 shadow-card-subtle">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center space-x-3">
            <div className="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse" />
            <div>
              <span className="text-xs font-mono font-semibold text-ivory-100 uppercase tracking-wide">
                CIVIC BLACK BOX ENGINE CORE
              </span>
              <p className="text-[11px] text-ivory-500 font-mono">
                Autonomous multi-source evidence extraction and cryptographic grounding daemon
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-4 text-xs font-mono">
            <div className="flex items-center space-x-1.5">
              <span className="text-ivory-500">MongoDB:</span>
              <span className="text-emerald-400 font-semibold">
                {healthData?.components?.mongodb?.connected ? "CONNECTED" : "OFFLINE"}
              </span>
            </div>

            <span className="text-editorial-muted">|</span>

            <div className="flex items-center space-x-1.5">
              <span className="text-ivory-500">Qdrant Vectors:</span>
              <span className="text-emerald-400 font-semibold">
                {healthData?.components?.qdrant?.connected ? "768-DIM VECTORIZED" : "INITIALIZING"}
              </span>
            </div>

            <span className="text-editorial-muted">|</span>

            <div className="flex items-center space-x-1.5">
              <span className="text-ivory-500">Gemini LLM:</span>
              <span className="text-signal-400 font-semibold">
                {healthData?.components?.gemini?.status === "configured" ? "GEMINI-3.8-FLASH" : "DETERMINISTIC FALLBACK"}
              </span>
            </div>
          </div>
        </div>
      </section>

      {/* =====================================================================
          SECTION 3: INVESTIGATION INTAKE CONSOLE (PRIMARY INTERACTION)
          ===================================================================== */}
      <section ref={intakeFormRef} className="space-y-6">
        <div className="border-b border-editorial-border pb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="text-[10px] font-mono uppercase tracking-wider text-signal-500">
              INCIDENT INTAKE CONSOLE
            </span>
            <h2 className="font-serif text-2xl sm:text-3xl font-bold text-ivory-50">
              Initiate Autonomous Forensic Inquiry
            </h2>
          </div>
          <span className="text-xs font-mono text-ivory-500">
            STRICT ZERO-FABRICATION GUARANTEE
          </span>
        </div>

        <div className="bg-editorial-card border border-editorial-border rounded-xl p-6 sm:p-8 shadow-card-subtle">
          <form onSubmit={handleSubmit} className="space-y-6">
            {/* Inquiry Description */}
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <label
                  htmlFor="inquiry-input"
                  className="block text-xs font-mono font-semibold uppercase tracking-wider text-ivory-200"
                >
                  1. Incident Description / Inquiry Statement
                </label>
                <span className="text-[11px] font-mono text-ivory-500">
                  {query.length} chars (min 5)
                </span>
              </div>
              <div className="relative">
                <textarea
                  id="inquiry-input"
                  rows={3}
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="e.g. Delhi Yamuna river water level flooding and municipal drainage overflow July 2024..."
                  className="w-full bg-editorial-surface border border-editorial-border focus:border-signal-500 focus:ring-1 focus:ring-signal-500 rounded-lg p-4 font-serif text-sm text-ivory-50 placeholder-ivory-600 transition-all resize-y"
                  required
                />
              </div>
              <p className="text-[11px] text-ivory-400 font-serif">
                Formulate a factual inquiry. The engine identifies named entities, incident categories, and temporal ranges to coordinate evidence connectors.
              </p>
            </div>

            {/* Location, Dates, and Categories Grid */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
              {/* Location Hint */}
              <div className="space-y-2">
                <label className="block text-xs font-mono uppercase tracking-wider text-ivory-200 flex items-center space-x-1.5">
                  <MapPin className="w-3.5 h-3.5 text-signal-500" />
                  <span>Location Vicinity</span>
                </label>
                <input
                  type="text"
                  value={locationHint}
                  onChange={(e) => setLocationHint(e.target.value)}
                  placeholder="e.g. Delhi, Barapullah, Bengaluru"
                  className="w-full bg-editorial-surface border border-editorial-border focus:border-signal-500 focus:ring-1 focus:ring-signal-500 rounded-md px-3.5 py-2.5 font-mono text-xs text-ivory-100 placeholder-ivory-600"
                />
              </div>

              {/* Start Date */}
              <div className="space-y-2">
                <label className="block text-xs font-mono uppercase tracking-wider text-ivory-200 flex items-center space-x-1.5">
                  <Calendar className="w-3.5 h-3.5 text-signal-500" />
                  <span>Observation Start Date</span>
                </label>
                <input
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  className="w-full bg-editorial-surface border border-editorial-border focus:border-signal-500 focus:ring-1 focus:ring-signal-500 rounded-md px-3.5 py-2.5 font-mono text-xs text-ivory-100"
                />
              </div>

              {/* End Date */}
              <div className="space-y-2">
                <label className="block text-xs font-mono uppercase tracking-wider text-ivory-200 flex items-center space-x-1.5">
                  <Calendar className="w-3.5 h-3.5 text-signal-500" />
                  <span>Observation End Date</span>
                </label>
                <input
                  type="date"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                  className="w-full bg-editorial-surface border border-editorial-border focus:border-signal-500 focus:ring-1 focus:ring-signal-500 rounded-md px-3.5 py-2.5 font-mono text-xs text-ivory-100"
                />
              </div>
            </div>

            {/* Investigation Scope Selector */}
            <div className="space-y-2 pt-2 border-t border-editorial-border/60">
              <label className="block text-xs font-mono uppercase tracking-wider text-ivory-200 flex items-center space-x-1.5">
                <Sliders className="w-3.5 h-3.5 text-signal-500" />
                <span>Investigation Depth & Connector Scope</span>
              </label>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                {SCOPES.map((sc) => {
                  const isSelected = scope === sc.id;
                  return (
                    <button
                      key={sc.id}
                      type="button"
                      onClick={() => setScope(sc.id)}
                      className={`text-left p-3.5 rounded-lg border transition-all cursor-pointer ${
                        isSelected
                          ? "bg-editorial-surface border-signal-500 text-ivory-50 shadow-sm ring-1 ring-signal-500/50"
                          : "bg-editorial-surface/60 border-editorial-border text-ivory-400 hover:text-ivory-200 hover:bg-editorial-surface"
                      }`}
                    >
                      <div className="font-mono text-xs font-semibold flex items-center justify-between">
                        <span className={isSelected ? "text-signal-400 font-bold" : ""}>
                          {sc.label}
                        </span>
                        {isSelected && <CheckCircle2 className="w-3.5 h-3.5 text-signal-500" />}
                      </div>
                      <p className="text-[11px] font-sans text-ivory-400 mt-1 leading-snug">
                        {sc.description}
                      </p>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Incident Category Selector */}
            <div className="space-y-2 pt-2 border-t border-editorial-border/60">
              <label className="block text-xs font-mono uppercase tracking-wider text-ivory-200 flex items-center space-x-1.5">
                <Layers className="w-3.5 h-3.5 text-signal-500" />
                <span>Incident Classification Category</span>
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
                {CATEGORIES.map((cat) => {
                  const isSelected = category === cat.id;
                  return (
                    <button
                      key={cat.id}
                      type="button"
                      onClick={() => setCategory(cat.id)}
                      className={`text-left p-3 rounded-lg border transition-all cursor-pointer ${
                        isSelected
                          ? "bg-editorial-surface border-signal-500 text-ivory-50 shadow-sm ring-1 ring-signal-500/50"
                          : "bg-editorial-surface/60 border-editorial-border text-ivory-400 hover:text-ivory-200 hover:bg-editorial-surface"
                      }`}
                    >
                      <div className="font-mono text-xs font-semibold flex items-center justify-between">
                        <span className={isSelected ? "text-signal-400" : ""}>{cat.label}</span>
                        {isSelected && <CheckCircle2 className="w-3.5 h-3.5 text-signal-500" />}
                      </div>
                      <p className="text-[11px] font-serif text-ivory-500 mt-1 line-clamp-2 leading-tight">
                        {cat.description}
                      </p>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Error Message banner */}
            {errorMessage && (
              <div className="bg-rose-950/40 border border-rose-900/80 rounded-lg p-3.5 text-xs font-mono text-rose-300 flex items-center space-x-2.5">
                <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
                <span>{errorMessage}</span>
              </div>
            )}

            {/* Submit button bar */}
            <div className="pt-4 border-t border-editorial-border flex flex-wrap items-center justify-between gap-4">
              <div className="text-[11px] font-mono text-ivory-500 flex items-center space-x-2">
                <Info className="w-3.5 h-3.5 text-signal-500" />
                <span>All evidence gathered is cryptographically hashed (SHA-256) and citation-locked.</span>
              </div>

              <button
                type="submit"
                disabled={isSubmitting}
                className="px-7 py-3 rounded-md bg-signal-600 hover:bg-signal-500 disabled:bg-editorial-surface disabled:text-ivory-600 text-white font-mono text-xs font-bold tracking-wider flex items-center space-x-2 transition-all shadow-glow hover:shadow-glow-lg cursor-pointer"
              >
                {isSubmitting ? (
                  <>
                    <span className="w-3.5 h-3.5 rounded-full border-2 border-white/20 border-t-white animate-spin" />
                    <span>LAUNCHING AUTONOMOUS AGENT...</span>
                  </>
                ) : (
                  <>
                    <span>START INVESTIGATION</span>
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </div>
          </form>
        </div>
      </section>

      {/* =====================================================================
          SECTION 4: HOW THE INVESTIGATION ENGINE WORKS
          ===================================================================== */}
      <section className="space-y-6 pt-4">
        <div className="border-b border-editorial-border pb-3">
          <span className="text-[10px] font-mono uppercase tracking-wider text-signal-500">
            ENGINE ARCHITECTURE
          </span>
          <h2 className="font-serif text-2xl sm:text-3xl font-bold text-ivory-50 mt-0.5">
            How Civic Black Box Reconstructs Incidents
          </h2>
          <p className="font-serif text-xs text-ivory-400 mt-1">
            Deterministic public data extraction, persistent vector indexing, and formal epistemic evaluation.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {WORKFLOW_STEPS.map((wf) => (
            <div
              key={wf.step}
              className="bg-editorial-card border border-editorial-border hover:border-signal-600/50 rounded-xl p-5 space-y-2.5 transition-all shadow-card-subtle"
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs font-bold text-signal-500">
                  PHASE {wf.step}
                </span>
                <span className="text-[10px] font-mono text-ivory-600">STRICT PIPELINE</span>
              </div>
              <h3 className="font-serif text-base font-bold text-ivory-100">
                {wf.title}
              </h3>
              <p className="font-serif text-xs text-ivory-400 leading-relaxed">
                {wf.description}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* =====================================================================
          SECTION 5: 5-CONNECTOR PUBLIC SOURCE ECOSYSTEM
          ===================================================================== */}
      <section className="space-y-6 pt-4">
        <div className="border-b border-editorial-border pb-3">
          <span className="text-[10px] font-mono uppercase tracking-wider text-signal-500">
            DATA INGESTION ECOSYSTEM
          </span>
          <h2 className="font-serif text-2xl sm:text-3xl font-bold text-ivory-50 mt-0.5">
            Empirical Public Connectors
          </h2>
          <p className="font-serif text-xs text-ivory-400 mt-1">
            Zero fabricated evidence. Every fact traces to an authentic public or scientific data provider.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-5 gap-3.5">
          {EVIDENCE_SOURCES.map((src) => {
            const Icon = src.icon;
            return (
              <div
                key={src.provider}
                className="bg-editorial-card border border-editorial-border rounded-xl p-4 space-y-3 flex flex-col justify-between"
              >
                <div className="space-y-2">
                  <div
                    className="w-8 h-8 rounded-md flex items-center justify-center border"
                    style={{
                      backgroundColor: `${src.accent}15`,
                      borderColor: `${src.accent}40`,
                      color: src.accent,
                    }}
                  >
                    <Icon className="w-4 h-4" />
                  </div>
                  <div>
                    <h3 className="font-serif text-sm font-bold text-ivory-100">
                      {src.provider}
                    </h3>
                    <span className="text-[10px] font-mono text-ivory-500 uppercase block">
                      {src.focus}
                    </span>
                  </div>
                  <p className="text-[11px] font-serif text-ivory-400 leading-relaxed">
                    {src.details}
                  </p>
                </div>

                <div className="pt-2 border-t border-editorial-border/60 text-[10px] font-mono space-y-0.5 text-ivory-500">
                  <div className="flex justify-between">
                    <span>License:</span>
                    <span className="text-ivory-300 truncate max-w-[100px]">{src.license}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Resolution:</span>
                    <span className="text-signal-400 truncate max-w-[100px]">{src.resolution}</span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* =====================================================================
          SECTION 6: FORENSIC CAPABILITIES COMPARISON MATRIX
          ===================================================================== */}
      <section className="bg-editorial-card border border-editorial-border rounded-xl p-6 sm:p-8 space-y-6">
        <div className="border-b border-editorial-border pb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="text-[10px] font-mono uppercase tracking-wider text-signal-500">
              EPISTEMIC SEPARATION
            </span>
            <h2 className="font-serif text-xl sm:text-2xl font-bold text-ivory-50">
              Forensic Intelligence vs. Generic AI Summarizers
            </h2>
          </div>
          <span className="text-xs font-mono text-emerald-400">
            AUDITABLE RESEARCH STANDARD
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-xs font-serif leading-relaxed">
          <div className="space-y-3 bg-editorial-surface/40 border border-editorial-border p-4 rounded-lg">
            <h3 className="font-mono text-xs font-bold text-rose-400 uppercase flex items-center space-x-1.5">
              <span>&times;</span>
              <span>GENERIC LLM / DASHBOARD CHATBOTS</span>
            </h3>
            <ul className="space-y-2 text-ivory-400 list-disc list-inside">
              <li>Hallucinates non-existent sensor telemetry when APIs return rate-limits.</li>
              <li>Conflates volumetric discharge rate (m³/s) with river water level height (m).</li>
              <li>Silent fallbacks to weaker models without logging runtime deviations.</li>
              <li>Treats media speculation as identical to physical ground measurements.</li>
            </ul>
          </div>

          <div className="space-y-3 bg-editorial-surface/40 border border-signal-800/40 p-4 rounded-lg">
            <h3 className="font-mono text-xs font-bold text-emerald-400 uppercase flex items-center space-x-1.5">
              <span>&check;</span>
              <span>CIVIC BLACK BOX FORENSIC PLATFORM</span>
            </h3>
            <ul className="space-y-2 text-ivory-200 list-disc list-inside">
              <li>Strict non-fabrication guarantee: logs HTTP 429 honestly without fake data.</li>
              <li>Separates modelled reanalysis (ECMWF) from in-situ physical rain gauges.</li>
              <li>Explicit model configuration: gemini-3.8-flash & 768-dim Qdrant cosine similarity.</li>
              <li>Cryptographic SHA-256 fingerprinting for every indexed public evidence record.</li>
            </ul>
          </div>
        </div>
      </section>
    </div>
  );
}
