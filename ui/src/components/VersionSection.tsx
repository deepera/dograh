"use client";

import { useAppConfig } from "@/context/AppConfigContext";
import { shortCommit, UNKNOWN_VERSION } from "@/lib/version";

/**
 * Everything identifying what this deployment is running.
 *
 * The UI and API versions are listed separately because they can genuinely
 * differ — they are built into two images, and rebuilding one without the other
 * is normal during a deployment. Seeing them disagree here is the point.
 *
 * Values come from the API via /health, except the UI version, which the UI knows
 * about itself. Commits are baked into the api image at build time.
 */

function Row({ label, value }: { label: string; value: string }) {
  const unknown = value === UNKNOWN_VERSION;
  return (
    <div className="flex items-baseline justify-between gap-4 py-1.5">
      <span className="text-sm text-muted-foreground">{label}</span>
      <span
        className={`notranslate font-mono text-sm ${unknown ? "text-muted-foreground italic" : ""}`}
        translate="no"
      >
        {value}
      </span>
    </div>
  );
}

export function VersionSection() {
  const { config, loading } = useAppConfig();

  if (loading || !config) {
    return <p className="text-sm text-muted-foreground">Loading version information…</p>;
  }

  const mismatched =
    config.apiVersion !== "unavailable" &&
    config.apiVersion !== "unknown" &&
    config.uiVersion !== config.apiVersion;

  return (
    <div className="divide-y">
      <Row label="Sub version" value={config.shuwaVersion} />
      <Row label="Main version (UI)" value={config.uiVersion} />
      <Row label="Main version (API)" value={config.apiVersion} />
      <Row label="dograh-shuwa commit" value={shortCommit(config.shuwaCommit)} />
      <Row label="pipecat commit" value={shortCommit(config.pipecatCommit)} />

      {mismatched && (
        <p className="pt-3 text-xs text-muted-foreground">
          The UI and API images report different versions, which means one was
          rebuilt without the other.
        </p>
      )}
      {config.shuwaCommit.endsWith("-dirty") && (
        <p className="pt-3 text-xs text-muted-foreground">
          Built from a working tree with uncommitted changes, so the commit above
          does not fully describe this image.
        </p>
      )}
    </div>
  );
}
