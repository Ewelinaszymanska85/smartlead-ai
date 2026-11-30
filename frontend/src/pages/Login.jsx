import { useState } from 'react'
import { API_BASE_URL } from '../api'
import { Link, useNavigate } from 'react-router-dom'

function Login() {
  const navigate = useNavigate()

  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [message, setMessage] = useState('')
  const [isLoading, setIsLoading] = useState(false)

  async function handleLogin(event) {
    event.preventDefault()
    setMessage('')
    setIsLoading(true)

    try {
      const response = await fetch(`${API_BASE_URL}/login`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ username, password }),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(
          typeof data.detail === 'string'
            ? data.detail
            : 'Nie udało się zalogować.'
        )
      }

      if (!data.access_token) {
        throw new Error('Serwer nie zwrócił tokenu logowania.')
      }

      localStorage.setItem('access_token', data.access_token)
      localStorage.setItem('username', data.username)

      // Odczytanie roli u?ytkownika z tokenu JWT.
      const czescTokena = data.access_token.split('.')[1]
      const daneTokena = JSON.parse(
        atob(
          czescTokena
            .replace(/-/g, '+')
            .replace(/_/g, '/')
            .padEnd(Math.ceil(czescTokena.length / 4) * 4, '=')
        )
      )

      localStorage.setItem('role', daneTokena.role)

      navigate('/dashboard')
    } catch (error) {
      setMessage(error.message || 'Nie udało się połączyć z serwerem.')
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <main className="login-page">
      <section className="login-showcase">
        <Link to="/" className="login-brand">
          <span className="login-brand-icon">S</span>
          <span>SmartLead<span className="login-brand-accent"> AI</span></span>
        </Link>

        <div className="login-showcase-content">
          <span className="login-eyebrow">INTELIGENTNE ZARZĄDZANIE RELACJAMI</span>
          <h1>Zarządzaj wszystkimi relacjami z klientami w jednym miejscu.</h1>
          <p>
            Zarządzaj kontaktami, porządkuj zgłoszenia i miej pełną kontrolę nad swoją bazą klientów.
          </p>

          <div className="login-preview">
            <div className="login-preview-top">
              <span className="login-preview-dot"></span>
              <span>SMARTLEAD AI / PANEL</span>
              <span className="login-preview-status">AKTYWNY</span>
            </div>
            <div className="login-preview-body">
              <div className="login-preview-heading">
                <span>Twoje centrum klientów</span>
              </div>
              <div className="login-preview-bottom">
                <div>
                  <strong>Organizacja</strong>
                  <small>Wszystko pod kontrolą</small>
                </div>
                <div className="login-preview-check">✓</div>
              </div>
            </div>
          </div>
        </div>

        <div className="login-showcase-footer">
          <span>SmartLead AI</span>
          <span>Prościej. Przejrzyściej. Skuteczniej.</span>
        </div>
      </section>

      <section className="login-form-side">
        <div className="login-form-wrap">
          <div className="login-mobile-brand">
            <span className="login-brand-icon">S</span>
            <span>SmartLead<span className="login-brand-accent"> AI</span></span>
          </div>

          <div className="login-heading">
            <span className="login-form-eyebrow">STREFA UŻYTKOWNIKA</span>
            <h2>Witaj ponownie</h2>
            <p>Zaloguj się, aby przejść do swojego panelu.</p>
          </div>

          <form className="login-form" onSubmit={handleLogin}>
            <div className="login-field">
              <label htmlFor="username">Nazwa użytkownika</label>
              <input
                id="username"
                name="username"
                type="text"
                autoComplete="username"
                placeholder="Wpisz nazwę użytkownika"
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                required
              />
            </div>

            <div className="login-field">
              <label htmlFor="password">Hasło</label>
              <input
                id="password"
                name="password"
                type="password"
                autoComplete="current-password"
                placeholder="Wpisz hasło"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
              />
            </div>

            {message && (
              <p className="login-error" role="alert" aria-live="polite">
                {message}
              </p>
            )}

            <button
              className="login-submit"
              type="submit"
              disabled={isLoading}
            >
              {isLoading ? 'Logowanie...' : 'Zaloguj się'}
            </button>
          </form>

          <div className="login-register">
            Nie masz jeszcze konta?
            <Link to="/register">Utwórz konto</Link>
          </div>

          <Link to="/" className="login-back">← Powrót na stronę główną</Link>
        </div>

        <div className="login-legal">
          SmartLead AI – Panel zarządzania klientami
        </div>
      </section>
    </main>
  )
}

export default Login
