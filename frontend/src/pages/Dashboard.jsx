import { useEffect, useState } from 'react'
import { API_BASE_URL } from '../api'
import { useNavigate } from 'react-router-dom'

import {
  PieChart,
  Pie,
  Cell,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts'

const STATUS_OPTIONS = [
  { value: 'new', label: 'Nowy' },
  { value: 'contacted', label: 'Skontaktowano się' },
  { value: 'in_progress', label: 'W trakcie realizacji' },
  { value: 'closed', label: 'Zamknięty' },
]

function getStatusLabel(status) {
  return STATUS_OPTIONS.find((option) => option.value === status)?.label || status || '—'
}

function Dashboard() {
  const navigate = useNavigate()
  const [username] = useState(
  () => localStorage.getItem('username') || ''
)
  const [stats, setStats] = useState(null)
  const priorityChartData = [
  { name: 'Wysoki priorytet', value: stats?.high_priority ?? 0 },
  { name: 'Normalny priorytet', value: stats?.normal_priority ?? 0 },
]
  const categoryChartData = Object.entries(stats?.categories ?? {}).map(
  ([name, value]) => ({
    name,
    value,
  }),
)
const statusChartData = Object.entries(stats?.statuses ?? {}).map(
([name, value]) => ({
name: getStatusLabel(name),
value,
}),
)

  const [leads, setLeads] = useState([])
  const [searchTerm, setSearchTerm] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [priorityFilter, setPriorityFilter] = useState('all')
  const [categoryFilter, setCategoryFilter] = useState('all')
  const [message, setMessage] = useState('Ładowanie danych...')
  const [error, setError] = useState('')
  const [updatingLeadId, setUpdatingLeadId] = useState(null)

  const [expandedLeadId, setExpandedLeadId] = useState(null)
  const [expandedDetailsLeadId, setExpandedDetailsLeadId] = useState(null)
  const [leadDetails, setLeadDetails] = useState({})
  const [leadHistory, setLeadHistory] = useState({})
  const [detailsLoadingLeadId, setDetailsLoadingLeadId] = useState(null)
  const [notes, setNotes] = useState({})
  const [notesLoadingLeadId, setNotesLoadingLeadId] = useState(null)
  const [noteDrafts, setNoteDrafts] = useState({})
  const [savingNoteLeadId, setSavingNoteLeadId] = useState(null)
  const [showLeadForm, setShowLeadForm] = useState(false)
  const [newLead, setNewLead] = useState({ name: '', email: '', message: '' })
  const [savingLead, setSavingLead] = useState(false)
  const [successMessage, setSuccessMessage] = useState('')


function clearFilters() {
  setSearchTerm('')
  setStatusFilter('all')
  setPriorityFilter('all')
  setCategoryFilter('all')
}


const filteredLeads = leads.filter((lead) => {
  const query = searchTerm.trim().toLowerCase()

  const matchesSearch =
    (lead.name || '').toLowerCase().includes(query) ||
    (lead.email || '').toLowerCase().includes(query) ||
    (lead.category || '').toLowerCase().includes(query)

  const matchesStatus =
    statusFilter === 'all' || (lead.status || 'new') === statusFilter

  const matchesPriority =
    priorityFilter === 'all' || (lead.priority || '').toLowerCase() === priorityFilter

  const matchesCategory =
    categoryFilter === 'all' || lead.category === categoryFilter

  return matchesSearch && matchesStatus && matchesPriority && matchesCategory
})

const exportToCSV = () => {
  const headers = [
    "ID",
    "Imię i nazwisko",
    "E-mail",
    "Wiadomość",
    "Kategoria",
    "Priorytet",
    "Status",
    "Data utworzenia",
  ];

  const rows = filteredLeads.map((lead) => [
    lead.id ?? "",
    lead.name ?? "",
    lead.email ?? "",
    lead.message ?? "",
    lead.category ?? "",
    lead.priority ?? "",
    STATUS_OPTIONS.find((option) => option.value === lead.status)?.label ??
      lead.status ??
      "",
    lead.created_at ?? "",
  ]);

  const csvContent = [headers, ...rows]
    .map((row) =>
      row
        .map((value) => `"${String(value).replace(/"/g, '""')}"`)
        .join(";")
    )
    .join("\r\n");

  const blob = new Blob(["\uFEFF" + csvContent], {
    type: "text/csv;charset=utf-8;",
  });

  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");

  link.href = url;
  link.download = "smartlead-leady.csv";
  document.body.appendChild(link);
  link.click();
  link.remove();

  URL.revokeObjectURL(url);
};


  useEffect(() => {
  const token = localStorage.getItem('access_token')

  if (!token) {
    navigate('/login', { replace: true })
    return
  }


    async function loadDashboard() {
      try {
        const headers = {
          Authorization: `Bearer ${token}`,
        }

    const [statsResponse, leadsResponse] = await Promise.all([
          fetch(`${API_BASE_URL}/stats`, { headers }),
          fetch(`${API_BASE_URL}/leads?limit=100&sort=newest`, { headers }),
        ])

        if (statsResponse.status === 401 || leadsResponse.status === 401) {
          localStorage.removeItem('access_token')
          localStorage.removeItem('username')
          navigate('/login', { replace: true })
          return
        }

        if (!statsResponse.ok || !leadsResponse.ok) {
          throw new Error('Nie udało się pobrać danych z serwera.')
        }

        const statsData = await statsResponse.json()
        const leadsData = await leadsResponse.json()

        setStats(statsData)
        setLeads(Array.isArray(leadsData) ? leadsData : leadsData.leads || [])
        setMessage('')
      } catch (err) {
        setError(err.message || 'Wystąpił błąd połączenia z serwerem.')
        setMessage('')
      }
    }

    loadDashboard()
  }, [navigate])

  async function handleStatusChange(leadId, newStatus) {
    const token = localStorage.getItem('access_token')
    const previousLead = leads.find((lead) => lead.id === leadId)

    if (!token || !previousLead) {
      navigate('/login', { replace: true })
      return
    }

    setError('')
    setUpdatingLeadId(leadId)

    try {
      const response = await fetch(
        `${API_BASE_URL}/leads/${leadId}/status`,
        {
          method: 'PATCH',
          headers: {
            Authorization: `Bearer ${token}`,
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({ status: newStatus }),
        },
      )

      if (response.status === 401) {
        localStorage.removeItem('access_token')
        localStorage.removeItem('username')
        navigate('/login', { replace: true })
        return
      }

      if (!response.ok) {
        throw new Error('Nie udało się zapisać nowego statusu.')
      }

      const updatedLead = await response.json()

      setLeads((currentLeads) =>
        currentLeads.map((lead) =>
          lead.id === leadId ? updatedLead : lead,
        ),
      )
    } catch (err) {
      setError(err.message || 'Wystąpił błąd podczas zmiany statusu.')
    } finally {
      setUpdatingLeadId(null)
    }
  }

  async function handleRequestDeletion(leadId) {
    const potwierdzenie = window.confirm(
      'Czy na pewno chcesz zgłosić tego klienta do usunięcia? Zgłoszenie wymaga zatwierdzenia przez administratora.'
    )

    if (!potwierdzenie) return

    const token = localStorage.getItem('access_token')

    if (!token) {
      navigate('/login', { replace: true })
      return
    }

    setError('')
    setSuccessMessage('')

    try {
      const response = await fetch(`${API_BASE_URL}/leads/${leadId}`, {
        method: 'DELETE',
        headers: {
          Authorization: `Bearer ${token}`,
        },
      })

      const data = await response.json().catch(() => ({}))

      if (response.status === 401) {
        localStorage.removeItem('access_token')
        localStorage.removeItem('username')
        localStorage.removeItem('role')
        navigate('/login', { replace: true })
        return
      }

      if (!response.ok) {
        throw new Error(
          typeof data.detail === 'string'
            ? data.detail
            : 'Nie udało się zgłosić klienta do usunięcia.'
        )
      }

      setLeads((currentLeads) =>
        currentLeads.filter((lead) => lead.id !== leadId)
      )
      setSuccessMessage(
        data.message || 'Zgłoszenie usunięcia klienta przekazano administratorowi.'
      )
    } catch (err) {
      setError(err.message || 'Wystąpił błąd podczas zgłaszania usunięcia.')
    }
  }

  async function handleToggleNotes(leadId) {
    if (expandedLeadId === leadId) {
      setExpandedLeadId(null)
      return
    }

    setExpandedLeadId(leadId)

    if (notes[leadId] !== undefined) {
      return
    }

    const token = localStorage.getItem('access_token')

    if (!token) {
      navigate('/login', { replace: true })
      return
    }

    setError('')
    setNotesLoadingLeadId(leadId)

    try {
      const response = await fetch(
        `${API_BASE_URL}/leads/${leadId}/notes`,
        {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        },
      )

      if (response.status === 401) {
        localStorage.removeItem('access_token')
        localStorage.removeItem('username')
        navigate('/login', { replace: true })
        return
      }

      if (!response.ok) {
        throw new Error('Nie udało się pobrać notatek klienta.')
      }

      const data = await response.json()
      setNotes((currentNotes) => ({
        ...currentNotes,
        [leadId]: data.notes || [],
      }))
    } catch (err) {
      setError(err.message || 'Wystąpił błąd podczas pobierania notatek.')
    } finally {
      setNotesLoadingLeadId(null)
    }
  }

  async function handleToggleDetails(leadId) {
    if (expandedDetailsLeadId === leadId) {
      setExpandedDetailsLeadId(null)
      return
    }

    setExpandedDetailsLeadId(leadId)

    if (leadDetails[leadId] && leadHistory[leadId] !== undefined) {
      return
    }

    const token = localStorage.getItem('access_token')

    if (!token) {
      navigate('/login', { replace: true })
      return
    }

    setError('')
    setDetailsLoadingLeadId(leadId)

    try {
      const headers = {
        Authorization: `Bearer ${token}`,
      }

      const [leadResponse, historyResponse] = await Promise.all([
        fetch(`${API_BASE_URL}/leads/${leadId}`, { headers }),
        fetch(`${API_BASE_URL}/leads/${leadId}/history`, { headers }),
      ])

      if (leadResponse.status === 401 || historyResponse.status === 401) {
        localStorage.removeItem('access_token')
        localStorage.removeItem('username')
        navigate('/login', { replace: true })
        return
      }

      if (!leadResponse.ok || !historyResponse.ok) {
        throw new Error('Nie udało się pobrać szczegółów klienta.')
      }

      const leadData = await leadResponse.json()
      const historyData = await historyResponse.json()

      setLeadDetails((current) => ({
        ...current,
        [leadId]: leadData,
      }))

      setLeadHistory((current) => ({
        ...current,
        [leadId]: historyData.history || [],
      }))
    } catch (err) {
      setError(err.message || 'Wystąpił błąd podczas pobierania szczegółów klienta.')
    } finally {
      setDetailsLoadingLeadId(null)
    }
  }

  async function handleAddNote(leadId) {
    const content = (noteDrafts[leadId] || '').trim()

    if (!content) {
      setError('Wpisz treść notatki przed zapisaniem.')
      return
    }

    const token = localStorage.getItem('access_token')

    if (!token) {
      navigate('/login', { replace: true })
      return
    }

    setError('')
    setSavingNoteLeadId(leadId)

    try {
      const response = await fetch(
        `${API_BASE_URL}/leads/${leadId}/notes`,
        {
          method: 'POST',
          headers: {
            Authorization: `Bearer ${token}`,
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({ content }),
        },
      )

      if (response.status === 401) {
        localStorage.removeItem('access_token')
        localStorage.removeItem('username')
        navigate('/login', { replace: true })
        return
      }

      if (!response.ok) {
        throw new Error('Nie udało się zapisać notatki.')
      }

      const data = await response.json()

      setNotes((currentNotes) => ({
        ...currentNotes,
        [leadId]: [...(currentNotes[leadId] || []), data.note],
      }))

      setNoteDrafts((currentDrafts) => ({
        ...currentDrafts,
        [leadId]: '',
      }))
    } catch (err) {
      setError(err.message || 'Wystąpił błąd podczas zapisywania notatki.')
    } finally {
      setSavingNoteLeadId(null)
    }
  }


  async function handleCreateLead(event) {
    event.preventDefault()

    const token = localStorage.getItem('access_token')
    if (!token) {
      navigate('/login', { replace: true })
      return
    }

    setError('')
    setSuccessMessage('')
    setSavingLead(true)

    try {
      const response = await fetch(`${API_BASE_URL}/leads`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(newLead),
      })

      if (response.status === 401) {
        localStorage.removeItem('access_token')
        localStorage.removeItem('username')
        navigate('/login', { replace: true })
        return
      }

      let data = {}
      try {
        data = await response.json()
      } catch {
        data = {}
      }

      if (!response.ok) {
        throw new Error(data.detail || 'Nie udało się dodać klienta.')
      }

      setNewLead({ name: '', email: '', message: '' })
      setShowLeadForm(false)
      setSuccessMessage(data.message || 'Klient został dodany.')

      const [statsResponse, leadsResponse] = await Promise.all([
        fetch(`${API_BASE_URL}/stats`, {
          headers: { Authorization: `Bearer ${token}` },
        }),
        fetch(`${API_BASE_URL}/leads?limit=100&sort=newest`, {
          headers: { Authorization: `Bearer ${token}` },
        }),
      ])

      if (statsResponse.ok && leadsResponse.ok) {
        const statsData = await statsResponse.json()
        const leadsData = await leadsResponse.json()
        setStats(statsData)
        setLeads(Array.isArray(leadsData) ? leadsData : leadsData.leads || [])
      }
    } catch (err) {
      setError(err.message || 'Wystąpił błąd podczas dodawania klienta.')
    } finally {
      setSavingLead(false)
    }
  }

  function handleLogout() {
    localStorage.removeItem('access_token')
    localStorage.removeItem('username')
    navigate('/login', { replace: true })
  }

  return (
    <main className="dashboard-page">
      <header className="dashboard-header">
  <a href="/" className="brand dashboard-brand">
    <span className="brand-icon">S</span>
    <span className="dashboard-brand-name">
      SMARTLEAD<span className="brand-accent"> AI</span>
    </span>
  </a>

  <div className="dashboard-user">
    <div className="dashboard-user-profile">
      <span className="dashboard-user-avatar">
        {(username || 'U').charAt(0).toUpperCase()}
      </span>
      <span className="dashboard-user-name">
        {username || 'Użytkownik'}
      </span>
    </div>

    <button
      className="button button-login dashboard-logout"
      type="button"
      onClick={handleLogout}
    >
      Wyloguj się
    </button>
  </div>
</header>

      <section className="dashboard-content">
        <span className="section-label">SMARTLEAD AI</span>
        <h1>Panel główny</h1>
        <p className="dashboard-description">
          Witaj{username ? `, ${username}` : ''}! Oto podsumowanie Twoich leadów.
        </p>

        {message && <p role="status">{message}</p>}
        {error && <p role="alert">{error}</p>}
        {successMessage && <p role="status">{successMessage}</p>}

        {stats && (
  <div className="dashboard-stats">
    <article className="dashboard-stat-card">
      <span>Wszyscy klienci</span>
      <strong>{stats.total ?? '—'}</strong>
    </article>

    <article className="dashboard-stat-card">
      <span>Wysoki priorytet</span>
      <strong>{stats.high_priority ?? '—'}</strong>
    </article>

    <article className="dashboard-stat-card">
      <span>Normalny priorytet</span>
      <strong>{stats.normal_priority ?? '—'}</strong>
    </article>

    <article className="dashboard-stat-card">
      <span>Nowe</span>
      <strong>{stats.statuses?.new ?? '—'}</strong>
    </article>

    <article className="dashboard-stat-card">
      <span>Skontaktowano się</span>
      <strong>{stats.statuses?.contacted ?? '—'}</strong>
    </article>

    <article className="dashboard-stat-card">
      <span>W trakcie realizacji</span>
      <strong>{stats.statuses?.in_progress ?? '—'}</strong>
    </article>

    <article className="dashboard-stat-card">
      <span>Zamknięte</span>
      <strong>{stats.statuses?.closed ?? '—'}</strong>
    </article>
  </div>
)}

  {/* Wykres przedstawiający priorytety leadów */}
<div className="dashboard-chart-card">
  <h2>Priorytety leadów</h2>

  <ResponsiveContainer width="100%" height={300}>
    <PieChart>
      <Pie
        data={priorityChartData}
        dataKey="value"
        nameKey="name"
        cx="50%"
        cy="50%"
        outerRadius={100}
      >
        {priorityChartData.map((entry, index) => (
          <Cell
            key={`priority-${index}`}
            fill={index === 0 ? '#ef4444' : '#3b82f6'}
          />
        ))}
      </Pie>

      <Tooltip />
      <Legend />
    </PieChart>
  </ResponsiveContainer>
</div>


{/* Wykres przedstawiający kategorie leadów */}
<div className="dashboard-chart-card">
  <h2>Kategorie leadów</h2>

  <ResponsiveContainer width="100%" height={300}>
    <PieChart>
      <Pie
        data={categoryChartData}
        dataKey="value"
        nameKey="name"
        cx="50%"
        cy="50%"
        outerRadius={100}
      >
        {categoryChartData.map((entry, index) => (
          <Cell
            key={`category-${entry.name}`}
            fill={['#8b5cf6', '#06b6d4', '#f59e0b', '#10b981'][index % 4]}
          />
        ))}
      </Pie>

      <Tooltip />
      <Legend />
    </PieChart>
  </ResponsiveContainer>
</div>


{/* Wykres przedstawiający statusy leadów */}
<div className="dashboard-chart-card">
  <h2>Statusy leadów</h2>

  <ResponsiveContainer width="100%" height={300}>
    <PieChart>
      <Pie
        data={statusChartData}
        dataKey="value"
        nameKey="name"
        cx="50%"
        cy="50%"
        outerRadius={100}
      >
        {statusChartData.map((entry, index) => (
          <Cell
            key={`status-${entry.name}`}
            fill={['#0ea5e9', '#f59e0b', '#10b981', '#ef4444'][index % 4]}
          />
        ))}
      </Pie>

      <Tooltip />
      <Legend />
    </PieChart>
  </ResponsiveContainer>
</div>


        <section className="dashboard-leads">
          <div className="lead-create-area">
            <button
              className="button button-login"
              type="button"
              onClick={() => {
                setShowLeadForm((current) => !current)
                setError('')
                setSuccessMessage('')
              }}
            >
              {showLeadForm ? 'Anuluj' : '+ Dodaj klienta'}
            </button>

            {showLeadForm && (
              <form className="lead-create-form" onSubmit={handleCreateLead}>
                <h3>Dodaj nowego klienta</h3>

                <label htmlFor="new-lead-name">Imię i nazwisko</label>
                <input
                  id="new-lead-name"
                  type="text"
                  value={newLead.name}
                  onChange={(event) =>
                    setNewLead({ ...newLead, name: event.target.value })
                  }
                  required
                  maxLength={150}
                  placeholder="Np. Jan Kowalski"
                />

                <label htmlFor="new-lead-email">Adres e-mail</label>
                <input
                  id="new-lead-email"
                  type="email"
                  value={newLead.email}
                  onChange={(event) =>
                    setNewLead({ ...newLead, email: event.target.value })
                  }
                  required
                  placeholder="jan@example.com"
                />

                <label htmlFor="new-lead-message">Treść zapytania</label>
                <textarea
                  id="new-lead-message"
                  value={newLead.message}
                  onChange={(event) =>
                    setNewLead({ ...newLead, message: event.target.value })
                  }
                  required
                  placeholder="Opisz, czego potrzebuje klient..."
                />

                <button
                  className="button button-login"
                  type="submit"
                  disabled={savingLead}
                >
                  {savingLead ? 'Zapisywanie...' : 'Zapisz klienta'}
                </button>
              </form>
            )}
          </div>


          <h2>Lista leadów</h2>

            <div className="leads-filters">
  <label htmlFor="lead-search">Szukaj klienta</label>
  <input
    id="lead-search"
    type="text"
    value={searchTerm}
    onChange={(event) => setSearchTerm(event.target.value)}
    placeholder="Imię, e-mail lub kategoria..."
  />

  <label htmlFor="lead-status-filter">Filtruj według statusu</label>
  <select
    id="lead-status-filter"
    value={statusFilter}
    onChange={(event) => setStatusFilter(event.target.value)}
  >
    <option value="all">Wszystkie statusy</option>
    {STATUS_OPTIONS.map((option) => (
      <option key={option.value} value={option.value}>
        {option.label}
      </option>
    ))}
  </select>

<label htmlFor="lead-priority-filter">Filtruj według priorytetu</label>
<select
  id="lead-priority-filter"
  value={priorityFilter}
  onChange={(event) => setPriorityFilter(event.target.value)}
>
  <option value="all">Wszystkie priorytety</option>
  <option value="high">Wysoki</option>
  <option value="normal">Normalny</option>
</select>

<label htmlFor="lead-category-filter">Filtruj według kategorii</label>
<select
  id="lead-category-filter"
  value={categoryFilter}
  onChange={(event) => setCategoryFilter(event.target.value)}
>
  <option value="all">Wszystkie kategorie</option>
  {[...new Set(leads.map((lead) => lead.category).filter(Boolean))]
    .sort()
    .map((category) => (
      <option key={category} value={category}>
        {category}
      </option>
    ))}
</select>

<button
  className="button button-login"
  type="button"
  onClick={clearFilters}
>
  Wyczyść filtry
</button>

<button
  className="button button-login"
  type="button"
  onClick={exportToCSV}
  disabled={filteredLeads.length === 0}
>
  Eksportuj do CSV
</button>
</div>

<p>
  Liczba znalezionych leadów: {filteredLeads.length}
</p>

          {leads.length === 0 && !message && !error && (
            <p>Nie ma jeszcze żadnych leadów.</p>
          )}

          {leads.length > 0 && (
            <div className="dashboard-table-wrapper">
              <table className="dashboard-table">
                <thead>
                  <tr>
                    <th>Klient</th>
                    <th>E-mail</th>
                    <th>Kategoria</th>
                    <th>Priorytet</th>
                    <th>Status</th>
                    <th>Szczegóły</th>
                    <th>Notatki</th>
                  </tr>
                </thead>

                <tbody>
                  {filteredLeads.map((lead) => (
                    <>
                      <tr key={lead.id}>
                        <td>{lead.name || '—'}</td>
                        <td>{lead.email || '—'}</td>
                        <td>{lead.category || '—'}</td>
                        <td>{lead.priority || '—'}</td>
                        <td>
                          <select
                            aria-label={`Status leada: ${lead.name}`}
                            value={lead.status || 'new'}
                            disabled={updatingLeadId === lead.id}
                            onChange={(event) =>
                              handleStatusChange(lead.id, event.target.value)
                            }
                          >
                            {STATUS_OPTIONS.map((option) => (
                              <option key={option.value} value={option.value}>
                                {option.label}
                              </option>
                            ))}
                          </select>
                          <span className="sr-only">
                            Aktualny status: {getStatusLabel(lead.status)}
                          </span>
                          {updatingLeadId === lead.id && (
                            <span role="status"> Zapisywanie...</span>
                          )}
                        </td>
                        <td>
                          <button
                            className="button button-login"
                            type="button"
                            onClick={() => handleToggleDetails(lead.id)}
                          >
                            {expandedDetailsLeadId === lead.id
                              ? 'Ukryj szczegóły'
                              : 'Szczegóły'}
                          </button>
                        </td>
                        <td>
                          <button
                            className="button button-login"
                            type="button"
                            onClick={() => handleToggleNotes(lead.id)}
                          >
                            {expandedLeadId === lead.id
                              ? 'Ukryj notatki'
                              : 'Pokaż notatki'}
                          </button>

                          {localStorage.getItem('role') === 'user' && (
                            <button
                              className="button button-login"
                              type="button"
                              onClick={() => handleRequestDeletion(lead.id)}
                            >
                              Zgłoś usunięcie
                            </button>
                          )}
                        </td>
                      </tr>

                      {expandedDetailsLeadId === lead.id && (
                        <tr key={`details-${lead.id}`}>
                          <td colSpan="7">
                            <section className="lead-details-panel">
                              <h3>Szczegóły klienta: {lead.name}</h3>

                              {detailsLoadingLeadId === lead.id && (
                                <p role="status">Ładowanie szczegółów...</p>
                              )}

                              {leadDetails[lead.id] && (
                                <>
                                  <div className="lead-details-grid">
                                    <p><strong>Klient:</strong> {leadDetails[lead.id].name}</p>
                                    <p><strong>E-mail:</strong> {leadDetails[lead.id].email}</p>
                                    <p><strong>Data dodania:</strong>{' '}
                                      {leadDetails[lead.id].created_at
                                        ? new Date(leadDetails[lead.id].created_at).toLocaleString('pl-PL')
                                        : 'Brak danych'}
                                    </p>
                                    <p><strong>Kategoria:</strong> {leadDetails[lead.id].category}</p>
                                    <p><strong>Priorytet:</strong>{' '}
                                      {leadDetails[lead.id].priority === 'high'
                                        ? 'Wysoki'
                                        : 'Normalny'}
                                    </p>
                                    <p><strong>Wynik klasyfikacji:</strong> {leadDetails[lead.id].score} pkt</p>
                                    <p><strong>Poziom leada:</strong>{' '}
                                      {{
                                        low: 'Niski',
                                        medium: '?redni',
                                        high: 'Wysoki',
                                      }[leadDetails[lead.id].lead_level] || 'Nieokre?lony'}
                                    </p>
                                    <p><strong>Status:</strong> {getStatusLabel(leadDetails[lead.id].status)}</p>
                                  </div>

                                  <h4>Treść zapytania</h4>
                                  <p className="lead-details-message">
                                    {leadDetails[lead.id].message?.replace(/&#xA;/gi, '\n')}
                                  </p>
                                </>
                              )}

                              <h4>Historia aktywności</h4>

                              {leadHistory[lead.id]?.length === 0 && (
                                <p>Brak zapisanej historii aktywności.</p>
                              )}

                              {leadHistory[lead.id]?.map((item) => (
                                <article key={item.id} className="lead-history-item">
                                  <strong>{item.details || item.action}</strong>
                                  <small className="lead-history-date">
                                    {item.created_at
                                      ? new Date(item.created_at).toLocaleString('pl-PL')
                                      : ''}
                                  </small>
                                </article>
                              ))}
                            </section>
                          </td>
                        </tr>
                      )}

                      {expandedLeadId === lead.id && (
                        <tr key={`notes-${lead.id}`}>
                          <td colSpan="7">
                            <section aria-label={`Notatki klienta ${lead.name}`}>
                              <h3>Notatki: {lead.name}</h3>

                              {notesLoadingLeadId === lead.id && (
                                <p role="status">Ładowanie notatek...</p>
                              )}

                              {notes[lead.id] && notes[lead.id].length === 0 && (
                                <p>Ten klient nie ma jeszcze notatek.</p>
                              )}

                              {notes[lead.id]?.map((note) => (
                                <article key={note.id}>
                                  <p>{note.content}</p>
                                  <small>
                                    {note.created_at
                                      ? new Date(note.created_at).toLocaleString('pl-PL')
                                      : ''}
                                  </small>
                                </article>
                              ))}

                              <label htmlFor={`note-${lead.id}`}>
                                Dodaj notatkę
                              </label>
                              <textarea
                                id={`note-${lead.id}`}
                                rows="3"
                                value={noteDrafts[lead.id] || ''}
                                onChange={(event) =>
                                  setNoteDrafts((currentDrafts) => ({
                                    ...currentDrafts,
                                    [lead.id]: event.target.value,
                                  }))
                                }
                                placeholder="Wpisz treść notatki..."
                              />

                              <button
                                className="button button-login"
                                type="button"
                                disabled={savingNoteLeadId === lead.id}
                                onClick={() => handleAddNote(lead.id)}
                              >
                                {savingNoteLeadId === lead.id
                                  ? 'Zapisywanie...'
                                  : 'Zapisz notatkę'}
                              </button>
                            </section>
                          </td>
                        </tr>
                      )}
                    </>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </section>
    </main>
  )
}

export default Dashboard
