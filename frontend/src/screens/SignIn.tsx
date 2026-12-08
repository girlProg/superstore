import { useState } from "react";

import { post, RequestFailed } from "../api/client";

// No reference picture exists yet for this screen (flagged to the owner).
// Until one does, this is unstyled: only what the ticket's own words need.

function errorMessage(error: unknown): string {
  if (
    error instanceof RequestFailed &&
    typeof error.body === "object" &&
    error.body !== null &&
    "detail" in error.body &&
    typeof error.body.detail === "string"
  ) {
    return error.body.detail;
  }
  return "Something went wrong. Try again.";
}

function looksLikeEmail(given: string): boolean {
  return given.includes("@");
}

export function SignInScreen() {
  const [given, setGiven] = useState("");
  const [codeSent, setCodeSent] = useState(false);
  const [code, setCode] = useState("");
  const [error, setError] = useState("");

  async function sendCode() {
    setError("");
    try {
      await post("/api/v1/auth/code/", looksLikeEmail(given) ? { email: given } : { phone: given });
      setCodeSent(true);
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }

  async function signIn() {
    setError("");
    try {
      await post(
        "/api/v1/auth/sign-in/",
        looksLikeEmail(given) ? { email: given, code } : { phone: given, code },
      );
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }

  return (
    <div className="sign-in">
      <h1>Sign in</h1>
      <label>
        Email or phone
        <input
          type="text"
          value={given}
          onChange={(event) => {
            setGiven(event.target.value);
          }}
        />
      </label>
      <button
        type="button"
        onClick={() => {
          void sendCode();
        }}
      >
        Send code
      </button>
      {codeSent && (
        <>
          <label>
            Code
            <input
              type="text"
              value={code}
              onChange={(event) => {
                setCode(event.target.value);
              }}
            />
          </label>
          <button
            type="button"
            onClick={() => {
              void signIn();
            }}
          >
            Sign in
          </button>
        </>
      )}
      {error !== "" && <p role="alert">{error}</p>}
    </div>
  );
}
