import React, { useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ShieldCheck,
  Download,
  ChevronDown,
  CircleHelp,
  AlertTriangle,
  X,
  PlugZap,
  CheckCircle2,
} from "lucide-react";
import { request, filterQuery } from "./lib/api";
import { ACTIVE, parseTime } from "./lib/format";
import { useWorkspace } from "./hooks/useWorkspace";
import VideoSourcePanel from "./components/VideoSourcePanel";
import AnalysisViewer from "./components/AnalysisViewer";
import ObservationPanel from "./components/ObservationPanel";
import ProjectDialogs from "./components/ProjectDialogs";
import "./styles.css";

const INITIAL_ENDPOINT = (() => {
  try {
    return localStorage.getItem("helmetguard-api") || "";
  } catch {
    return "";
  }
})();

export function App() {
  const [endpoint, setEndpoint] = useState(INITIAL_ENDPOINT.replace(/\/$/, ""));
  const [videoId, setVideoId] = useState(null);
  const [record, setRecord] = useState(null);
  const [staged, setStaged] = useState(null);
  const [localUrl, setLocalUrl] = useState(null);
  const [localMeta, setLocalMeta] = useState({});
  const [sourceLabel, setSourceLabel] = useState("");
  const [busy, setBusy] = useState(false);
  const [saving, setSaving] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [view, setView] = useState("frames");
  const [pageView, setPageView] = useState(() =>
    window.location.hash === "#cases" ? "cases" : "analysis",
  );
  const [threshold, setThreshold] = useState(0.7);
  const [sampleFps, setSampleFps] = useState(2);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [currentOnly, setCurrentOnly] = useState(false);
  const [timeFrom, setTimeFrom] = useState("");
  const [timeTo, setTimeTo] = useState("");
  const [advanced, setAdvanced] = useState(false);
  const [note, setNote] = useState("");
  const [modal, setModal] = useState(null);
  const [endpointDraft, setEndpointDraft] = useState(endpoint);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");
  const fileInput = useRef(null);
  const from = parseTime(timeFrom),
    to = parseTime(timeTo);
  const timeError =
    Number.isNaN(from) || Number.isNaN(to)
      ? "Use seconds, MM:SS or HH:MM:SS."
      : from !== null && to !== null && from > to
        ? "Start time must be earlier than end time."
        : "";
  const filters = useMemo(
    () => ({
      source: search.trim(),
      status: statusFilter || null,
      video_id: currentOnly && videoId ? videoId : null,
      from_seconds: from,
      to_seconds: to,
    }),
    [search, statusFilter, currentOnly, videoId, from, to],
  );
  const workspace = useWorkspace(endpoint, filters, videoId, timeError);
  const { health, connection, videos, stats } = workspace;
  const connected = connection === "connected";
  const video = staged ? null : workspace.currentVideo;
  const running = !!video && ACTIVE.includes(video.status);
  const hasActive = !!health?.active_video_id;
  const selectedName = staged?.name || video?.filename;
  const metadata = staged ? localMeta : video;
  const effectiveThreshold =
    video?.frames_inferred > 0 ? video.save_threshold : threshold;
  const recordId = record?.id;
  const filtered = workspace.observations.items;
  const asset = (path) => (path ? `${endpoint}${path}` : "");
  const preview = record
    ? asset(record.image_url)
    : video?.preview_url
      ? `${asset(video.preview_url)}?v=${video.preview_revision}`
      : null;
  const frameTime = record?.video_time_seconds ?? video?.last_video_time ?? 0;
  const frameNumber = record?.frame_index ?? video?.current_frame ?? 0;
  const playback = video?.output_url
    ? asset(video.output_url)
    : localUrl || asset(video?.source_url);
  const canAnalyze =
    !!selectedName &&
    !busy &&
    !hasActive &&
    (staged ||
      (["ready", "failed", "interrupted"].includes(video?.status) &&
        !video?.observation_count));

  useEffect(() => {
    const updatePage = () => {
      const next = window.location.hash === "#cases" ? "cases" : "analysis";
      setPageView(next);
      if (next === "cases") setCurrentOnly(false);
    };
    window.addEventListener("hashchange", updatePage);
    return () => window.removeEventListener("hashchange", updatePage);
  }, []);

  useEffect(() => {
    if (!staged && !videoId && workspace.currentVideo)
      setVideoId(workspace.currentVideo.id);
  }, [workspace.currentVideo, staged, videoId]);
  useEffect(
    () => () => {
      if (localUrl) URL.revokeObjectURL(localUrl);
    },
    [localUrl],
  );
  useEffect(
    () => setNote(record?.review_note || ""),
    [record?.id, record?.review_note],
  );
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(""), 4500);
    return () => clearTimeout(timer);
  }, [toast]);

  function chooseFile(file) {
    if (!file || busy) return;
    if (!/\.(mp4|m4v|mov|avi|mkv|webm)$/i.test(file.name)) {
      setError("Choose an MP4, MOV, AVI, MKV, M4V or WebM video.");
      return;
    }
    if (file.size > 500 * 1024 * 1024) {
      setError("Choose a video smaller than 500 MB.");
      return;
    }
    if (!file.size) {
      setError("The selected file is empty.");
      return;
    }
    setError("");
    setStaged(file);
    setLocalUrl(URL.createObjectURL(file));
    setLocalMeta({ size_bytes: file.size });
    setSourceLabel(file.name);
    setVideoId(null);
    setRecord(null);
    setView("source");
    setCurrentOnly(false);
  }
  function selectVideo(id) {
    if (busy) return;
    setStaged(null);
    setLocalUrl(null);
    setLocalMeta({});
    setVideoId(id);
    setRecord(null);
    setView("frames");
    setError("");
    workspace.setCurrentVideo(videos.find((v) => v.id === id) || null);
  }
  function selectRecord(item) {
    if (busy || saving) return;
    setStaged(null);
    setLocalUrl(null);
    setVideoId(item.video_id);
    setRecord(item);
    setView("frames");
    if (video?.id !== item.video_id)
      workspace.setCurrentVideo(
        videos.find((v) => v.id === item.video_id) || null,
      );
  }
  async function start() {
    if (!connected) {
      setEndpointDraft(endpoint);
      setModal("connection");
      return;
    }
    if (!health?.model_available) {
      setError(
        "Both best.pt and yolov8n.pt must be present in the models folder.",
      );
      return;
    }
    setBusy(true);
    setError("");
    workspace.beginMutation();
    try {
      let current = video;
      if (staged) {
        const body = new FormData();
        body.append("file", staged);
        body.append("source_label", sourceLabel.trim() || staged.name);
        current = await request(endpoint, "/api/videos", {
          method: "POST",
          body,
          timeout: 300000,
        });
        setVideoId(current.id);
        workspace.setCurrentVideo(current);
        setStaged(null);
        setLocalUrl(null);
      }
      if (!current) throw new Error("Select a video first.");
      const updated = await request(
        endpoint,
        `/api/videos/${current.id}/analyze`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            save_threshold: threshold,
            sample_fps: sampleFps,
          }),
        },
      );
      workspace.setCurrentVideo(updated);
      setRecord(null);
      setView("frames");
    } catch (e) {
      setError(e.message);
    } finally {
      await workspace.endMutation();
      setBusy(false);
    }
  }
  async function stop() {
    setBusy(true);
    workspace.beginMutation();
    try {
      const result = await request(endpoint, `/api/videos/${video.id}/stop`, {
        method: "POST",
      });
      setToast(result.message);
    } catch (e) {
      setError(e.message);
    } finally {
      await workspace.endMutation();
      setBusy(false);
    }
  }
  async function saveReview(status) {
    if (!record) return;
    setSaving(true);
    setError("");
    workspace.beginMutation();
    try {
      const result = await request(endpoint, `/api/observations/${record.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ review_status: status, review_note: note }),
      });
      setRecord((old) => (old?.id === result.id ? result : old));
      setToast("Review saved.");
    } catch (e) {
      setError(e.message);
    } finally {
      await workspace.endMutation();
      setSaving(false);
    }
  }
  async function exportRecords() {
    try {
      const blob = await request(
        endpoint,
        `/api/export.csv?${filterQuery(workspace.committedFilters)}`,
        { timeout: 120000 },
      );
      const url = URL.createObjectURL(blob),
        link = document.createElement("a");
      link.href = url;
      link.download = "helmetguard-cases.csv";
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      setToast("CSV exported.");
    } catch (e) {
      setError(e.message);
    }
  }
  async function applyConnection(event) {
    event.preventDefault();
    let value = endpointDraft.trim().replace(/\/$/, "");
    if (value) {
      try {
        const u = new URL(value);
        if (
          !["http:", "https:"].includes(u.protocol) ||
          u.pathname !== "/" ||
          u.search ||
          u.hash ||
          u.username ||
          u.password
        )
          throw Error();
      } catch {
        setError(
          "Enter an API origin such as http://127.0.0.1:8000, without a path.",
        );
        return;
      }
    }
    try {
      const result = await request(value, "/api/health", { timeout: 5000 });
      if (result.status !== "ok" || result.schema_version !== 2)
        throw Error("Use the updated HelmetGuard 2 backend.");
      try {
        localStorage.setItem("helmetguard-api", value);
      } catch {}
      setVideoId(null);
      setRecord(null);
      setEndpoint(value);
      setModal(null);
      setError("");
      setToast("Connected.");
      if (value === endpoint) await workspace.refresh();
    } catch (e) {
      setError(
        `Could not connect. ${e.message} Run the local server and open http://127.0.0.1:8000.`,
      );
    }
  }
  const openConnection = () => {
    setEndpointDraft(endpoint);
    setModal("connection");
  };
  const setRecordId = (value) => {
    if (value === null) setRecord(null);
  };

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#analysis">
          <span className="brand-icon">
            <ShieldCheck size={24} />
          </span>
          <span>
            Helmet<span className="brand-light">Guard</span>
          </span>
        </a>
        <nav className="workspace-nav" aria-label="Workspace">
          <a
            href="#analysis"
            aria-current={pageView === "analysis" ? "page" : undefined}
          >
            Analysis
          </a>
          <a
            href="#cases"
            aria-current={pageView === "cases" ? "page" : undefined}
            onClick={() => setCurrentOnly(false)}
          >
            Saved cases <span className="nav-count">{stats.observations}</span>
          </a>
        </nav>
        <div className="header-actions">
          <button
            className={`engine-status ${connected && health?.model_available ? "online" : ""}`}
            onClick={openConnection}
            disabled={busy || saving}
          >
            <span className="status-light" />
            {connection === "checking"
              ? "Connecting…"
              : connected
                ? health?.model_error
                  ? "Model error"
                  : health?.model_available
                    ? hasActive
                      ? "Analyzing"
                      : health?.model_loaded
                        ? "Ready"
                        : "Connected"
                    : "Models missing"
                : "Connect server"}
            <ChevronDown size={13} />
          </button>
          <button
            className="icon-button help-button"
            aria-label="Help"
            onClick={() => setModal("guide")}
          >
            <CircleHelp size={19} />
          </button>
        </div>
      </header>
      <main>
        <div className="page-heading">
          <div>
            <h1>{pageView === "cases" ? "Saved cases" : "Video analysis"}</h1>
          </div>
          <button
            className="button secondary export-top"
            onClick={exportRecords}
            disabled={
              !connected ||
              !workspace.observations.total ||
              !!timeError ||
              workspace.loading ||
              workspace.filterPending
            }
          >
            <Download size={16} />
            Export CSV
          </button>
        </div>
        <div className="workspace-info workspace-metrics" aria-label="Overview">
          <span>
            <b>{stats.videos}</b> Videos
          </span>
          <span>
            <b>{stats.observations}</b> Cases
          </span>
          <span>
            <b>{stats.pending}</b> Pending
          </span>
        </div>
        {error && (
          <div className="error-banner" role="alert">
            <AlertTriangle size={18} />
            <span>{error}</span>
            <button aria-label="Dismiss error" onClick={() => setError("")}>
              <X size={17} />
            </button>
          </div>
        )}
        {!connected && connection !== "checking" && (
          <div className="connection-banner">
            <PlugZap size={18} />
            <span>Connect a server to analyze video and load saved cases.</span>
            <button onClick={openConnection}>Connect</button>
          </div>
        )}
        <div className={pageView === "cases" ? "cases-page" : "workspace-grid"}>
          {pageView === "analysis" && (
            <>
              <VideoSourcePanel
                {...{
                  fileInput,
                  chooseFile,
                  dragging,
                  setDragging,
                  selectedName,
                  staged,
                  sourceLabel,
                  setSourceLabel,
                  running,
                  busy,
                  video,
                  canAnalyze,
                  stop,
                  start,
                  metadata,
                  localUrl,
                  setLocalMeta,
                  threshold,
                  setThreshold,
                  sampleFps,
                  setSampleFps,
                  videos,
                  videoId,
                  selectVideo,
                }}
                totalVideos={workspace.videoTotal}
                loadMoreVideos={() =>
                  workspace.loadMoreVideos().catch((e) => setError(e.message))
                }
              />
              <AnalysisViewer
                {...{
                  staged,
                  view,
                  setView,
                  preview,
                  playback,
                  video,
                  record,
                  frameNumber,
                  frameTime,
                  setModal,
                  running,
                  busy,
                  setError,
                  setRecordId,
                  effectiveThreshold,
                  asset,
                }}
              />
            </>
          )}
          <ObservationPanel
            expanded={pageView === "cases"}
            {...{
              search,
              setSearch,
              statusFilter,
              setStatusFilter,
              advanced,
              setAdvanced,
              timeFrom,
              setTimeFrom,
              timeTo,
              setTimeTo,
              timeError,
              filtered,
              currentOnly,
              setCurrentOnly,
              videoId,
              selectRecord,
              recordId,
              record,
              note,
              setNote,
              saving,
              connected,
              saveReview,
              setModal,
              asset,
            }}
            totalFiltered={workspace.observations.total}
            totalSaved={stats.observations}
            page={workspace.observations}
            nextPage={workspace.nextPage}
            previousPage={workspace.previousPage}
          />
        </div>
      </main>
      {toast && (
        <div className="toast" role="status">
          <CheckCircle2 size={18} />
          {toast}
          <button
            aria-label="Dismiss notification"
            onClick={() => setToast("")}
          >
            <X size={15} />
          </button>
        </div>
      )}
      <ProjectDialogs
        {...{
          modal,
          setModal,
          endpointDraft,
          setEndpointDraft,
          error,
          applyConnection,
          record,
          video,
          preview,
          frameTime,
          frameNumber,
          asset,
        }}
      />
    </div>
  );
}
createRoot(document.getElementById("root")).render(<App />);
