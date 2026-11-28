export type AgentsTab = "my" | "assistant" | "history" | "oversight";

export function getAgentsTabs(role: string | null | undefined): AgentsTab[];
export function resolveAgentsTab(
  role: string | null | undefined,
  requestedTab: string | null | undefined,
): AgentsTab;
