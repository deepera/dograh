/**
 * How a version is written wherever it is shown: `v1.45.0 (shuwa-0.0.4)`.
 *
 * The main version is upstream's and moves when the fork rebases; the sub version
 * is ours and identifies what is actually deployed. One helper rather than a
 * template literal per site, so a second display never drifts from the first.
 */

export const UNKNOWN_VERSION = "unknown";

/**
 * `v{main} ({sub})`, degrading to `v{main}` when the sub version is not known —
 * which happens when the backend is unreachable, or is an image built before the
 * fork reported one. A parenthetical reading "(unknown)" would look like a fault
 * in the version rather than in the connection.
 */
export function formatVersion(
  main: string | undefined,
  sub: string | undefined,
): string {
  const primary = `v${main || "dev"}`;
  return !sub || sub === UNKNOWN_VERSION ? primary : `${primary} (${sub})`;
}

/** A commit for display: the first 12 characters, keeping any `-dirty` marker. */
export function shortCommit(commit: string | undefined): string {
  if (!commit || commit === UNKNOWN_VERSION) return UNKNOWN_VERSION;
  const [sha, ...rest] = commit.split("-");
  return [sha.slice(0, 12), ...rest].join("-");
}
