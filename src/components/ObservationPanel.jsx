import React from "react";
import {
  Search,
  SlidersHorizontal,
  ChevronDown,
  X,
  ScanLine,
  Image,
  Maximize2,
  Download,
  Clock3,
  Check,
} from "lucide-react";
import { PanelTitle, EvidenceImage, Pill } from "./ui";
import { timecode, STATUSES } from "../lib/format";

export default function ObservationPanel({
  expanded = false,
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
  totalFiltered,
  totalSaved,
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
  page,
  nextPage,
  previousPage,
}) {
  const resetFilters = () => {
    setSearch("");
    setStatusFilter("");
    setTimeFrom("");
    setTimeTo("");
    setCurrentOnly(false);
  };
  const hasFilters =
    search || statusFilter || timeFrom || timeTo || currentOnly;
  return (
    <section
      className={`panel observations-panel ${expanded ? "cases-expanded" : ""}`}
      aria-label="Saved cases"
    >
      {!expanded && (
        <PanelTitle
          title="Cases"
          extra={
            <a className="text-button cases-link" href="#cases">
              View all
            </a>
          }
        />
      )}
      <div className="panel-body cases-body">
        <div className="case-list">
          <div className="filter-row">
            <label className="search-field">
              <Search size={16} />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search source or file"
                aria-label="Search source or filename"
              />
              {search && (
                <button onClick={() => setSearch("")} aria-label="Clear search">
                  <X size={14} />
                </button>
              )}
            </label>
            <div className="select-wrap status-filter">
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                aria-label="Filter by review status"
              >
                <option value="">All statuses</option>
                {STATUSES.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
              <ChevronDown size={14} />
            </div>
            <button
              className={`icon-button filter-button ${advanced ? "active" : ""}`}
              aria-label="Filter by video time"
              aria-expanded={advanced}
              onClick={() => setAdvanced(!advanced)}
            >
              <SlidersHorizontal size={17} />
            </button>
          </div>
          {advanced && (
            <div className="time-filters">
              <label>
                From
                <input
                  placeholder="00:00"
                  value={timeFrom}
                  onChange={(e) => setTimeFrom(e.target.value)}
                />
              </label>
              <label>
                To
                <input
                  placeholder="00:30"
                  value={timeTo}
                  onChange={(e) => setTimeTo(e.target.value)}
                />
              </label>
              <button
                className="text-button"
                onClick={() => {
                  setTimeFrom("");
                  setTimeTo("");
                }}
              >
                Clear
              </button>
              {timeError && <p role="alert">{timeError}</p>}
            </div>
          )}
          <div className="filter-meta">
            <span>
              {totalFiltered} {totalFiltered === 1 ? "case" : "cases"}
            </span>
            {expanded ? (
              hasFilters && (
                <button className="text-button" onClick={resetFilters}>
                  Clear filters
                </button>
              )
            ) : (
              <label>
                <input
                  type="checkbox"
                  checked={currentOnly}
                  onChange={(e) => setCurrentOnly(e.target.checked)}
                  disabled={!videoId}
                />
                Current video only
              </label>
            )}
          </div>
          <div className="observations-table-wrap">
            <table aria-label="Case records">
              <thead>
                <tr>
                  <th>Source</th>
                  <th>Video time</th>
                  <th title="Model confidence score">Score</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((r) => (
                  <tr
                    key={r.id}
                    className={r.id === recordId ? "selected-row" : ""}
                    tabIndex={0}
                    aria-selected={r.id === recordId}
                    onClick={() => selectRecord(r)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        selectRecord(r);
                      }
                    }}
                  >
                    <td title={`${r.source_label} · ${r.filename}`}>
                      <span className="table-file">
                        {r.source_label || r.filename}
                      </span>
                      {r.source_label !== r.filename && (
                        <small className="table-source-file">
                          {r.filename}
                        </small>
                      )}
                    </td>
                    <td className="mono">{timecode(r.video_time_seconds)}</td>
                    <td className="mono">{Math.round(r.confidence * 100)}%</td>
                    <td>
                      <Pill status={r.review_status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!filtered.length && (
              <div className="table-empty">
                <span className="empty-circle">
                  <ScanLine size={24} />
                </span>
                <h3>{totalSaved ? "No matching cases" : "No saved cases"}</h3>
                <p>
                  {totalSaved
                    ? "Adjust or clear the filters."
                    : "Cases are saved automatically during detection."}
                </p>
                {hasFilters ? (
                  <button className="text-button" onClick={resetFilters}>
                    Clear filters
                  </button>
                ) : (
                  expanded && (
                    <a className="text-button" href="#analysis">
                      Analyze a video
                    </a>
                  )
                )}
              </div>
            )}
          </div>
          {(page.total > 50 || page.offset > 0) && (
            <div className="pagination">
              <button onClick={previousPage} disabled={page.offset === 0}>
                Previous
              </button>
              <span>
                {page.total ? page.offset + 1 : 0}–
                {Math.min(page.offset + page.items.length, page.total)} of{" "}
                {page.total}
              </span>
              <button onClick={nextPage} disabled={page.next_offset === null}>
                Next
              </button>
            </div>
          )}
        </div>
        <aside className="observation-detail">
          <div className="detail-title">
            <h3>Case details</h3>
            {record && (
              <span className="tiny-label">
                #{record.id.slice(0, 8).toUpperCase()}
              </span>
            )}
          </div>
          {record ? (
            <>
              <div
                className={`detail-grid ${expanded ? "detail-grid-full" : ""}`}
              >
                <button
                  className={expanded ? "case-evidence-full" : "crop-button"}
                  onClick={() => setModal("evidence")}
                  aria-label="View full evidence"
                >
                  <EvidenceImage
                    src={asset(expanded ? record.image_url : record.crop_url)}
                    alt={
                      expanded
                        ? "Full-frame case evidence"
                        : "Cropped detection"
                    }
                  />
                  <span>
                    <Maximize2 size={13} />
                    View image
                  </span>
                </button>
                <dl className="observation-metadata">
                  <div>
                    <dt>Source</dt>
                    <dd title={record.source_label}>
                      {record.source_label || record.filename}
                    </dd>
                  </div>
                  <div>
                    <dt>Video time</dt>
                    <dd className="mono">
                      {timecode(record.video_time_seconds, true)}
                    </dd>
                  </div>
                  <div>
                    <dt>Frame</dt>
                    <dd className="mono">
                      {String(record.frame_index).padStart(6, "0")}
                    </dd>
                  </div>
                  <div>
                    <dt>Confidence</dt>
                    <dd>{Math.round(record.confidence * 100)}%</dd>
                  </div>
                </dl>
              </div>
              <div className="case-evidence-actions">
                <a
                  className="text-button"
                  href={asset(`/api/observations/${record.id}/evidence`)}
                  download
                >
                  <Download size={15} />
                  Download image
                </a>
                {record.association?.status !== "associated" && (
                  <span className="legacy-context">
                    Rider context unavailable
                  </span>
                )}
              </div>
              <div className="prediction-label">
                <span>No helmet</span>
                <Pill status={record.review_status} />
              </div>
              <div className="note-label">
                <label htmlFor="review-note">Review note</label>
                <button
                  className="text-button"
                  disabled={saving || note === record.review_note || !connected}
                  onClick={() => saveReview(record.review_status)}
                >
                  {saving ? "Saving…" : "Save note"}
                </button>
              </div>
              <textarea
                id="review-note"
                rows={3}
                maxLength={2000}
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder="Add a note"
              />
              <label className="decision-label">Status</label>
              <div className="decision-buttons">
                {STATUSES.map((s) => (
                  <button
                    key={s}
                    className={`decision ${s.toLowerCase()} ${record.review_status === s ? "selected" : ""}`}
                    disabled={
                      saving ||
                      !connected ||
                      (s === "Confirmed" &&
                        record.association?.status !== "associated")
                    }
                    onClick={() => saveReview(s)}
                    title={
                      s === "Confirmed" &&
                      record.association?.status !== "associated"
                        ? "Rider context is required for confirmation"
                        : undefined
                    }
                  >
                    {s === "Pending" ? (
                      <Clock3 size={14} />
                    ) : s === "Confirmed" ? (
                      <Check size={15} />
                    ) : (
                      <X size={15} />
                    )}
                    <span>{s}</span>
                  </button>
                ))}
              </div>
            </>
          ) : (
            <div className="detail-empty">
              <Image size={30} strokeWidth={1.4} />
              <p>Select a case to view its evidence.</p>
            </div>
          )}
        </aside>
      </div>
    </section>
  );
}
