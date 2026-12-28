import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter } from "react-router";
import App from "./App";
import { ApiError } from "./api/client";
import "./index.css";

const isAuthError = (error: unknown) => error instanceof ApiError && (error.status === 401 || error.status === 403);

const queryClient = new QueryClient({
  // If any request finds the login ha****pired, go to the login page,
  // remembering where we were. The login page itself is excluded, or a
  // logged-out visitor would be sent there forever.
  queryCache: new QueryCache({
    onError: (error, query) => {
      // The "who am I" query is left to RequireAuth, which redirects without
      // reloading the page.
      if (query.queryKey[0] === "me") return;
      if (error instanceof ApiError && error.status === 401 && window.location.pathname !== "/login") {
        const next = encodeURIComponent(window.location.pathname + window.location.search);
        window.location.assign(`/login?next=${next}`);
      }
    },
  }),
  defaultOptions: {
    queries: {
      staleTime: 10_000, // treat data as fresh for 10s before refetching on focus/mount
      // Retry once for flaky networks, but never for "not logged in" or
      // "not allowed": asking again won't change the answer.
      retry: (failureCount, error) => !isAuthError(error) && failureCount < 1,
    },
  },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);