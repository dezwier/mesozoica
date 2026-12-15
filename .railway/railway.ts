// Mesozoica's Railway services, as code (Railway Infrastructure as Code; replaces railway.toml).
// It owns the services built from this repo and the worker's volume: the database and every
// variable stay in the Railway dashboard. Taking a service or the volume out of this file deletes
// it on the next apply (the volume with its data).
//
// Nothing applies on a push. After changing this file:
//   railway link --project 5d3b1c93-dc81-496e-96cb-dac829f0c673 --environment staging
//   railway config plan     # what would change
//   railway config apply
// Production: make promote plans it before moving main and applies it after (learnfromdata
// shared/deploy README, "Railway services").
import { defineRailway, github, project, service, volume } from "railway/iac";

export const partial = "mesozoica";

export default defineRailway((ctx) => {
  const staging = ctx.isEnvironment("staging");
  // Staging deploys development, production deploys main (make promote).
  const mesozoica = github("dezwier/mesozoica", {
    branch: staging ? "development" : "main",
    checkSuites: false,
    rootDirectory: "/backend",
  });
  const region = "europe-west4-drams3a";
  const dockerfile = { buildEnvironment: "V3", builder: "DOCKERFILE", dockerfilePath: "Dockerfile" } as const;

  // Start command: the Dockerfile's CMD.
  const api = service("api", {
    source: mesozoica,
    build: dockerfile,
    replicas: { [region]: 1 },
    // Staging's API sleeps when idle.
    ...(staging ? { deploy: { sleepApplication: true } } : {}),
    networking: { privateNetworkEndpoint: "mesozoica" },
  });
  // The worker's OSM masks. Never remove this: the next apply would delete the volume and its data.
  const fieldGenerateVolume = volume("field-generate-volume", {
    alerts: { usage: { "80": {}, "95": {}, "100": {} } },
    allowOnlineResize: true,
    region,
    sizeMB: 50000,
  });
  // Field generation; its OSM masks live on the volume at /data.
  const worker = service("worker", {
    source: mesozoica,
    build: dockerfile,
    start: "python -m app.workers.field_ensure_worker",
    replicas: { [region]: 1 },
    deploy: { limitOverride: { containers: { cpu: 24, memoryBytes: 24000000000 } } },
    networking: { privateNetworkEndpoint: "field-generate" },
    volumeMounts: { "/data": fieldGenerateVolume },
  });
  // Every scheduled job runs from app/crons (backend/app/crons/crons.yaml); the runner starts the due ones.
  const cron = service("cron", {
    source: mesozoica,
    build: dockerfile,
    start: "python -m app.crons.runner",
    replicas: { [region]: 1 },
    deploy: { cronSchedule: "*/15 * * * *", restartPolicyType: "NEVER" },
  });

  // The project id pins the file to this project (deploy promote reads it too).
  return project("mesozoica", {
    id: "5d3b1c93-dc81-496e-96cb-dac829f0c673",
    variables: { managed: false },
    resources: [api, worker, cron, fieldGenerateVolume],
  });
});
