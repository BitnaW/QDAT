import { useEffect, useState } from "react";
import { listAnnotations } from "../api";

// Loads the accepted annotations of one code. Pass `version` (for example the
// codes array) so the list reloads whenever the codebook is reloaded.
export default function useAcceptedAnnotations(codeId, version) {
  const [annotations, setAnnotations] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!codeId) {
      setAnnotations([]);
      return undefined;
    }
    let cancelled = false;
    listAnnotations({ codeId, status: "accepted" })
      .then((loaded) => {
        if (cancelled) return;
        setAnnotations(loaded);
        setError("");
      })
      .catch((err) => !cancelled && setError(err.message));
    return () => {
      cancelled = true;
    };
  }, [codeId, version]);

  return { annotations, error };
}
