import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { Route, Switch } from "wouter";
import { isActive, useRuns } from "./api/client";
import { Metal } from "./components/Metal";
import { Page, Problem } from "./components/ui";
import { Compare } from "./pages/Compare";
import { History } from "./pages/History";
import { Run } from "./pages/Run";
import { Start } from "./pages/Start";
import { followPointer } from "./pointer";
import { applySettings } from "./settings";
import { useRests } from "./timing";
import "./styles/theme.css";

applySettings();
followPointer();
matchMedia("(prefers-color-scheme: light)").addEventListener("change", applySettings);
const queries = new QueryClient({ defaultOptions: { queries: { retry: 1 } } });

function Backdrop() {
  const runs = useRuns();
  const rests = useRests(runs.data?.some((run) => isActive(run.state)) ?? true);
  return <Metal still={rests} />;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queries}>
      <Backdrop />
      <Switch>
        <Route path="/" component={Start} />
        <Route path="/history" component={History} />
        <Route path="/compare/:a/:b">{({ a, b }) => <Compare a={Number(a)} b={Number(b)} />}</Route>
        <Route path="/runs/:id">{({ id }) => <Run key={id} id={Number(id)} />}</Route>
        <Route>
          <Page>
            <Problem>This page does not exist.</Problem>
          </Page>
        </Route>
      </Switch>
    </QueryClientProvider>
  </StrictMode>,
);
