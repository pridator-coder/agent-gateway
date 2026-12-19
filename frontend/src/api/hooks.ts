import { skipToken, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";
import type { PolicyInput } from "./types";

// Query keys are the cache's addresses. Defining them in one place means
// a mutation can invalidate exactly the right entries.
// Keys match by prefix: invalidating ["policies"] also hits ["policies,3].
export const keys = {
  toolCalls: (sessionId?: string) => ["tool-calls", { sessionId }] as const,
  policies: ["policies"] as const,
  policy: (id: number) => ["policies", id] as const,
  pendingApprovals: ["approvals", "pending"] as const,
};

export function useToolCalls(sessionId?: string, options?: { live?: boolean }) {
  return useQuery({
    queryKey: keys.toolCalls(sessionId),
    queryFn: () => api.listToolCalls(sessionId),
    // Polling stands in for the SSE stream until days 11–14.
    refetchInterval: options?.live ? 3000 : false,
  });
} 
 
export function usePolicies() {
  return useQuery({ queryKey: keys.policies, queryFn: api.listPolicies });
}

// skipToken: on /policies/new there is no id, so don't fetch at all.
export function usePolicy(id: number | undefined) {
  return useQuery({
    queryKey: keys.policy(id ?? -1),
    queryFn: id === undefined ? skipToken : () => api.getPolicy(id),
  });
}

export function useSavePolicy() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id?: number; input: PolicyInput }) =>
      id === undefined ? api.createPolicy(input) : api.updatePolicy(id, input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.policies }),
  });
}

// Used by both the approvals page and the nav badge. Two components asking
// for the same key share one cache entry and one request every 3 seconds.
export function usePendingApprovals() {
  return useQuery({
    queryKey: keys.pendingApprovals,
    queryFn: api.listPendingApprovals,
    refetchInterval: 3000,
  });
}

export function useDecideApproval() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.decideApproval,
    // Only on success. After a 409 ("already decided"), the card stays a few
    // seconds so the reviewer can read why, then the next poll removes it.
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["approvals"] });
      queryClient.invalidateQueries({ queryKey: ["tool-calls"] });
    },
  });
}