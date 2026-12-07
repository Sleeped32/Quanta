import { useId, type ComponentPropsWithRef, type ReactNode } from "react";

type ButtonProps = Omit<ComponentPropsWithRef<"button">, "aria-busy" | "aria-disabled"> & {
  busy?: boolean;
  tone?: "primary" | "secondary";
};

export function Button({
  busy = false, tone = "secondary", type = "button", className, onClick, children, ...props
}: ButtonProps) {
  return (
    <button
      {...props}
      type={type}
      className={className ? `quanta-button ${className}` : "quanta-button"}
      data-tone={tone}
      aria-busy={busy || undefined}
      aria-disabled={busy || undefined}
      onClick={(event) => {
        if (busy) {
          event.preventDefault();
          event.stopPropagation();
          return;
        }
        onClick?.(event);
      }}
    >
      {children}
      {busy && <span className="quanta-button__busy" aria-hidden="true">…</span>}
    </button>
  );
}

type TextFieldProps = Omit<ComponentPropsWithRef<"input">, "children"> & {
  label: string;
  hint?: string;
  error?: string;
};

export function TextField({
  label, hint, error, id, "aria-describedby": describedBy, "aria-invalid": invalid,
  className, ...props
}: TextFieldProps) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  const hintId = hint ? `${inputId}-hint` : undefined;
  const errorId = error ? `${inputId}-error` : undefined;
  const descriptions = [describedBy, hintId, errorId].filter(Boolean).join(" ");
  return (
    <div className="quanta-field">
      <label htmlFor={inputId}>{label}</label>
      <input
        {...props}
        id={inputId}
        className={className ? `quanta-input ${className}` : "quanta-input"}
        aria-describedby={descriptions || undefined}
        aria-invalid={error ? true : invalid}
      />
      {hint && <div className="quanta-field__hint" id={hintId}>{hint}</div>}
      {error && <div className="quanta-field__error" id={errorId}>{error}</div>}
    </div>
  );
}

type CheckboxFieldProps = Omit<ComponentPropsWithRef<"input">, "children" | "type"> & {
  label: string;
};

export function CheckboxField({ label, id, className, ...props }: CheckboxFieldProps) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  return (
    <label className="quanta-checkbox" htmlFor={inputId}>
      <input {...props} id={inputId} className={className} type="checkbox" />
      <span>{label}</span>
    </label>
  );
}

type StatusMessageProps = {
  children: ReactNode;
  tone?: "info" | "success" | "warning" | "danger";
  urgent?: boolean;
};

export function StatusMessage({ children, tone = "info", urgent = false }: StatusMessageProps) {
  return (
    <div className="quanta-status" data-tone={tone} role={urgent ? "alert" : "status"}>
      {children}
    </div>
  );
}

type PanelProps = Omit<ComponentPropsWithRef<"section">, "aria-labelledby"> & {
  heading: string;
};

export function Panel({ heading, className, children, ...props }: PanelProps) {
  const headingId = useId();
  return (
    <section
      {...props}
      className={className ? `quanta-panel ${className}` : "quanta-panel"}
      aria-labelledby={headingId}
    >
      <h2 id={headingId} className="quanta-panel__heading">{heading}</h2>
      {children}
    </section>
  );
}
