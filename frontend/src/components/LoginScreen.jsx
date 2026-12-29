import { useState } from 'react';

export function LoginScreen({ onSubmit, busy, error, theme, onToggleTheme }) {
  const [registerMode, setRegisterMode] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  return (
    <main className="auth-page" data-theme={theme}>
      <form className="auth-card" onSubmit={(event) => { event.preventDefault(); onSubmit({ email, password, registerMode }); }}>
        <button className="theme-toggle auth-theme-toggle" type="button" onClick={onToggleTheme} aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}>{theme === "dark" ? "☀ Light" : "☾ Dark"}</button>
        <div className="brand-mark">L</div><p className="eyebrow">LEXSOURCE AI</p>
        <h1>{registerMode ? "Create your account" : "Welcome back"}</h1>
        <p>Sign in to your legal research workspace.</p>
        <label>Email<input type="email" required autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} /></label>
        <label>Password<div className="auth-password-control"><input type={showPassword ? "text" : "password"} required minLength={registerMode ? 10 : 1} autoComplete={registerMode ? "new-password" : "current-password"} value={password} onChange={(event) => setPassword(event.target.value)} /><button type="button" className="password-visibility-toggle" onClick={() => setShowPassword((visible) => !visible)} aria-label={showPassword ? "Hide password" : "Show password"} aria-pressed={showPassword}>{showPassword ? "Hide" : "Show"}</button></div></label>
        {registerMode && <small>The first account created becomes the administrator.</small>}
        {error && <p className="auth-error" role="alert">{error}</p>}
        <button className="ask-button" disabled={busy}>{busy ? "Please wait…" : registerMode ? "Create account" : "Sign in"}</button>
        <button className="auth-toggle" type="button" onClick={() => setRegisterMode(!registerMode)}>{registerMode ? "Already registered? Sign in" : "New here? Create the first account"}</button>
      </form>
    </main>
  );
}
