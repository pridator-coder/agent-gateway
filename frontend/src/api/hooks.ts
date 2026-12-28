import { skipToken, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api, BASE_URL } from "./client";
import type { LiveEvent, PolicyInput } from "./types";

// Live events (useLiveEvents, below) refresh the screens the moment
// something changes. This slower poll is only a backstop, in case an
// event is ever missed.
const BACKSTOP_INTERVAL = 30_000;

// Query keys are the cache's addresses. Defining them in one place means
// a mutation can invalidate exactly the right entries.
// Keys match by prefix: invalidating ["policies"] also hits ["policies,3].
export const keys = {
  toolCalls: (sessionId?: string) => ["tool-calls", { sessionId }] as const,
  policies: ["policies"] as const,
  policy: (id: number) => ["policies", id] as const,
  pendingApprovals: ["approvals", "pending"] as const,
  session: (id: string) => ["sessions", id] as const,
  metrics: (hours: number, includeEvals: boolean) => ["metrics", { hours, includeEvals }] as const,
  me: ["me"] as const,
};

// --- Auth --------------------------------------------------------------------

// Who's logged in. Fetched once and kept: it only changes on login or logout,
// and both of those update this cache entry directly.
export function useMe() {
  return useQuery({ queryKey: keys.me, queryFn: api.me, staleTime: Infinity });
}

export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ username, password }: { username: string; password: string }) => api.login(username, password),
    onSuccess: (me) => queryClient.setQueryData(keys.me, me),
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.logout,
    // Forget everything fetched as this user, so the next person to log in
    // on this browser never sees it, even for a moment.
    onSettled: () => queryClient.clear(),
  });
}

export function useToolCalls(sessionId?: string, options?: { live?: boolean }) {
  return useQuery({
    queryKey: keys.toolCalls(sessionId),
    queryFn: () => api.listToolCalls(sessionId),
    refetchInterval: options?.live ? BACKSTOP_INTERVAL : false,
  });
}
export function useSession(id: string | undefined) {
  return useQuery({
    queryKey: keys.session(id ?? ""),
    queryFn: id === undefined ? skipToken : () => api.getSession(id),
  });
}

// Aggregates don't need to change with every single event: during an eval
// run that would mean dozens of heavy queries a second. A steady refresh
// every 10 seconds keeps the panel current at a fixed, small cost.
export function useMetrics(hours: number, includeEvals: boolean) {
  return useQuery({
    queryKey: keys.metrics(hours, includeEvals),
    queryFn: () => api.getMetrics(hours, includeEvals),
    refetchInterval: 10_000,
    // Keep showing the old numbers while new ones load after a filter
    // change, instead of flashing a loading message.
    placeholderData: (previous) => previous,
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
// for the same key share one cache entry and one request.
export function usePendingApprovals() {
  return useQuery({
    queryKey: keys.pendingApprovals,
    queryFn: api.listPendingApprovals,
    refetchInterval: BACKSTOP_INTERVAL,
  });
}

export function useDecideApproval() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.decideApproval,
    // Only on success. A 409 means someone else decided first; their
    // decision's live event refreshes the queue and removes the card.
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["approvals"] });
      queryClient.invalidateQueries({ queryKey: ["tool-calls"] });
    },
  });
}

// Opens one SSE connection for as long as the component using it is on
// screen (the Layout, so: as long as the tab is open), and turns each
// event into a cache invalidation. Returns whether the stream is up.
export function useLiveEvents() {
  const queryClient = useQueryClient();
  const [connected, setConnected] = useState(false);

  // This is what effects are for: keeping React in sync with something
  // outside it, here a network connection. The cleanup closes it.
  useEffect(() => {
    // withCredentials sends the login cookie with the stream. EventSource
    // can't set headers, which is one reason the login lives in a cookie.
    const source = new EventSource(`${BASE_URL}/v1/events`, { withCredentials: true });

    source.onopen = () => setConnected(true);
    // EventSource reconnects by itself after an error, so there's nothing
    // to do here except show that we're offline in the meantime.
    source.onerror = () => setConnected(false);

    source.onmessage = (message) => {
      const event = JSON.parse(message.data) as LiveEvent;
      switch (event.type) {
        case "connected":
          // A fresh connection (first load, or after the server restarted).
          // Events sent while we were disconnected are lost, so refresh
          // everything once to catch up.
          queryClient.invalidateQueries();
          break;
        case "tool_call.created":
          // The new call might also be held, so the queue may have grown.
          queryClient.invalidateQueries({ queryKey: ["tool-calls"] });
          queryClient.invalidateQueries({ queryKey: ["approvals"] });
          break;
        case "approval.decided":
          queryClient.invalidateQueries({ queryKey: ["approvals"] });
          queryClient.invalidateQueries({ queryKey: ["tool-calls"] });
          break;
        case "session.updated":
          queryClient.invalidateQueries({ queryKey: ["sessions", event.id] });
          break;
      }
    };

    return () => source.close();
  }, [queryClient]);

  return connected;
}