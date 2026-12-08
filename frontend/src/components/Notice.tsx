import { Skeleton, type SkeletonKind } from "./Skeleton";

export function Notice({
  answers,
  kind = "default",
}: {
  answers: { state: "loading" | "failed" | "ready" }[];
  kind?: SkeletonKind;
}) {
  const failed = answers.some((answer) => answer.state === "failed");
  if (failed) {
    return (
      <p className="notice" role="status">
        This could not be loaded. Check your connection and try again.
      </p>
    );
  }
  return (
    <div className="notice" role="status" aria-label="Loading…">
      <Skeleton kind={kind} />
    </div>
  );
}
