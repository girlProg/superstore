// What stands in a screen's place until its answer is ready.
export function Notice({ answers }: { answers: { state: "loading" | "failed" | "ready" }[] }) {
  const failed = answers.some((answer) => answer.state === "failed");
  return (
    <p className="notice" role="status">
      {failed ? "This could not be loaded. Check your connection and try again." : "Loading…"}
    </p>
  );
}
