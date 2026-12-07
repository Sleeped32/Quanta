const failures = {
  uiRenderFailed: {
    title: "Quanta could not display the workspace.",
    recovery: "Choose Restore workspace to reopen the saved layout and selection.",
  },
  uiOperationFailed: {
    title: "An unexpected operation failed.",
    recovery: "Retry the action. If it fails again, open Diagnostics to find the local event.",
  },
} as const;

export type Failure = keyof typeof failures;

export function failureFor(code: unknown) {
  return code === "uiRenderFailed" ? failures.uiRenderFailed : failures.uiOperationFailed;
}
