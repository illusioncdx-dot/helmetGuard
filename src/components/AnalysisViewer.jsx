import React from "react";
import {
  ScanLine,
  Video,
  Download,
  AlertTriangle,
  Maximize2,
  RefreshCw,
  CheckCircle2,
} from "lucide-react";
import { PanelTitle, Spinner, EvidenceImage, Pill } from "./ui";
import { timecode, bytes, humanStatus, STATUSES } from "../lib/format";
export default function AnalysisViewer({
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
}) {
  return (
    <section className="panel analysis-panel">
      <PanelTitle title="Detection" />
      <div className="panel-body">
        <div className="viewer-tabs" role="group" aria-label="Analysis view">
          <button
            className={view === "frames" ? "active" : ""}
            onClick={() => setView("frames")}
          >
            <ScanLine size={15} />
            Detection frames
          </button>
          <button
            className={view === "source" ? "active" : ""}
            onClick={() => setView("source")}
          >
            <Video size={15} />
            Video playback
          </button>
        </div>
        <div className={`viewer ${preview || playback ? "has-media" : ""}`}>
          {view === "source" && playback ? (
            <>
              <video
                key={playback}
                src={playback}
                controls
                playsInline
                preload="metadata"
                onError={() =>
                  setError(
                    "Your browser cannot play this source format. Detection frames remain available; an MP4 output is prepared after analysis.",
                  )
                }
              />
              <div className="playback-caption">
                {video?.output_url
                  ? "Processed video · no audio"
                  : "Original video"}
              </div>
            </>
          ) : view === "frames" && preview ? (
            <>
              <EvidenceImage
                src={preview}
                alt={
                  record
                    ? "Evidence for the selected case"
                    : "Latest frame from the selected video"
                }
              />
              <div className="frame-stamp">
                <ScanLine size={12} />
                <span>FRAME {String(frameNumber).padStart(6, "0")}</span>
                <span className="stamp-divider" />
                {timecode(frameTime, true)}
              </div>
              {record && <span className="selection-stamp">SAVED CASE</span>}
              <button
                className="viewer-expand icon-button"
                aria-label="Expand detection frame"
                onClick={() => setModal("evidence")}
              >
                <Maximize2 size={16} />
              </button>
            </>
          ) : (
            <div className="viewer-empty">
              <div className="scan-illustration">
                <div className="scan-corner tl" />
                <div className="scan-corner tr" />
                <Video size={43} strokeWidth={1.2} />
                <div className="scan-corner bl" />
                <div className="scan-corner br" />
                <span className="scan-line" />
              </div>
              <h3>
                {staged ? "Video ready for analysis" : "No video selected"}
              </h3>

              <div className="viewer-empty-key">
                <span />
                Helmet
                <span />
                No helmet
                <span />
                Low confidence
              </div>
            </div>
          )}
        </div>
        {(video || busy) && (
          <>
            <div className="analysis-state">
              <span
                className={`run-indicator ${running ? "active" : video?.status === "completed" ? "done" : ""}`}
              >
                {running ? (
                  <Spinner size={15} />
                ) : video?.status === "completed" ? (
                  <CheckCircle2 size={15} />
                ) : (
                  <span className="status-light" />
                )}
                {busy
                  ? "Uploading and validating video"
                  : humanStatus(video?.status)}
              </span>
              {record ? (
                <button
                  className="text-button"
                  onClick={() => setRecordId(null)}
                >
                  <RefreshCw size={12} />
                  Latest frame
                </button>
              ) : (
                <span>{video?.frames_inferred || 0} frames analyzed</span>
              )}
            </div>
            <progress
              className={running ? "processing" : ""}
              aria-label="Video analysis progress"
              max="100"
              value={video?.progress || 0}
            />
            <div className="progress-meta">
              <span>
                {video
                  ? `${Math.round(video.progress)}% complete`
                  : "Waiting for input"}
              </span>
              <span>
                {video?.runtime_seconds
                  ? `${video.runtime_seconds.toFixed(1)}s elapsed · ${video.analysis_fps.toFixed(1)} analyzed FPS`
                  : ""}
              </span>
            </div>
          </>
        )}
        {video?.error && (
          <div className="inline-error" role="alert">
            <AlertTriangle size={16} />
            {video.error}
          </div>
        )}
        {video?.output_url && (
          <a
            className="download-video text-button"
            href={asset(video.output_url)}
            download="helmetguard-annotated.mp4"
          >
            <Download size={14} />
            Download video
          </a>
        )}
        {video?.manifest?.head_weights_sha256 && !running && (
          <a
            className="text-button run-report"
            href={asset(`/api/videos/${video.id}/report`)}
            download="helmetguard-run-report.json"
          >
            <Download size={14} />
            Run report
          </a>
        )}
        <div className="legend">
          <h3>Legend</h3>
          <div className="legend-items">
            <div>
              <span className="legend-swatch helmet" />
              <strong>Helmet detected</strong>
              <small>
                Confidence ≥ {Math.round(effectiveThreshold * 100)}%
              </small>
            </div>
            <div>
              <span className="legend-swatch no-helmet" />
              <strong>No helmet</strong>
              <small>
                Confidence ≥ {Math.round(effectiveThreshold * 100)}%
              </small>
            </div>
            <div>
              <span className="legend-swatch uncertain" />
              <strong>Uncertain</strong>
              <small>Low score or unclear rider</small>
            </div>
          </div>
        </div>
        {video?.associations?.length > 0 && (
          <details className="association-log">
            <summary>
              Detection details · {video.unknown_count} uncertain
            </summary>
            {video.associations.map((item, index) => (
              <p key={index}>
                <strong>
                  {item.status === "associated"
                    ? "Rider associated"
                    : "Unknown"}
                </strong>{" "}
                · {item.reason}
              </p>
            ))}
          </details>
        )}
      </div>
    </section>
  );
}
