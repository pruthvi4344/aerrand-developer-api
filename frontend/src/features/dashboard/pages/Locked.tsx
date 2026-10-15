import { Link } from 'react-router-dom';
import { EmptyState, PageHeader } from '../ui';

// Shown on developer pages until the business is approved (TRD FR-KEY-03, FR-UI-01).
export default function Locked({ feature }: { feature: string }) {
  return (
    <>
      <PageHeader title={feature} />
      <div className="db-card">
        <EmptyState
          image="locked"
          title={`${feature} unlock after approval`}
          action={
            <Link to="/dashboard/docs" className="db-btn db-btn--ghost">
              Read the docs meanwhile
            </Link>
          }
        >
          Aerrand reviews every business before it can book deliveries through the API. Once you’re approved, you can create test and live
          keys here.
        </EmptyState>
      </div>
    </>
  );
}
