export function getAgentsTabs(role) {
  return role === "admin"
    ? ["assistant", "history", "oversight"]
    : ["my", "history"];
}

export function resolveAgentsTab(role, requestedTab) {
  const tabs = getAgentsTabs(role);
  return tabs.includes(requestedTab)
    ? requestedTab
    : role === "admin"
      ? "assistant"
      : "my";
}
