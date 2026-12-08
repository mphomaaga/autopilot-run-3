import { errorMessage } from "../api/client";

/** Shows an error (an ApiError, or any other) as one sentence. Shows nothing when there is none. */
export default function ErrorMessage({ error }: { error: unknown }) {
  if (error === null || error === undefined || error === "") return null;
  return (
    <p className="error" role="alert">
      {typeof error === "string" ? error : errorMessage(error)}
    </p>
  );
}
