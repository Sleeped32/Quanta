/** Version 1 message shapes for Quanta's local IPC boundary. */
export const PROTOCOL_VERSION = 1;

const jobStates = ["queued", "running", "succeeded", "failed", "cancelled", "interrupted"] as const;
const errorCodes = [
  "unsupported_version", "invalid_payload", "unknown_operation",
  "unknown_job", "handshake_required", "internal_error",
] as const;
type JobState = typeof jobStates[number];
type ErrorCode = typeof errorCodes[number];

type Envelope = { version: typeof PROTOCOL_VERSION; id: number };
export type Request = Envelope & {
  kind: "request";
  command: { op: "hello"; versions: number[] } | { op: "cancel"; job: number };
};
export type Reply = Envelope & {
  kind: "reply";
  result: { op: "hello"; version: typeof PROTOCOL_VERSION; capabilities: string[] }
    | { op: "cancel"; job: number; state: JobState };
};
export type ErrorMessage = Envelope & {
  kind: "error";
  code: ErrorCode;
  message: string;
};
export type Progress = Envelope & {
  kind: "event";
  event: { type: "progress"; job: number; sequence: number; state: JobState };
};
export type Message = Request | Reply | ErrorMessage | Progress;

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function fields(value: Record<string, unknown>, ...keys: string[]): boolean {
  return Object.keys(value).length === keys.length && keys.every((key) => Object.hasOwn(value, key));
}

function positiveInteger(value: unknown): value is number {
  return typeof value === "number" && Number.isInteger(value) && value >= 1 && value <= 0xffff_ffff;
}

function text(value: unknown): value is string {
  return typeof value === "string" && value.length > 0 && value.isWellFormed();
}

function isState(value: unknown): value is JobState {
  return jobStates.some((state) => value === state);
}

function command(value: unknown): boolean {
  if (!isObject(value)) return false;
  switch (value.op) {
    case "hello":
      return fields(value, "op", "versions") && Array.isArray(value.versions)
        && value.versions.length >= 1 && value.versions.length <= 8
        && value.versions.every(positiveInteger);
    case "cancel":
      return fields(value, "op", "job") && positiveInteger(value.job);
    default:
      return false;
  }
}

function result(value: unknown): boolean {
  if (!isObject(value)) return false;
  switch (value.op) {
    case "hello":
      return fields(value, "op", "version", "capabilities") && value.version === PROTOCOL_VERSION
        && Array.isArray(value.capabilities) && value.capabilities.every(text);
    case "cancel":
      return fields(value, "op", "job", "state") && positiveInteger(value.job) && isState(value.state);
    default:
      return false;
  }
}

function isMessage(value: unknown): value is Message {
  if (!isObject(value) || value.version !== PROTOCOL_VERSION || !positiveInteger(value.id)) return false;

  switch (value.kind) {
    case "request":
      return fields(value, "version", "id", "kind", "command") && command(value.command);
    case "reply":
      return fields(value, "version", "id", "kind", "result") && result(value.result);
    case "error":
      return fields(value, "version", "id", "kind", "code", "message")
        && errorCodes.some((code) => value.code === code) && text(value.message);
    case "event": {
      const event = value.event;
      return fields(value, "version", "id", "kind", "event") && isObject(event)
        && fields(event, "type", "job", "sequence", "state") && event.type === "progress"
        && positiveInteger(event.job) && positiveInteger(event.sequence) && isState(event.state);
    }
    default:
      return false;
  }
}

/** Validate an already-decoded JSON message before using its typed fields. */
export function parseMessage(value: unknown): Message {
  if (!isMessage(value)) throw new TypeError("Invalid Quanta IPC v1 message.");
  return value;
}
