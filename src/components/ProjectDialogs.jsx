import React from "react";
import { PlugZap, ExternalLink, Download } from "lucide-react";
import { Modal, EvidenceImage } from "./ui";
import { timecode } from "../lib/format";

export default function ProjectDialogs({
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
}) {
  return (
    <>
      {modal === "connection" && (
        <Modal title="Server connection" onClose={() => setModal(null)}>
          <form onSubmit={applyConnection}>
            <label className="form-label">
              Server address
              <input
                type="url"
                placeholder="http://127.0.0.1:8000"
                value={endpointDraft}
                onChange={(e) => setEndpointDraft(e.target.value)}
              />
            </label>
            <p className="connection-hint">
              Leave empty when using the local dashboard.
            </p>
            <button className="button primary" type="submit">
              <PlugZap size={16} />
              Connect
            </button>
          </form>
          {error && (
            <p className="modal-error" role="alert">
              {error}
            </p>
          )}
          <button
            className="text-button guide-link"
            onClick={() => setModal("guide")}
          >
            Setup help
          </button>
        </Modal>
      )}
      {modal === "guide" && (
        <Modal title="Help" onClose={() => setModal(null)}>
          <div className="guide-content">
            <h3>Analyze video</h3>
            <p>
              Upload a video, choose confidence and sampling settings, then
              start analysis.
            </p>
            <h3>Find saved cases</h3>
            <p>
              Eligible no-helmet detections are saved automatically. Open Saved
              cases to search, inspect images and update a decision or note.
            </p>
            <h3>Download records</h3>
            <p>
              Export CSV downloads every case matching the current filters.
              Download image saves the selected case’s evidence.
            </p>
            <h3>No saved cases?</h3>
            <p>
              A case needs a no-helmet score above your selected threshold and a
              clear rider/motorcycle match. Uncertain detections are skipped.
            </p>
            <h3>Local setup</h3>
            <p>
              Run <code>py -3.12 launch.py</code> from the project folder, then
              open{" "}
              <a href="http://127.0.0.1:8000" target="_blank" rel="noreferrer">
                http://127.0.0.1:8000 <ExternalLink size={12} />
              </a>
              .
            </p>
          </div>
        </Modal>
      )}
      {modal === "evidence" && (
        <Modal
          title={record ? "Case evidence" : "Detection frame"}
          wide
          onClose={() => setModal(null)}
        >
          <EvidenceImage
            src={preview}
            alt="Full annotated evidence frame"
            className="full-evidence"
          />
          <div className="evidence-modal-meta">
            <span>
              {record?.filename || video?.filename} ·{" "}
              {timecode(frameTime, true)} · Frame {frameNumber}
            </span>
            <a
              href={
                record
                  ? asset(`/api/observations/${record.id}/evidence`)
                  : preview
              }
              className="button secondary"
              download="helmetguard-evidence.jpg"
            >
              <Download size={15} />
              Download image
            </a>
          </div>
        </Modal>
      )}
    </>
  );
}
