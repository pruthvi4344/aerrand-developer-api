import { useState } from 'react';
import { getWallet } from '../dashboardApi';
import { EmptyState, ErrorBox, Modal, PageHeader, Skeleton, clock, money, useLoad } from '../ui';

const TYPE: Record<string, string> = {
  topup: 'Top-up',
  aerrand_charge: 'Delivery charge',
  aerrand_refund: 'Cancellation refund',
};

export default function WalletPage() {
  const { data: wallet, loading, error, reload } = useLoad(getWallet);
  const [topUp, setTopUp] = useState(false);
  const [amount, setAmount] = useState('100');

  return (
    <>
      <PageHeader
        title="Wallet"
        description="Live API bookings are paid from this balance the moment you book. Test bookings never touch it."
        action={
          <button type="button" className="db-btn db-btn--primary" onClick={() => setTopUp(true)}>
            Top up
          </button>
        }
      />

      {loading && !wallet && <Skeleton rows={3} />}
      {error && <ErrorBox message={error} onRetry={reload} />}

      {wallet && (
        <>
          <section className="db-wallet">
            <div>
              <span>Available balance</span>
              <strong>{money(wallet.balance)}</strong>
              <small>{wallet.currency}</small>
            </div>
            <img src={`${import.meta.env.BASE_URL}media/3d/money.webp`} alt="" width={96} height={96} />
          </section>

          <section className="db-card">
            <div className="db-card-head">
              <h2>Transactions</h2>
            </div>
            {wallet.transactions.length === 0 ? (
              <EmptyState image="receipt" title="No transactions yet" />
            ) : (
              <div className="db-table-wrap">
                <table className="db-table db-table--compact">
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Type</th>
                      <th>Reference</th>
                      <th className="db-num">Amount</th>
                    </tr>
                  </thead>
                  <tbody>
                    {wallet.transactions.map((t) => (
                      <tr key={t.id}>
                        <td data-label="Date">{clock(t.at)}</td>
                        <td data-label="Type">{TYPE[t.type]}</td>
                        <td data-label="Reference">
                          <code>{t.reference}</code>
                        </td>
                        <td data-label="Amount" className={`db-num ${t.amount > 0 ? 'db-pos' : ''}`}>
                          {t.amount > 0 ? '+' : ''}
                          {money(t.amount)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}

      {topUp && (
        <Modal
          title="Top up your wallet"
          onClose={() => setTopUp(false)}
          footer={
            <>
              <button type="button" className="db-btn db-btn--ghost" onClick={() => setTopUp(false)}>
                Cancel
              </button>
              <button type="button" className="db-btn db-btn--primary" onClick={() => setTopUp(false)}>
                Continue to payment
              </button>
            </>
          }
        >
          <div className="db-form">
            <div className="db-amounts" role="radiogroup" aria-label="Amount">
              {['50', '100', '250', '500'].map((a) => (
                <button key={a} type="button" role="radio" aria-checked={amount === a} className={amount === a ? 'is-on' : ''} onClick={() => setAmount(a)}>
                  ${a}
                </button>
              ))}
            </div>
            <p className="db-muted">You’ll pay securely with Stripe. The money shows up in your balance as soon as the payment goes through.</p>
          </div>
        </Modal>
      )}
    </>
  );
}
