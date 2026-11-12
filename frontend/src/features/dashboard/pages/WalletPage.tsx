import { useState } from 'react';
import { downloadStatement, getWallet, startTopUp } from '../dashboardApi';
import StatementModal from '../StatementModal';
import { useDashboard } from '../DashboardLayout';
import { Environment, WalletTransaction } from '../types';
import { Chip, EmptyState, ErrorBox, Modal, PageHeader, Skeleton, clock, money, useLoad } from '../ui';

const TYPE: Record<WalletTransaction['type'], { label: string; tone: 'good' | 'brand' | 'warn' | 'neutral' }> = {
  topup: { label: 'Top-up', tone: 'good' },
  charge: { label: 'Delivery charge', tone: 'brand' },
  refund: { label: 'Refund', tone: 'good' },
  adjustment: { label: 'Adjusted by Aerrand', tone: 'warn' },
};
// Any type this page doesn't know yet still shows, instead of breaking the page.
const typeOf = (type: string) => TYPE[type as WalletTransaction['type']] ?? { label: type, tone: 'neutral' as const };

const AMOUNTS = [25, 50, 100, 250];

// The prepaid wallet. Bookings made with an API key are paid from here the moment they're made,
// and cancelled deliveries are refunded here. Fake money for now: top-ups use a test payment page.
export default function WalletPage() {
  const { showTest } = useDashboard();
  const { data: wallet, loading, error, reload } = useLoad(() => getWallet(showTest), [showTest]);
  const [topUp, setTopUp] = useState(false);
  const [environment, setEnvironment] = useState<Environment>(showTest ? 'test' : 'live');
  const [amount, setAmount] = useState(50);
  const [busy, setBusy] = useState(false);
  const [topUpError, setTopUpError] = useState('');
  const [statement, setStatement] = useState(false);

  async function continueToPayment() {
    setBusy(true);
    setTopUpError('');
    try {
      const { checkoutUrl } = await startTopUp(amount, environment);
      window.location.assign(checkoutUrl); // the test payment page links back here when it's done
    } catch (e) {
      setTopUpError(e instanceof Error ? e.message : 'Could not start the top-up.');
      setBusy(false);
    }
  }

  // Warn only about wallets the business actually uses (one with transactions), not an untouched live wallet.
  const used = new Set(wallet?.transactions.map((t) => (t.testMode ? 'test' : 'live')));
  const low = wallet
    ? (['live', 'test'] as const).filter((env) => used.has(env) && (env === 'live' || showTest) && wallet[env].balance < wallet.lowBalance)
    : [];

  return (
    <>
      <PageHeader
        title="Wallet"
        description="Deliveries booked with your API keys are paid from this balance the moment you book. Cancelled deliveries are refunded here. Test keys use the test balance."
        action={
          <>
            <button type="button" className="db-btn db-btn--ghost" onClick={() => setStatement(true)}>
              Statement
            </button>
            <button
              type="button"
              className="db-btn db-btn--primary"
              onClick={() => {
                setEnvironment(showTest ? 'test' : 'live');
                setTopUp(true);
              }}
            >
              Top up
            </button>
          </>
        }
      />

      {loading && !wallet && <Skeleton rows={3} />}
      {error && <ErrorBox message={error} onRetry={reload} />}

      {wallet && (
        <>
          <div className="db-wallets">
            <section className="db-wallet">
              <div>
                <span>Live balance</span>
                <strong>{money(wallet.live.balance)}</strong>
                <small>{wallet.currency} · used by aer_live_ keys</small>
              </div>
              <img src={`${import.meta.env.BASE_URL}media/3d/money.webp`} alt="" width={88} height={88} />
            </section>
            {showTest && (
              <section className="db-wallet db-wallet--test">
                <div>
                  <span>Test balance</span>
                  <strong>{money(wallet.test.balance)}</strong>
                  <small>{wallet.currency} · used by aer_test_ keys</small>
                </div>
              </section>
            )}
          </div>

          {low.length > 0 && (
            <p className="db-callout db-callout--warn">
              Your {low.join(' and ')} balance is below {money(wallet.lowBalance)}. When the balance doesn’t cover a delivery, booking it
              fails with <code>402 insufficient_funds</code>. Top up to keep deliveries going.
            </p>
          )}

          <section className="db-card">
            <div className="db-card-head">
              <h2>Transactions</h2>
            </div>
            {wallet.transactions.length === 0 ? (
              <EmptyState image="receipt" title="No transactions yet">
                Top up, then book a delivery with an API key. The charge shows up here.
              </EmptyState>
            ) : (
              <div className="db-table-wrap">
                <table className="db-table db-table--compact">
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Type</th>
                      <th>Details</th>
                      <th className="db-num">Amount</th>
                      <th className="db-num">Balance after</th>
                    </tr>
                  </thead>
                  <tbody>
                    {wallet.transactions.map((t) => (
                      <tr key={t.id}>
                        <td data-label="Date">{clock(t.at)}</td>
                        <td data-label="Type">
                          <span className="db-badges">
                            <Chip tone={typeOf(t.type).tone}>{typeOf(t.type).label}</Chip>
                            {t.testMode && <Chip tone="test">Test</Chip>}
                          </span>
                        </td>
                        <td data-label="Details">
                          {t.reference ?? <span className="db-muted">—</span>}
                          <small className="db-sub">{t.description}</small>
                        </td>
                        <td data-label="Amount" className={`db-num ${t.amount > 0 ? 'db-pos' : ''}`}>
                          {t.amount > 0 ? '+' : ''}
                          {money(t.amount)}
                        </td>
                        <td data-label="Balance after" className="db-num">
                          {money(t.balanceAfter)}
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

      {statement && (
        <StatementModal
          defaultEnvironment={showTest ? 'test' : 'live'}
          onDownload={(env, option) => downloadStatement(env, option.period, option.start)}
          onClose={() => setStatement(false)}
        />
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
              <button type="button" className="db-btn db-btn--primary" disabled={busy} onClick={continueToPayment}>
                {busy ? 'Opening…' : `Continue to pay ${money(amount)}`}
              </button>
            </>
          }
        >
          <div className="db-form">
            <div className="db-tabs" role="radiogroup" aria-label="Which wallet">
              {(['live', 'test'] as const).map((env) => (
                <button key={env} type="button" role="radio" aria-checked={environment === env} onClick={() => setEnvironment(env)}>
                  {env === 'live' ? 'Live wallet' : 'Test wallet'}
                </button>
              ))}
            </div>
            <div className="db-amounts" role="radiogroup" aria-label="Amount">
              {AMOUNTS.map((a) => (
                <button key={a} type="button" role="radio" aria-checked={amount === a} className={amount === a ? 'is-on' : ''} onClick={() => setAmount(a)}>
                  ${a}
                </button>
              ))}
            </div>
            <p className="db-muted">
              You’ll pay on a test payment page. No real money is charged. The amount shows up in your {environment} balance as soon as you
              click Pay.
            </p>
            {topUpError && <p className="db-error">{topUpError}</p>}
          </div>
        </Modal>
      )}
    </>
  );
}
