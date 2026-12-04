import React from "react";
import {
  UploadCloud,
  Video,
  Play,
  Square,
  FileVideo,
  ChevronDown,
  SlidersHorizontal,
  CheckCircle2,
  FolderOpen,
} from "lucide-react";
import { PanelTitle, Spinner, EvidenceImage, Pill } from "./ui";
import { timecode, bytes, humanStatus, STATUSES, ACTIVE } from "../lib/format";
export default function VideoSourcePanel({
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
  totalVideos,
  loadMoreVideos,
}) {
  return (
    <section className="panel source-panel">
      <PanelTitle title="Video" />
      <div className="panel-body">
        <input
          ref={fileInput}
          type="file"
          accept=".mp4,.m4v,.mov,.avi,.mkv,.webm"
          className="visually-hidden"
          aria-label="Choose a traffic video"
          onChange={(e) => {
            chooseFile(e.target.files[0]);
            e.target.value = "";
          }}
        />
        <button
          disabled={busy}
          className={`dropzone ${dragging ? "dragging" : ""} ${selectedName ? "has-file" : ""}`}
          onClick={() => fileInput.current.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            chooseFile(e.dataTransfer.files[0]);
          }}
        >
          <span className="upload-icon">
            {selectedName ? <FileVideo size={27} /> : <UploadCloud size={29} />}
          </span>
          <strong>
            {selectedName ? "Change video file" : "Choose a video file"}
          </strong>
          <span>or drop a file</span>
          <small>MP4, MOV, AVI, MKV, WebM · 500 MB max</small>
        </button>
        {staged && (
          <label className="source-label">
            Source
            <input
              value={sourceLabel}
              maxLength={200}
              onChange={(e) => setSourceLabel(e.target.value)}
              placeholder="e.g. Campus gate camera"
            />
          </label>
        )}
        <button
          className={`button primary start-button ${running ? "stop" : ""}`}
          disabled={running ? busy || video?.status !== "running" : !canAnalyze}
          onClick={running ? stop : start}
        >
          {busy ? (
            <Spinner />
          ) : running ? (
            <Square size={15} />
          ) : (
            <Play size={16} fill="currentColor" />
          )}
          {busy
            ? staged
              ? "Uploading video…"
              : "Please wait…"
            : running
              ? video.status === "finishing"
                ? "Preparing playback…"
                : video.status === "stopping"
                  ? "Stopping…"
                  : "Stop analysis"
              : "Start analysis"}
        </button>
        <div className="file-details">
          <div className="section-label">
            <FileVideo size={14} />
            Video details
          </div>
          <dl>
            <div>
              <dt>File name</dt>
              <dd className={!selectedName ? "muted" : ""} title={selectedName}>
                {selectedName || "—"}
              </dd>
            </div>
            <div className="metadata-pair">
              <div>
                <dt>Duration</dt>
                <dd>
                  {metadata?.duration != null
                    ? timecode(metadata.duration)
                    : "—"}
                </dd>
              </div>
              <div>
                <dt>Resolution</dt>
                <dd>
                  {metadata?.width
                    ? `${metadata.width} × ${metadata.height}`
                    : "—"}
                </dd>
              </div>
            </div>
            <div className="metadata-pair">
              <div>
                <dt>Frame rate</dt>
                <dd>
                  {metadata?.fps ? `${metadata.fps.toFixed(1)} FPS` : "—"}
                </dd>
              </div>
              <div>
                <dt>File size</dt>
                <dd>
                  {metadata?.size_bytes ? bytes(metadata.size_bytes) : "—"}
                </dd>
              </div>
            </div>
          </dl>
        </div>
        {localUrl && (
          <video
            key={localUrl}
            src={localUrl}
            preload="metadata"
            className="visually-hidden"
            onLoadedMetadata={(e) => {
              const el = e.currentTarget;
              setLocalMeta((old) => ({
                ...old,
                duration: el.duration,
                width: el.videoWidth,
                height: el.videoHeight,
              }));
            }}
          />
        )}
        <details className="analysis-settings">
          <summary>
            <SlidersHorizontal size={15} />
            Analysis settings
            <ChevronDown size={14} />
          </summary>
          <div className="settings-body">
            <label>
              Minimum confidence <b>{Math.round(threshold * 100)}%</b>
              <input
                type="range"
                min="25"
                max="95"
                step="5"
                value={Math.round(threshold * 100)}
                disabled={running}
                onChange={(e) => setThreshold(Number(e.target.value) / 100)}
              />
            </label>
            <label>
              Sampling rate
              <div className="select-wrap">
                <select
                  value={sampleFps}
                  disabled={running}
                  onChange={(e) => setSampleFps(Number(e.target.value))}
                >
                  <option value="1">1 frame / second</option>
                  <option value="2">2 frames / second</option>
                  <option value="5">5 frames / second</option>
                </select>
                <ChevronDown size={14} />
              </div>
            </label>
          </div>
        </details>
        <div className="recent-videos">
          <div className="section-label">
            <FolderOpen size={14} />
            Video history<span>{totalVideos}</span>
          </div>
          {videos.length ? (
            <div className="recent-list">
              {videos.map((v) => (
                <button
                  key={v.id}
                  className={`recent-video ${v.id === videoId && !staged ? "selected" : ""}`}
                  onClick={() => selectVideo(v.id)}
                >
                  <FileVideo size={17} />
                  <span>
                    <strong title={v.filename}>{v.filename}</strong>
                    <small>
                      {v.status === "completed"
                        ? `${v.observation_count} cases`
                        : humanStatus(v.status)}
                    </small>
                  </span>
                  {v.status === "completed" ? (
                    <CheckCircle2 size={14} />
                  ) : ACTIVE.includes(v.status) ? (
                    <Spinner size={14} />
                  ) : null}
                </button>
              ))}
            </div>
          ) : (
            <p className="subtle-empty">No videos yet.</p>
          )}
          {videos.length < totalVideos && (
            <button
              className="text-button history-more"
              onClick={loadMoreVideos}
            >
              Show older videos ({totalVideos - videos.length})
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
