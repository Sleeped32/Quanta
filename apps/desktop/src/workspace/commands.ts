import { documents, workspaces, type DocumentId, type WorkspaceId } from "./navigation.ts";

type Action = { type: "switch"; workspace: WorkspaceId }
  | { type: "document"; workspace: WorkspaceId; document: DocumentId }
  | { type: "settings" | "about" | "jobs" | "mentor" };

export type Command = { id: string; title: string; context: string; action: Action };

export const commands: Command[] = [
  ...(Object.keys(workspaces) as WorkspaceId[]).flatMap((workspace): Command[] => {
    const { title, documents: views } = workspaces[workspace];
    return [
      { id: `workspace:${workspace}`, title: `Switch to ${title}`, context: "Workspace", action: { type: "switch", workspace } },
      ...views.map((document): Command => ({
        id: `document:${document}`, title: `Open ${documents[document].title}`, context: title,
        action: { type: "document", workspace, document },
      })),
    ];
  }),
  { id: "settings", title: "Open Settings", context: "Appearance preferences", action: { type: "settings" } },
  { id: "jobs", title: "Open Jobs", context: "Local queue", action: { type: "jobs" } },
  { id: "mentor", title: "Open Trading Mentor", context: "OpenCode Go", action: { type: "mentor" } },
  { id: "about", title: "About Quanta", context: "Application", action: { type: "about" } },
];

export function matchCommands(query: string) {
  const terms = query.trim().toLowerCase().split(/\s+/);
  return commands.filter(({ title, context }) =>
    terms.every((term) => `${title} ${context}`.toLowerCase().includes(term)));
}

export function isPaletteShortcut(event: Pick<KeyboardEvent,
  "key" | "ctrlKey" | "altKey" | "shiftKey" | "metaKey" | "isComposing" | "repeat" | "defaultPrevented"
>) {
  return event.key.toLowerCase() === "k" && event.ctrlKey &&
    !event.altKey && !event.shiftKey && !event.metaKey &&
    !event.isComposing && !event.repeat && !event.defaultPrevented;
}
