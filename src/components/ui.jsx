import React, { useEffect, useRef, useState } from "react";
import { X, Image, LoaderCircle } from "lucide-react";
export function Pill({ status }) {
  return (
    <span className={`pill ${status.toLowerCase()}`}>
      <span />
      {status}
    </span>
  );
}
export function Spinner({ size = 17 }) {
  return <LoaderCircle size={size} className="spin" />;
}
export function PanelTitle({ step, title, subtitle, extra }) {
  return (
    <div className="panel-heading">
      {step && <div className="step">{step}</div>}
      <div>
        <h2>{title}</h2>
        {subtitle && <p>{subtitle}</p>}
      </div>
      {extra}
    </div>
  );
}
export function EvidenceImage({ src, alt, className = "", onClick }) {
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [src]);
  if (failed)
    return (
      <div className={`missing-image ${className}`}>
        <Image size={22} />
        <span>Evidence image unavailable</span>
      </div>
    );
  return (
    <img
      className={className}
      src={src}
      alt={alt}
      onError={() => setFailed(true)}
      onClick={onClick}
    />
  );
}
export function Modal({ title, children, onClose, wide = false }) {
  const ref = useRef(null);
  useEffect(() => {
    const before = document.activeElement;
    ref.current?.showModal();
    return () => {
      before?.focus?.();
    };
  }, []);
  return (
    <dialog
      className={`modal ${wide ? "wide" : ""}`}
      ref={ref}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === ref.current) onClose();
      }}
    >
      <div className="modal-inner">
        <header>
          <h2>{title}</h2>
          <button
            className="icon-button"
            aria-label="Close dialog"
            onClick={onClose}
          >
            <X size={20} />
          </button>
        </header>
        {children}
      </div>
    </dialog>
  );
}
