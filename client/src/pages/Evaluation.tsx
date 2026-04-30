import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Loader2, Play, Database, FlaskConical, Info } from "lucide-react";

const API = "http://localhost:8000";

interface EvalStatus {
  has_eval_data: boolean;
  n_eval_users: number;
  n_eval_events: number;
}

interface SystemResult {
  hit_at_5: number;
  hit_at_10: number;
  hit_at_20: number;
  ndcg_at_5: number;
  ndcg_at_10: number;
  ndcg_at_20: number;
}

interface EvalResults {
  n_eval_users: number;
  n_evaluated: number;
  n_skipped: number;
  k_values: number[];
  systems: string[];
  results: Record<string, SystemResult>;
  error?: string;
}

const SYSTEM_META: Record<string, { label: string; description: string; color: string; bg: string }> = {
  hybrid: {
    label: "Hybrid (Ours)",
    description: "Content-based + Collaborative SVD",
    color: "bg-violet-500",
    bg: "bg-violet-50 dark:bg-violet-950/30",
  },
  collab_only: {
    label: "Baseline 1 — Collaborative",
    description: "TruncatedSVD on implicit feedback only",
    color: "bg-blue-500",
    bg: "bg-blue-50 dark:bg-blue-950/30",
  },
  content_only: {
    label: "Baseline 2 — Content-Based",
    description: "Semantic cosine similarity only",
    color: "bg-emerald-500",
    bg: "bg-emerald-50 dark:bg-emerald-950/30",
  },
  popularity: {
    label: "Baseline 3 — Popularity",
    description: "Ranked by total booking count, no personalisation",
    color: "bg-amber-500",
    bg: "bg-amber-50 dark:bg-amber-950/30",
  },
};

function ScoreBar({ value, max = 1 }: { value: number; max?: number }) {
  const pct = Math.min((value / max) * 100, 100);
  return (
    <div className="flex items-center gap-3 min-w-[140px]">
      <div className="flex-1 h-2 rounded-full bg-muted overflow-hidden">
        <div
          className="h-full rounded-full bg-primary transition-all duration-700"
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-sm font-mono font-semibold tabular-nums w-10 text-right">
        {(value * 100).toFixed(1)}%
      </span>
    </div>
  );
}

function BestBadge({ isBest }: { isBest: boolean }) {
  if (!isBest) return null;
  return (
    <Badge variant="secondary" className="ml-2 text-[10px] px-1.5 py-0 bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-400">
      BEST
    </Badge>
  );
}

function MetricTable({
  results,
  metric,
  k,
}: {
  results: Record<string, SystemResult>;
  metric: "hit" | "ndcg";
  k: number;
}) {
  const key = `${metric}_at_${k}` as keyof SystemResult;
  const values = Object.values(results).map((r) => r[key] as number);
  const maxVal = Math.max(...values, 0.001);

  return (
    <div className="space-y-3">
      {Object.entries(SYSTEM_META).map(([sysKey, meta]) => {
        const val = (results[sysKey]?.[key] as number) ?? 0;
        const isBest = val === maxVal;
        return (
          <div key={sysKey} className={`rounded-lg p-3 ${meta.bg} border border-border/50`}>
            <div className="flex items-center justify-between mb-2">
              <div>
                <div className="flex items-center gap-1.5">
                  <div className={`w-2.5 h-2.5 rounded-full ${meta.color}`} />
                  <span className="text-sm font-medium">{meta.label}</span>
                  <BestBadge isBest={isBest} />
                </div>
                <p className="text-xs text-muted-foreground ml-4">{meta.description}</p>
              </div>
            </div>
            <div className="ml-4">
              <ScoreBar value={val} max={maxVal} />
            </div>
          </div>
        );
      })}
    </div>
  );
}

function ResultsPanel({ data }: { data: EvalResults }) {
  const [activeK, setActiveK] = useState<number>(10);

  const getVal = (sys: string, metric: "hit" | "ndcg", k: number) =>
    ((data.results[sys]?.[`${metric}_at_${k}` as keyof SystemResult] as number) ?? 0);

  const bestFor = (metric: "hit" | "ndcg", k: number) => {
    let best = -1;
    let bestSys = "";
    for (const sys of data.systems) {
      const v = getVal(sys, metric, k);
      if (v > best) { best = v; bestSys = sys; }
    }
    return bestSys;
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4 flex-wrap">
        <span className="text-sm font-medium text-muted-foreground">Evaluated at K =</span>
        {data.k_values.map((k) => (
          <Button
            key={k}
            variant={activeK === k ? "default" : "outline"}
            size="sm"
            onClick={() => setActiveK(k)}
            data-testid={`button-k-${k}`}
          >
            K = {k}
          </Button>
        ))}
      </div>

      <Tabs defaultValue="hit">
        <TabsList>
          <TabsTrigger value="hit">Hit Rate @ {activeK}</TabsTrigger>
          <TabsTrigger value="ndcg">NDCG @ {activeK}</TabsTrigger>
          <TabsTrigger value="table">Full Table</TabsTrigger>
        </TabsList>

        <TabsContent value="hit" className="pt-4">
          <MetricTable results={data.results} metric="hit" k={activeK} />
          <p className="text-xs text-muted-foreground mt-3">
            Hit Rate @ {activeK}: fraction of users for whom the held-out booking appeared in the top {activeK} recommendations.
          </p>
        </TabsContent>

        <TabsContent value="ndcg" className="pt-4">
          <MetricTable results={data.results} metric="ndcg" k={activeK} />
          <p className="text-xs text-muted-foreground mt-3">
            NDCG @ {activeK}: rewards finding the held-out item higher in the ranked list (rank 1 = full score, diminishes logarithmically).
          </p>
        </TabsContent>

        <TabsContent value="table" className="pt-4">
          <div className="rounded-md border overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-52">System</TableHead>
                  {data.k_values.flatMap((k) => [
                    <TableHead key={`hit-${k}`} className="text-center">Hit@{k}</TableHead>,
                    <TableHead key={`ndcg-${k}`} className="text-center">NDCG@{k}</TableHead>,
                  ])}
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.systems.map((sys) => {
                  const meta = SYSTEM_META[sys];
                  return (
                    <TableRow key={sys} data-testid={`row-system-${sys}`}>
                      <TableCell>
                        <div className="flex items-center gap-2">
                          <div className={`w-2.5 h-2.5 rounded-full flex-shrink-0 ${meta.color}`} />
                          <div>
                            <p className="font-medium text-sm">{meta.label}</p>
                            <p className="text-xs text-muted-foreground">{meta.description}</p>
                          </div>
                        </div>
                      </TableCell>
                      {data.k_values.flatMap((k) => [
                        <TableCell key={`hit-${k}`} className="text-center">
                          <span className={`font-mono text-sm font-semibold ${bestFor("hit", k) === sys ? "text-green-600 dark:text-green-400" : ""}`}>
                            {(getVal(sys, "hit", k) * 100).toFixed(1)}%
                            {bestFor("hit", k) === sys && " ★"}
                          </span>
                        </TableCell>,
                        <TableCell key={`ndcg-${k}`} className="text-center">
                          <span className={`font-mono text-sm font-semibold ${bestFor("ndcg", k) === sys ? "text-green-600 dark:text-green-400" : ""}`}>
                            {(getVal(sys, "ndcg", k) * 100).toFixed(1)}%
                            {bestFor("ndcg", k) === sys && " ★"}
                          </span>
                        </TableCell>,
                      ])}
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </div>
          <p className="text-xs text-muted-foreground mt-2">★ = best score in that column</p>
        </TabsContent>
      </Tabs>
    </div>
  );
}

export default function Evaluation() {
  const qc = useQueryClient();
  const [results, setResults] = useState<EvalResults | null>(null);
  const [runError, setRunError] = useState<string | null>(null);

  const { data: status, isLoading: statusLoading } = useQuery<EvalStatus>({
    queryKey: ["/api/evaluation/status"],
    queryFn: () => fetch(`${API}/api/evaluation/status`).then((r) => r.json()),
    refetchInterval: false,
  });

  const generateMutation = useMutation({
    mutationFn: () =>
      fetch(`${API}/api/evaluation/generate`, { method: "POST" }).then((r) => r.json()),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["/api/evaluation/status"] });
    },
  });

  const [isRunning, setIsRunning] = useState(false);

  const runEvaluation = async () => {
    setIsRunning(true);
    setRunError(null);
    try {
      const resp = await fetch(`${API}/api/evaluation/run`);
      const data: EvalResults = await resp.json();
      if (data.error) {
        setRunError(data.error);
      } else {
        setResults(data);
      }
    } catch (e: any) {
      setRunError(e?.message ?? "Unknown error");
    } finally {
      setIsRunning(false);
    }
  };

  return (
    <div className="container mx-auto px-4 py-8 max-w-5xl">
      <div className="mb-8">
        <div className="flex items-center gap-3 mb-2">
          <div className="w-10 h-10 rounded-xl bg-primary/10 flex items-center justify-center">
            <FlaskConical className="w-5 h-5 text-primary" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Recommender Evaluation</h1>
            <p className="text-muted-foreground text-sm">
              Leave-one-out benchmarking across four systems on 100 synthetic test users
            </p>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        <Card className={`border-2 ${status?.has_eval_data ? "border-green-500/30" : "border-dashed"}`}>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-2">
              <Database className="w-4 h-4" /> Test Dataset
            </CardTitle>
          </CardHeader>
          <CardContent>
            {statusLoading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : status?.has_eval_data ? (
              <div>
                <p className="text-2xl font-bold text-green-600 dark:text-green-400">Ready</p>
                <p className="text-xs text-muted-foreground mt-1">
                  {status.n_eval_users} users · {status.n_eval_events} events
                </p>
              </div>
            ) : (
              <div>
                <p className="text-2xl font-bold text-muted-foreground">Not generated</p>
                <p className="text-xs text-muted-foreground mt-1">Generate data before running</p>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Protocol</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm font-medium">Leave-One-Out</p>
            <p className="text-xs text-muted-foreground mt-1">
              Most recent booking held out per user, system predicts it from training history
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Metrics</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm font-medium">Hit Rate + NDCG</p>
            <p className="text-xs text-muted-foreground mt-1">
              At K ∈ {"{5, 10, 20}"}. NDCG penalises lower-ranked hits.
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="flex flex-wrap gap-3 mb-8">
        {!status?.has_eval_data && (
          <Button
            onClick={() => generateMutation.mutate()}
            disabled={generateMutation.isPending || statusLoading}
            variant="outline"
            data-testid="button-generate-eval-data"
          >
            {generateMutation.isPending ? (
              <Loader2 className="w-4 h-4 mr-2 animate-spin" />
            ) : (
              <Database className="w-4 h-4 mr-2" />
            )}
            Generate Test Data
          </Button>
        )}

        <Button
          onClick={runEvaluation}
          disabled={isRunning || !status?.has_eval_data}
          data-testid="button-run-evaluation"
        >
          {isRunning ? (
            <Loader2 className="w-4 h-4 mr-2 animate-spin" />
          ) : (
            <Play className="w-4 h-4 mr-2" />
          )}
          {isRunning ? "Evaluating…" : "Run Evaluation"}
        </Button>

        {isRunning && (
          <p className="text-sm text-muted-foreground self-center">
            Running leave-one-out on {status?.n_eval_users} users — this takes ~10–20 seconds…
          </p>
        )}
      </div>

      {generateMutation.data && (
        <div className="mb-6 p-4 rounded-lg bg-green-50 dark:bg-green-950/30 border border-green-200 dark:border-green-800">
          <p className="text-sm text-green-700 dark:text-green-400">
            {generateMutation.data.status === "already_exists"
              ? `Evaluation data already exists (${generateMutation.data.n_eval_users} users).`
              : `Generated ${generateMutation.data.n_eval_users} users and ${generateMutation.data.n_eval_events} events successfully.`}
          </p>
        </div>
      )}

      {runError && (
        <div className="mb-6 p-4 rounded-lg bg-destructive/10 border border-destructive/20">
          <p className="text-sm text-destructive">{runError}</p>
        </div>
      )}

      {results && !results.error && (
        <div className="space-y-6">
          <div className="flex items-center gap-4 flex-wrap">
            <div className="text-sm text-muted-foreground">
              Evaluated <span className="font-semibold text-foreground">{results.n_evaluated}</span> users
              {results.n_skipped > 0 && (
                <span> · {results.n_skipped} skipped (fewer than 2 bookings)</span>
              )}
            </div>
          </div>

          <ResultsPanel data={results} />

          <Card className="bg-muted/30">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm flex items-center gap-2">
                <Info className="w-4 h-4" /> How to read these results
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground space-y-2">
              <p>
                <strong>Hit Rate @ K</strong> — the fraction of users for whom the held-out event appeared somewhere in the top K recommendations. A hit rate of 60% at K=10 means 6 out of 10 users would have found their next booking in the first 10 results.
              </p>
              <p>
                <strong>NDCG @ K</strong> — normalised discounted cumulative gain. Like hit rate, but a hit at rank 1 scores 1.0, at rank 2 scores 0.63, at rank 10 scores 0.29. It rewards systems that find the right event sooner.
              </p>
              <p>
                <strong>Cold-start note</strong> — the Collaborative baseline requires enough users with overlapping interests. With sparse data it degrades; with many users it should be the strongest signal. The Hybrid combines both, so it is more robust.
              </p>
            </CardContent>
          </Card>
        </div>
      )}

      {!results && !isRunning && (
        <div className="rounded-xl border-2 border-dashed p-12 text-center text-muted-foreground">
          <FlaskConical className="w-10 h-10 mx-auto mb-3 opacity-30" />
          <p className="font-medium">No results yet</p>
          <p className="text-sm mt-1">
            {status?.has_eval_data
              ? 'Press "Run Evaluation" to benchmark all four systems.'
              : 'Generate the test dataset first, then run the evaluation.'}
          </p>
        </div>
      )}
    </div>
  );
}
