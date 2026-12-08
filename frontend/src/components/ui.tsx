"use client";

import clsx from "clsx";
import { AlertTriangle, Inbox, Loader2, Lock, X } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useId,
  useRef,
  useState,
  type ComponentProps,
  type ReactNode,
} from "react";
import { ApiError } from "@/lib/api";

export { clsx as cx };

type Variant = "primary" | "secondary" | "ghost" | "danger";
const variants: Record<Variant, string> = {
  primary: "bg-brand-600 text-white hover:bg-brand-700 shadow-sm",
  secondary: "bg-white text-ink border border-line hover:bg-surface shadow-sm",
  ghost: "text-ink hover:bg-brand-50",
  danger: "bg-danger text-white hover:bg-red-800 shadow-sm",
};
const sizes = {
  sm: "h-8 px-3 text-sm",
  md: "h-10 px-4 text-sm",
  lg: "h-12 px-6 text-base",
};

export function Button({
  variant = "primary",
  size = "md",
  loading,
  className,
  children,
  disabled,
  ...rest
}: ComponentProps<"button"> & {
  variant?: Variant;
  size?: keyof typeof sizes;
  loading?: boolean;
}) {
  return (
    <button
      {...rest}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={clsx(
        "inline-flex items-center justify-center gap-2 rounded-lg font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-60",
        variants[variant],
        sizes[size],
        className,
      )}
    >
      {loading && <Loader2 className="size-4 animate-spin" aria-hidden />}
      {children}
    </button>
  );
}

export function LinkButton({
  variant = "primary",
  size = "md",
  className,
  ...rest
}: ComponentProps<typeof Link> & {
  variant?: Variant;
  size?: keyof typeof sizes;
}) {
  return (
    <Link
      {...rest}
      className={clsx(
        "inline-flex items-center justify-center gap-2 rounded-lg font-medium transition-colors",
        variants[variant],
        sizes[size],
        className,
      )}
    />
  );
}

export function Card({ className, ...rest }: ComponentProps<"div">) {
  return (
    <div
      {...rest}
      className={clsx(
        "rounded-card border border-line bg-white shadow-[0_1px_2px_rgb(15_31_46/0.04)]",
        className,
      )}
    />
  );
}

export function CardHeader({
  title,
  action,
  description,
}: {
  title: ReactNode;
  action?: ReactNode;
  description?: ReactNode;
}) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-line px-5 py-4">
      <div>
        <h2 className="text-base font-semibold">{title}</h2>
        {description && (
          <p className="mt-0.5 text-sm text-muted">{description}</p>
        )}
      </div>
      {action}
    </div>
  );
}

export function PageHeader({
  title,
  description,
  actions,
  back,
}: {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  back?: { href: string; label: string };
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        {back && (
          <Link
            href={back.href}
            className="mb-1 inline-block text-sm text-brand-700 hover:underline"
          >
            ← {back.label}
          </Link>
        )}
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {description && (
          <p className="mt-1 max-w-2xl text-sm text-muted [&_a]:underline [&_a]:underline-offset-2">
            {description}
          </p>
        )}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

const control =
  "w-full rounded-lg border border-line bg-white px-3 text-sm text-ink placeholder:text-slate-400 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200 aria-[invalid=true]:border-danger";

export function Field({
  label,
  error,
  hint,
  children,
  required,
  className,
}: {
  label: ReactNode;
  error?: string;
  hint?: ReactNode;
  children: (props: {
    id: string;
    "aria-invalid"?: boolean;
    "aria-describedby"?: string;
    required?: boolean;
  }) => ReactNode;
  required?: boolean;
  className?: string;
}) {
  const id = useId();
  const describedBy =
    [error ? `${id}-err` : null, hint ? `${id}-hint` : null]
      .filter(Boolean)
      .join(" ") || undefined;
  return (
    <div className={className}>
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium">
        {label}
        {required && (
          <span className="text-danger" aria-hidden>
            {" "}
            *
          </span>
        )}
      </label>
      {children({
        id,
        "aria-invalid": error ? true : undefined,
        "aria-describedby": describedBy,
        required,
      })}
      {hint && !error && (
        <p id={`${id}-hint`} className="mt-1 text-xs text-muted">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-err`} className="mt-1 text-xs font-medium text-danger">
          {error}
        </p>
      )}
    </div>
  );
}

export function Input({ className, ...rest }: ComponentProps<"input">) {
  return <input {...rest} className={clsx(control, "h-10", className)} />;
}
export function Select({ className, ...rest }: ComponentProps<"select">) {
  return <select {...rest} className={clsx(control, "h-10 pr-8", className)} />;
}
export function Textarea({ className, ...rest }: ComponentProps<"textarea">) {
  return (
    <textarea {...rest} className={clsx(control, "min-h-24 py-2", className)} />
  );
}

export function Checkbox({
  label,
  description,
  className,
  ...rest
}: ComponentProps<"input"> & { label: ReactNode; description?: ReactNode }) {
  const id = useId();
  return (
    <div className={clsx("flex gap-3", className)}>
      <input
        id={id}
        type="checkbox"
        {...rest}
        className="mt-0.5 size-4 shrink-0 rounded border-line accent-brand-600"
      />
      <label htmlFor={id} className="text-sm">
        <span className="font-medium">{label}</span>
        {description && (
          <span className="mt-0.5 block text-muted">{description}</span>
        )}
      </label>
    </div>
  );
}

const tones = {
  gray: "bg-slate-100 text-slate-700",
  brand: "bg-brand-50 text-brand-800",
  blue: "bg-blue-50 text-blue-800",
  green: "bg-green-50 text-green-800",
  amber: "bg-amber-50 text-amber-800",
  red: "bg-red-50 text-red-800",
  purple: "bg-purple-50 text-purple-800",
};
export type Tone = keyof typeof tones;
export function Badge({
  tone = "gray",
  children,
  className,
}: {
  tone?: Tone;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap",
        tones[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

/** Status chips: one colour language for every entity (contracts, approvals, deadlines, risks ...). */
const statusTone: Record<string, Tone> = {
  draft: "gray",
  in_review: "purple",
  in_approval: "amber",
  active: "green",
  notice_given: "blue",
  ended: "gray",
  pending: "amber",
  approved: "green",
  rejected: "red",
  withdrawn: "gray",
  open: "amber",
  decided: "green",
  missed: "red",
  renewed: "blue",
  accepted: "gray",
  resolved: "green",
  done: "green",
  queued: "amber",
  running: "blue",
  failed: "red",
  suggested: "purple",
  confirmed: "green",
  corrected: "blue",
  missing: "gray",
};
export function StatusBadge({
  status,
  group = "status",
}: {
  status: string;
  group?: string;
}) {
  const t = useTranslations(group);
  return (
    <Badge tone={statusTone[status] ?? "gray"}>
      {t.has(status as "active") ? t(status as "active") : status}
    </Badge>
  );
}
const severityTone: Record<string, Tone> = { high: "red", medium: "amber", low: "blue" };
export function SeverityBadge({ severity }: { severity: string }) {
  const t = useTranslations("severity");
  return (
    <Badge tone={severityTone[severity] ?? "gray"}>
      {t.has(severity as "high") ? t(severity as "high") : severity}
    </Badge>
  );
}
export function Spinner({ label }: { label?: string }) {
  return (
    <span
      role="status"
      className="inline-flex items-center gap-2 text-sm text-muted"
    >
      <Loader2 className="size-4 animate-spin" aria-hidden />
      {label}
    </span>
  );
}

export function LoadingState({ rows = 4 }: { rows?: number }) {
  const t = useTranslations("common");
  return (
    <div role="status" aria-live="polite" className="space-y-3 py-2">
      <span className="sr-only">{t("loading")}</span>
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className="h-10 animate-pulse rounded-lg bg-slate-100"
          style={{ opacity: 1 - i * 0.15 }}
        />
      ))}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center px-6 py-12 text-center">
      <Inbox className="mb-3 size-9 text-slate-300" aria-hidden />
      <p className="font-medium">{title}</p>
      {description && (
        <p className="mt-1 max-w-sm text-sm text-muted">{description}</p>
      )}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function useProblemMessage() {
  const t = useTranslations("errors");
  return useCallback(
    (e: unknown) => {
      if (e instanceof ApiError) {
        if (t.has(e.code as "generic")) return t(e.code as "generic");
        return e.problem.detail ?? t("generic");
      }
      return t("network");
    },
    [t],
  );
}

export function ErrorState({
  error,
  retry,
}: {
  error: unknown;
  retry?: () => void;
}) {
  const t = useTranslations("common");
  const msg = useProblemMessage();
  const forbidden = error instanceof ApiError && error.status === 403;
  return (
    <div
      role="alert"
      className="flex flex-col items-center px-6 py-12 text-center"
    >
      {forbidden ? (
        <Lock className="mb-3 size-9 text-slate-400" aria-hidden />
      ) : (
        <AlertTriangle className="mb-3 size-9 text-warning" aria-hidden />
      )}
      <p className="font-medium">
        {forbidden ? t("forbiddenTitle") : t("errorTitle")}
      </p>
      <p className="mt-1 max-w-sm text-sm text-muted">{msg(error)}</p>
      {retry && !forbidden && (
        <Button variant="secondary" size="sm" className="mt-4" onClick={retry}>
          {t("retry")}
        </Button>
      )}
    </div>
  );
}

export function Alert({
  tone = "info",
  children,
  title,
}: {
  tone?: "info" | "warning" | "danger" | "success";
  children: ReactNode;
  title?: ReactNode;
}) {
  const cls = {
    info: "border-blue-200 bg-blue-50 text-blue-900",
    warning: "border-amber-200 bg-amber-50 text-amber-900",
    danger: "border-red-200 bg-red-50 text-red-900",
    success: "border-green-200 bg-green-50 text-green-900",
  }[tone];
  return (
    <div
      role={tone === "danger" ? "alert" : "status"}
      className={clsx("rounded-lg border px-4 py-3 text-sm", cls)}
    >
      {title && <p className="mb-0.5 font-semibold">{title}</p>}
      {children}
    </div>
  );
}

/** Accessible modal on top of the native <dialog> element (focus trap and Escape for free). */
export function Modal({
  open,
  onClose,
  title,
  children,
  footer,
  wide,
}: {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const t = useTranslations("common");
  const titleId = useId();
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()}
      className={clsx(
        "m-auto w-[calc(100%-2rem)] rounded-card bg-white p-0 shadow-2xl backdrop:bg-slate-900/40",
        wide ? "max-w-3xl" : "max-w-lg",
      )}
    >
      {open && (
        <div>
          <div className="flex items-center justify-between border-b border-line px-5 py-4">
            <h2 id={titleId} className="text-lg font-semibold">
              {title}
            </h2>
            <button
              onClick={onClose}
              className="rounded-md p-1 text-muted hover:bg-surface"
              aria-label={t("close")}
            >
              <X className="size-5" aria-hidden />
            </button>
          </div>
          <div className="max-h-[70vh] overflow-y-auto px-5 py-4">
            {children}
          </div>
          {footer && (
            <div className="flex justify-end gap-2 border-t border-line bg-surface px-5 py-3">
              {footer}
            </div>
          )}
        </div>
      )}
    </dialog>
  );
}

export function ConfirmDialog({
  open,
  onClose,
  onConfirm,
  title,
  children,
  confirmLabel,
  danger,
  loading,
}: {
  open: boolean;
  onClose: () => void;
  onConfirm: () => void;
  title: ReactNode;
  children: ReactNode;
  confirmLabel: string;
  danger?: boolean;
  loading?: boolean;
}) {
  const t = useTranslations("common");
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={title}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {t("cancel")}
          </Button>
          <Button
            variant={danger ? "danger" : "primary"}
            onClick={onConfirm}
            loading={loading}
          >
            {confirmLabel}
          </Button>
        </>
      }
    >
      <div className="text-sm">{children}</div>
    </Modal>
  );
}

// ----- toasts -----
interface Toast {
  id: number;
  text: string;
  tone: "success" | "error";
}
const ToastCtx = createContext<(text: string, tone?: Toast["tone"]) => void>(
  () => undefined,
);
export const useToast = () => useContext(ToastCtx);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Toast[]>([]);
  const push = useCallback((text: string, tone: Toast["tone"] = "success") => {
    const id = Date.now() + Math.random();
    setItems((xs) => [...xs, { id, text, tone }]);
    setTimeout(() => setItems((xs) => xs.filter((x) => x.id !== id)), 5000);
  }, []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed right-4 bottom-4 z-50 flex w-80 flex-col gap-2"
      >
        {items.map((x) => (
          <div
            key={x.id}
            role={x.tone === "error" ? "alert" : "status"}
            className={clsx(
              "pointer-events-auto rounded-lg px-4 py-3 text-sm text-white shadow-lg",
              x.tone === "error" ? "bg-danger" : "bg-ink",
            )}
          >
            {x.text}
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

// ----- tables -----
export function Table({
  children,
  caption,
}: {
  children: ReactNode;
  caption?: string;
}) {
  return (
    // Focusable so keyboard users can scroll wide tables (WCAG 2.1.1).
    <div
      className="overflow-x-auto focus-visible:outline-2 focus-visible:outline-brand-600"
      tabIndex={0}
      role={caption ? "region" : undefined}
      aria-label={caption}
    >
      <table className="w-full text-left text-sm">
        {caption && <caption className="sr-only">{caption}</caption>}
        {children}
      </table>
    </div>
  );
}
export const Th = ({ className, ...rest }: ComponentProps<"th">) => (
  <th
    scope="col"
    {...rest}
    className={clsx(
      "border-b border-line bg-surface px-4 py-2.5 text-xs font-semibold tracking-wide text-muted uppercase",
      className,
    )}
  />
);
export const Td = ({ className, ...rest }: ComponentProps<"td">) => (
  <td
    {...rest}
    className={clsx("border-b border-line px-4 py-3 align-middle", className)}
  />
);

export function Pagination({
  page,
  pageSize,
  total,
  onChange,
}: {
  page: number;
  pageSize: number;
  total: number;
  onChange: (p: number) => void;
}) {
  const t = useTranslations("common");
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <nav
      aria-label={t("pagination")}
      className="flex items-center justify-between gap-4 px-4 py-3 text-sm text-muted"
    >
      <span>{t("pageOf", { page, pages, total })}</span>
      <div className="flex gap-2">
        <Button
          variant="secondary"
          size="sm"
          disabled={page <= 1}
          onClick={() => onChange(page - 1)}
        >
          {t("previous")}
        </Button>
        <Button
          variant="secondary"
          size="sm"
          disabled={page >= pages}
          onClick={() => onChange(page + 1)}
        >
          {t("next")}
        </Button>
      </div>
    </nav>
  );
}

export function Tabs<T extends string>({
  value,
  onChange,
  items,
  label,
}: {
  value: T;
  onChange: (v: T) => void;
  items: { value: T; label: ReactNode }[];
  label: string;
}) {
  return (
    <div
      role="tablist"
      aria-label={label}
      className="inline-flex rounded-lg border border-line bg-white p-0.5"
    >
      {items.map((it) => (
        <button
          key={it.value}
          role="tab"
          aria-selected={value === it.value}
          onClick={() => onChange(it.value)}
          className={clsx(
            "rounded-md px-3 py-1.5 text-sm font-medium",
            value === it.value
              ? "bg-brand-600 text-white"
              : "text-muted hover:text-ink",
          )}
        >
          {it.label}
        </button>
      ))}
    </div>
  );
}

export function Stat({
  label,
  value,
  hint,
  tone,
}: {
  label: ReactNode;
  value: ReactNode;
  hint?: ReactNode;
  tone?: "danger" | "success";
}) {
  return (
    <Card className="p-5">
      <p className="text-sm text-muted">{label}</p>
      <p
        className={clsx(
          "tabular mt-1 text-3xl font-semibold tracking-tight",
          tone === "danger" && "text-danger",
          tone === "success" && "text-success",
        )}
      >
        {value}
      </p>
      {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
    </Card>
  );
}
