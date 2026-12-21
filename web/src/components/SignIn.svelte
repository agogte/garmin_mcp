<script lang="ts">
  import { onMount, tick } from "svelte";
  import { cancelSignIn, sendCode, signIn, type SignInResult } from "../lib/api";

  let { needsCode = false, ondone }: { needsCode?: boolean; ondone: () => void } = $props();

  const MESSAGES: Partial<Record<SignInResult["state"], string>> = {
    wrong_login: "That email or password didn't work. Check both and try again.",
    wrong_code: "That code didn't work. Check for the newest one and try again.",
    expired: "That sign-in timed out. Enter your password again.",
    rate_limited: "Garmin is limiting sign-ins right now. Wait a few minutes, then try again.",
    unreachable: "Garmin didn't respond as expected. Check your connection and try again.",
  };

  // svelte-ignore state_referenced_locally
  let step = $state<"login" | "code">(needsCode ? "code" : "login");
  let email = $state("");
  let password = $state("");
  let code = $state("");
  let busy = $state(false);
  let error = $state("");
  let emailField = $state<HTMLInputElement>();
  let passwordField = $state<HTMLInputElement>();
  let codeField = $state<HTMLInputElement>();

  onMount(() => (step === "code" ? codeField : emailField)?.focus());

  async function startOver() {
    step = "login";
    error = "";
    code = "";
    // Best effort: the server also forgets it after ten minutes.
    cancelSignIn().catch(() => {});
    await tick();
    emailField?.focus();
  }

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    if (busy) return;
    busy = true;
    error = "";
    try {
      const { state } = step === "login" ? await signIn(email.trim(), password) : await sendCode(code.trim());
      if (state === "ok") return ondone();
      if (state === "needs_code") {
        step = "code";
        await tick();
        codeField?.focus();
        return;
      }
      error = MESSAGES[state] ?? "";
      if (state === "expired") step = "login";
      code = "";
      await tick();
      (step === "code" ? codeField : passwordField)?.focus();
    } catch {
      error = "The dashboard server isn't reachable. Is garmin-dashboard still running?";
    } finally {
      // The page never holds the password longer than the request.
      password = "";
      busy = false;
    }
  }
</script>

<section class="signin">
  <h1>{step === "login" ? "Sign in to Garmin." : "Check for a code."}</h1>
  <p class="lead">
    {step === "login" ? "See your fitness, form and records." : "It's in your email, texts or authenticator app."}
  </p>

  <form onsubmit={submit} aria-busy={busy}>
    {#if step === "login"}
      <label for="email">Email</label>
      <input id="email" type="email" autocomplete="username" required bind:value={email} bind:this={emailField} aria-describedby="signin-error" />
      <label for="password">Password</label>
      <input id="password" type="password" autocomplete="current-password" required bind:value={password} bind:this={passwordField} aria-describedby="signin-error" />
    {:else}
      <label for="code">Code</label>
      <input id="code" class="code" inputmode="numeric" autocomplete="one-time-code" maxlength="8" required bind:value={code} bind:this={codeField} aria-describedby="signin-error" />
    {/if}
    <p id="signin-error" class="error" role="alert">{#if error}<span aria-hidden="true">!</span>{error}{/if}</p>
    <button class="submit pressable" disabled={busy}>
      {busy ? "Signing in…" : step === "login" ? "Sign in" : "Continue"}
    </button>
    {#if step === "code"}
      <button type="button" class="back" onclick={startOver}>Start over</button>
    {/if}
  </form>
</section>

<section class="promise">
  <h2>Your password is never saved.</h2>
  <p>
    It goes from this computer straight to Garmin. Only a session token is kept here, in a file that only you can read.
  </p>
</section>

<style>
  section {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: var(--sp-9) var(--sp-5);
    text-align: center;
  }
  h1,
  h2,
  p {
    margin: 0;
    font-family: var(--font-display);
  }
  .signin {
    background: var(--canvas);
  }
  h1 {
    font-size: clamp(34px, 6vw, 56px);
    line-height: 1.07;
    font-weight: 600;
    letter-spacing: -0.28px;
  }
  .lead {
    margin-top: var(--sp-3);
    font-size: clamp(21px, 3vw, 28px);
    line-height: 1.14;
    letter-spacing: 0.196px;
  }
  form {
    display: flex;
    flex-direction: column;
    width: min(100%, 360px);
    margin-top: var(--sp-7);
    text-align: left;
  }
  label {
    margin: 0 0 var(--sp-2) 20px;
    font-size: 14px;
    font-weight: 600;
    letter-spacing: -0.224px;
  }
  input {
    height: 44px;
    margin-bottom: var(--sp-5);
    padding: 0 20px;
    border: 1px solid var(--field-line);
    border-radius: var(--r-pill);
    background: var(--canvas);
    color: var(--label);
    font: inherit;
    letter-spacing: inherit;
  }
  input:focus-visible {
    border-radius: var(--r-pill);
    outline-offset: -1px;
  }
  .code {
    text-align: center;
    font-size: 21px;
    letter-spacing: 6px;
    font-variant-numeric: tabular-nums;
  }
  .error {
    font-family: var(--font-text);
    font-size: 14px;
    line-height: 1.43;
    letter-spacing: -0.224px;
    color: var(--critical-ink);
  }
  .error:not(:empty) {
    display: flex;
    gap: var(--sp-2);
    margin: 0 0 var(--sp-5) 20px;
  }
  .error span {
    flex: none;
    display: grid;
    place-items: center;
    width: 18px;
    height: 18px;
    margin-top: 1px;
    border-radius: 50%;
    background: var(--critical);
    color: var(--on-dark);
    font-size: 12px;
    font-weight: 700;
  }
  .submit {
    align-self: center;
    min-height: 44px;
    padding: 11px 22px;
    border-radius: var(--r-pill);
    background: var(--accent);
    color: var(--on-dark);
    line-height: 22px;
  }
  .submit:disabled {
    opacity: 0.6;
  }
  .back {
    align-self: center;
    min-height: 44px;
    margin-top: var(--sp-2);
    color: var(--accent-ink);
  }
  .promise {
    background: var(--tile-dark);
    color: var(--on-dark);
  }
  h2 {
    font-size: clamp(28px, 4vw, 40px);
    line-height: 1.1;
    font-weight: 600;
  }
  .promise p {
    max-width: 30em;
    margin-top: var(--sp-3);
    font-size: 21px;
    line-height: 1.38;
    color: var(--on-dark-2);
  }
</style>
