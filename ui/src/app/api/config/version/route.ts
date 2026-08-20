import { NextResponse } from "next/server";

import type { HealthResponse } from "@/client/types.gen";
import { getServerBackendUrl } from "@/lib/apiClient";

// Import version from package.json at build time
import packageJson from "../../../../../package.json";

const HEALTHCHECK_TIMEOUT_MS = 3000;

// This fork's fields on /health. Declared here rather than in src/client/types.gen.ts
// because that file is regenerated from the OpenAPI spec (`npm run generate-client`)
// and a hand-edit there would be overwritten without warning. Optional, so a UI built
// from this fork still works against an API that predates these fields.
type ShuwaHealthFields = {
  shuwa_version?: string;
  shuwa_commit?: string;
  pipecat_commit?: string;
};

const UNKNOWN = "unknown";

function trimTrailingSlash(url: string) {
  return url.endsWith("/") ? url.slice(0, -1) : url;
}

function getHealthcheckFailureMessage(error: unknown, backendUrl: string) {
  const errorName =
    error && typeof error === "object" && "name" in error
      ? String((error as { name?: unknown }).name)
      : "";

  if (errorName === "AbortError" || errorName === "TimeoutError") {
    return `Backend health check timed out after ${HEALTHCHECK_TIMEOUT_MS}ms while trying to reach ${backendUrl}.`;
  }

  return `Backend is not reachable at ${backendUrl}.`;
}

export async function GET() {
  const uiVersion = packageJson.version || "dev";
  const backendUrl = trimTrailingSlash(getServerBackendUrl());
  const healthcheckUrl = `${backendUrl}/api/v1/health`;

  let apiVersion = "unknown";
  let shuwaVersion = UNKNOWN;
  let shuwaCommit = UNKNOWN;
  let pipecatCommit = UNKNOWN;
  let deploymentMode = "oss";
  let authProvider = "local";
  let turnEnabled = false;
  let forceTurnRelay = false;
  let tunnelUrl: string | null = null;
  let backendApiEndpoint: string | null = null;
  let backendStatus: "reachable" | "unreachable" = "unreachable";
  let backendMessage: string | null = `Backend is not reachable at ${backendUrl}.`;

  try {
    const response = await fetch(healthcheckUrl, {
      cache: "no-store",
      signal: AbortSignal.timeout(HEALTHCHECK_TIMEOUT_MS),
    });

    if (!response.ok) {
      backendMessage = `Backend health check at ${healthcheckUrl} returned HTTP ${response.status}.`;
    } else {
      const data = (await response.json()) as HealthResponse & ShuwaHealthFields;
      apiVersion = data.version;
      shuwaVersion = data.shuwa_version || UNKNOWN;
      shuwaCommit = data.shuwa_commit || UNKNOWN;
      pipecatCommit = data.pipecat_commit || UNKNOWN;
      deploymentMode = data.deployment_mode;
      authProvider = data.auth_provider;
      turnEnabled = Boolean(data.turn_enabled);
      forceTurnRelay = Boolean(data.force_turn_relay);
      tunnelUrl = data.tunnel_url ?? null;
      backendApiEndpoint =
        typeof data.backend_api_endpoint === "string" &&
        data.backend_api_endpoint.length > 0
          ? trimTrailingSlash(data.backend_api_endpoint)
          : null;
      backendStatus = "reachable";
      backendMessage = null;
    }
  } catch (error) {
    apiVersion = "unavailable";
    backendMessage = getHealthcheckFailureMessage(error, backendUrl);
  }

  return NextResponse.json({
    ui: uiVersion,
    api: apiVersion,
    shuwaVersion,
    shuwaCommit,
    pipecatCommit,
    deploymentMode,
    authProvider,
    turnEnabled,
    forceTurnRelay,
    tunnelUrl,
    backendApiEndpoint,
    backend: {
      status: backendStatus,
      url: backendUrl,
      healthcheckUrl,
      message: backendMessage,
    },
  });
}
