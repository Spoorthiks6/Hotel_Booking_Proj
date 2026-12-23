import { useCallback, useEffect, useMemo, useState } from 'react';
import api from '../api/axios';
import { useAuth } from '../context/AuthContext';

const emptyForm = { name: '', email: '', password: '', hotelIds: [] };

function errorMessage(error) {
  return error.response?.data?.detail || error.response?.data?.message || 'The access change failed.';
}

export default function StaffAccess() {
  const { user } = useAuth();
  const [accounts, setAccounts] = useState([]);
  const [hotels, setHotels] = useState([]);
  const [audit, setAudit] = useState([]);
  const [form, setForm] = useState(emptyForm);
  const [hotelSelections, setHotelSelections] = useState({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const isHeadAdmin = user?.role === 'head_admin';

  const accountById = useMemo(
    () => new Map(accounts.map((account) => [account.id, account])),
    [accounts],
  );

  const refresh = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [accountResponse, hotelResponse, auditResponse] = await Promise.all([
        api.get('/access/staff'),
        api.get('/users/hotels'),
        api.get('/access/audit'),
      ]);
      setAccounts(accountResponse.data);
      setHotels(hotelResponse.data);
      setAudit(auditResponse.data);
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  async function runChange(action) {
    setSaving(true);
    setError('');
    try {
      await action();
      await refresh();
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setSaving(false);
    }
  }

  async function createStaff(event) {
    event.preventDefault();
    await runChange(async () => {
      await api.post('/access/staff', form);
      setForm(emptyForm);
    });
  }

  async function createAdmin(event) {
    event.preventDefault();
    await runChange(async () => {
      await api.post('/access/admins', {
        name: form.name,
        email: form.email,
        password: form.password,
      });
      setForm(emptyForm);
    });
  }

  function updateField(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function setSelectedHotels(event) {
    const hotelIds = Array.from(event.target.selectedOptions, (option) => option.value);
    updateField('hotelIds', hotelIds);
  }

  return (
    <div className="dashboard-page staff-access-page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">Administration</span>
          <h2>Staff Access</h2>
          <p className="muted">Create accounts, assign hotel access, and review access changes.</p>
        </div>
        <button className="btn secondary" type="button" onClick={refresh} disabled={loading}>
          Refresh
        </button>
      </div>

      {error && <p className="error" role="alert">{error}</p>}

      <section className="access-summary" aria-label="Staff account counts">
        <article><span>Total listed</span><strong>{accounts.length}</strong></article>
        <article><span>Active</span><strong>{accounts.filter((account) => account.isActive).length}</strong></article>
        <article><span>Inactive</span><strong>{accounts.filter((account) => !account.isActive).length}</strong></article>
      </section>

      <section className="staff-section-card">
        <h3>Create staff account</h3>
        <p className="muted">Staff sign in with these credentials and can manage only their assigned hotels.</p>
        <form className="staff-form-grid access-create-form" onSubmit={createStaff}>
          <label>Name<input value={form.name} onChange={(event) => updateField('name', event.target.value)} required /></label>
          <label>Email<input type="email" value={form.email} onChange={(event) => updateField('email', event.target.value)} required /></label>
          <label>Password<input type="password" minLength="6" value={form.password} onChange={(event) => updateField('password', event.target.value)} required /></label>
          <label className="full-width">Assign hotels now
            <select multiple value={form.hotelIds} onChange={setSelectedHotels}>
              {hotels.map((hotel) => (
                <option key={hotel._id} value={hotel._id}>
                  {hotel.name}{hotel.location?.city ? ` — ${hotel.location.city}` : ''}
                </option>
              ))}
            </select>
            <small>Use Ctrl/Cmd to select more than one hotel. Assignments can also be changed below.</small>
          </label>
          <div className="full-width">
            <button className="btn" type="submit" disabled={saving}>{saving ? 'Saving…' : 'Create staff'}</button>
          </div>
        </form>
      </section>

      {isHeadAdmin && (
        <section className="staff-section-card">
          <h3>Create administrator</h3>
          <p className="muted">Only a head admin can create an admin account.</p>
          <form className="staff-form-grid access-create-form" onSubmit={createAdmin}>
            <label>Name<input value={form.name} onChange={(event) => updateField('name', event.target.value)} required /></label>
            <label>Email<input type="email" value={form.email} onChange={(event) => updateField('email', event.target.value)} required /></label>
            <label>Password<input type="password" minLength="6" value={form.password} onChange={(event) => updateField('password', event.target.value)} required /></label>
            <div className="full-width">
              <button className="btn" type="submit" disabled={saving}>{saving ? 'Saving…' : 'Create admin'}</button>
            </div>
          </form>
        </section>
      )}

      <section className="staff-section-card">
        <div className="access-section-heading">
          <h3>Accounts and hotel assignments</h3>
          <span className="muted">{isHeadAdmin ? 'Staff and administrators' : 'Staff only'}</span>
        </div>
        {loading ? <p className="muted">Loading access records…</p> : accounts.length === 0 ? (
          <p className="muted">No staff accounts yet.</p>
        ) : (
          <div className="access-account-list">
            {accounts.map((account) => {
              const assignedIds = new Set(account.hotels.map((hotel) => hotel.id));
              const availableHotels = hotels.filter((hotel) => !assignedIds.has(hotel._id));
              const selectedHotel = hotelSelections[account.id] || '';
              return (
                <article className="access-account" key={account.id}>
                  <div className="access-account-header">
                    <div>
                      <h4>{account.name}</h4>
                      <p className="muted">{account.email}</p>
                    </div>
                    <div className="access-account-badges">
                      <span className={`access-role role-${account.role}`}>{account.role.replace('_', ' ')}</span>
                      <span className={account.isActive ? 'access-active' : 'access-inactive'}>
                        {account.isActive ? 'Active' : 'Inactive'}
                      </span>
                    </div>
                  </div>

                  {isHeadAdmin && account.id !== user?.id && (
                    <label className="access-inline-field">Role
                      <select
                        value={account.role}
                        disabled={saving}
                        onChange={(event) => runChange(
                          () => api.patch(`/access/users/${account.id}/role`, { role: event.target.value }),
                        )}
                      >
                        <option value="customer">Customer</option>
                        <option value="staff">Staff</option>
                        <option value="admin">Admin</option>
                        <option value="head_admin">Head admin</option>
                      </select>
                    </label>
                  )}

                  {account.role === 'staff' && (
                    <>
                      <div className="access-hotels">
                        <strong>Assigned hotels</strong>
                        {account.allHotelsAccess && <span className="access-active">All hotels</span>}
                        {!account.allHotelsAccess && account.hotels.length === 0 && <span className="muted">No hotels assigned</span>}
                        {!account.allHotelsAccess && account.hotels.map((hotel) => (
                          <span className="access-hotel-chip" key={hotel.id}>
                            {hotel.name}{hotel.city ? ` · ${hotel.city}` : ''}
                            <button
                              type="button"
                              aria-label={`Remove ${hotel.name} assignment from ${account.name}`}
                              disabled={saving}
                              onClick={() => runChange(
                                () => api.delete(`/access/staff/${account.id}/hotels/${hotel.id}`),
                              )}
                            >×</button>
                          </span>
                        ))}
                      </div>
                      {!account.allHotelsAccess && account.isActive && availableHotels.length > 0 && (
                        <div className="access-assignment-controls">
                          <select
                            aria-label={`Hotel to assign to ${account.name}`}
                            value={selectedHotel}
                            onChange={(event) => setHotelSelections((current) => ({
                              ...current,
                              [account.id]: event.target.value,
                            }))}
                          >
                            <option value="">Select a hotel</option>
                            {availableHotels.map((hotel) => (
                              <option key={hotel._id} value={hotel._id}>
                                {hotel.name}{hotel.location?.city ? ` — ${hotel.location.city}` : ''}
                              </option>
                            ))}
                          </select>
                          <button
                            className="btn small"
                            type="button"
                            disabled={!selectedHotel || saving}
                            onClick={() => runChange(
                              () => api.put(`/access/staff/${account.id}/hotels/${selectedHotel}`),
                            )}
                          >Assign hotel</button>
                        </div>
                      )}
                      {isHeadAdmin && account.isActive && (
                        <label className="access-checkbox">
                          <input
                            type="checkbox"
                            checked={account.allHotelsAccess}
                            disabled={saving}
                            onChange={(event) => runChange(
                              () => api.patch(`/access/users/${account.id}/all-hotels`, { enabled: event.target.checked }),
                            )}
                          />
                          Grant access to all hotels
                        </label>
                      )}
                    </>
                  )}

                  {account.isActive && (
                    <button
                      className="btn small danger"
                      type="button"
                      disabled={saving}
                      onClick={() => {
                        if (window.confirm(`Deactivate ${account.name}? They will lose access immediately.`)) {
                          runChange(() => api.post(`/access/users/${account.id}/deactivate`));
                        }
                      }}
                    >Deactivate</button>
                  )}
                </article>
              );
            })}
          </div>
        )}
      </section>

      <section className="staff-section-card">
        <h3>Recent access audit</h3>
        {audit.length === 0 ? <p className="muted">No access changes recorded.</p> : (
          <div className="access-audit-list">
            {audit.map((entry) => {
              const actor = accountById.get(entry.actorUserId);
              const subject = accountById.get(entry.subjectUserId);
              return (
                <article className="access-audit-entry" key={entry._id}>
                  <div>
                    <strong>{entry.action.replaceAll('_', ' ')}</strong>
                    <p className="muted">
                      {actor?.name || 'System bootstrap'} → {subject?.name || 'Account'}
                    </p>
                    <code>{JSON.stringify(entry.changes)}</code>
                  </div>
                  <time>{new Date(entry.createdAt).toLocaleString()}</time>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
