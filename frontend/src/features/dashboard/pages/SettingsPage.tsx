import { useDashboard } from '../DashboardLayout';
import { Chip, PageHeader } from '../ui';

export default function SettingsPage() {
  const { user, approved } = useDashboard();
  return (
    <>
      <PageHeader title="Settings" description="Your account and business details." />

      <div className="db-settings">
        <section className="db-card">
          <div className="db-card-head">
            <h2>Business</h2>
          </div>
          <dl className="db-dl">
            <div>
              <dt>Business name</dt>
              <dd>{user.business}</dd>
            </div>
            <div>
              <dt>Approval</dt>
              <dd>
                <Chip tone={approved ? 'good' : 'warn'}>{approved ? 'Approved' : 'Pending approval'}</Chip>
              </dd>
            </div>
            <div>
              <dt>API access</dt>
              <dd>{approved ? 'On' : 'Turns on after approval'}</dd>
            </div>
          </dl>
        </section>

        <section className="db-card">
          <div className="db-card-head">
            <h2>Your account</h2>
          </div>
          <dl className="db-dl">
            <div>
              <dt>Name</dt>
              <dd>{user.name}</dd>
            </div>
            <div>
              <dt>Email</dt>
              <dd>{user.email}</dd>
            </div>
            <div>
              <dt>Role</dt>
              <dd>Owner, can create and revoke API keys</dd>
            </div>
          </dl>
        </section>

        <section className="db-card db-danger-zone">
          <div className="db-card-head">
            <h2>Emergency</h2>
          </div>
          <p className="db-muted">
            Think a key leaked? Revoke it on the API keys page. It stops working immediately, and you can create a new one right after.
          </p>
        </section>
      </div>
    </>
  );
}
