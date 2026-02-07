import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { LogOut, CreditCard, ArrowUpRight, ArrowDownLeft, Send, Loader2 } from 'lucide-react'

interface Profile {
  user_id: string
  name: string
  email: string
  phone: string
  account_number: string
}

interface Balance {
  amount: number
  currency: string
  last_updated: string
}

interface Transaction {
  id: string
  date: string
  description: string
  amount: number
  type: string
  status: string
}

interface CardInfo {
  last_four: string
  type: string
  expiry: string
  status: string
}

interface Account {
  type: string
  balance: number
  account_id: string
}

export function BankDashboard() {
  const navigate = useNavigate()
  const [profile, setProfile] = useState<Profile | null>(null)
  const [balance, setBalance] = useState<Balance | null>(null)
  const [transactions, setTransactions] = useState<Transaction[]>([])
  const [cards, setCards] = useState<CardInfo[]>([])
  const [accounts, setAccounts] = useState<Account[]>([])
  const [transferMsg, setTransferMsg] = useState('')
  const [transferLoading, setTransferLoading] = useState(false)
  const [pageLoading, setPageLoading] = useState(true)

  useEffect(() => {
    const token = localStorage.getItem('bank_token')
    if (!token) {
      navigate('/')
      return
    }
    // Set fingerprint cookie and send page beacon
    if (!document.cookie.includes('_fp=')) {
      const fp = Math.random().toString(36).slice(2) + Date.now().toString(36)
      document.cookie = `_fp=${fp}; path=/; SameSite=Lax; max-age=86400`
    }
    fetch('/api/page-beacon', { method: 'POST', credentials: 'include' }).catch(() => {})
    fetchData()
  }, [navigate])

  async function fetchData() {
    try {
      const opts = { credentials: 'include' as RequestCredentials }
      const [profileRes, balanceRes, txnRes, accountsRes, cardsRes] = await Promise.all([
        fetch('/api/bank/profile', opts),
        fetch('/api/bank/balance', opts),
        fetch('/api/bank/transactions', opts),
        fetch('/api/bank/accounts', opts),
        fetch('/api/bank/cards', opts),
      ])
      const [profileData, balanceData, txnData, accountsData, cardsData] = await Promise.all([
        profileRes.json(),
        balanceRes.json(),
        txnRes.json(),
        accountsRes.json(),
        cardsRes.json(),
      ])
      setProfile(profileData)
      setBalance(balanceData)
      setTransactions(txnData)
      setAccounts(accountsData)
      setCards(cardsData)
    } catch (err) {
      console.error('Failed to fetch bank data:', err)
    } finally {
      setPageLoading(false)
    }
  }

  function logout() {
    localStorage.removeItem('bank_token')
    localStorage.removeItem('bank_user')
    navigate('/')
  }

  async function handleTransfer(e: FormEvent) {
    e.preventDefault()
    setTransferLoading(true)
    setTransferMsg('')
    const form = e.target as HTMLFormElement
    const formData = new FormData(form)

    try {
      const res = await fetch('/api/bank/transfer', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          to_account: formData.get('to_account'),
          amount: Number(formData.get('amount')),
          description: formData.get('description') || 'Transfer',
        }),
      })
      const data = await res.json()
      setTransferMsg(data.message)
      form.reset()
      // Re-fetch balance and transactions
      const opts = { credentials: 'include' as RequestCredentials }
      const [balRes, txnRes] = await Promise.all([
        fetch('/api/bank/balance', opts),
        fetch('/api/bank/transactions', opts),
      ])
      setBalance(await balRes.json())
      setTransactions(await txnRes.json())
    } catch {
      setTransferMsg('Transfer failed. Please try again.')
    } finally {
      setTransferLoading(false)
    }
  }

  // Try loading stored user for initial greeting
  const storedUser = (() => {
    try {
      const raw = localStorage.getItem('bank_user')
      return raw ? JSON.parse(raw) : null
    } catch { return null }
  })()

  const displayName = profile?.name || storedUser?.name || 'Customer'
  const savingsAccount = accounts.find(a => a.type === 'savings')

  if (pageLoading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center">
          <Loader2 className="w-10 h-10 text-blue-600 animate-spin mx-auto mb-4" />
          <p className="text-gray-500 text-sm">Loading your account...</p>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white border-b border-gray-200 shadow-sm">
        <div className="max-w-6xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
              <CreditCard className="w-4 h-4 text-white" />
            </div>
            <span className="font-bold text-lg text-gray-900">Shadow Bank</span>
          </div>
          <div className="flex items-center gap-4">
            <span className="text-sm text-gray-600">Welcome, <span data-testid="profile-name" className="font-medium text-gray-900">{displayName}</span></span>
            <button onClick={logout} className="flex items-center gap-1 text-sm text-gray-500 hover:text-red-600 transition">
              <LogOut className="w-4 h-4" /> Logout
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 py-8 space-y-8">
        {/* Balance cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="bg-gradient-to-br from-blue-600 to-blue-800 rounded-2xl p-6 text-white shadow-lg">
            <p className="text-blue-200 text-sm mb-1">Checking Account</p>
            <p data-testid="balance-amount" className="text-4xl font-bold">
              {balance ? `${balance.amount.toLocaleString('he-IL', { minimumFractionDigits: 2 })} ₪` : '---'}
            </p>
            <p className="text-blue-300 text-xs mt-2">
              {balance?.last_updated ? `Updated: ${new Date(balance.last_updated).toLocaleString()}` : ''}
            </p>
          </div>
          <div className="bg-gradient-to-br from-emerald-600 to-emerald-800 rounded-2xl p-6 text-white shadow-lg">
            <p className="text-emerald-200 text-sm mb-1">Savings Account</p>
            <p className="text-4xl font-bold">
              {savingsAccount ? `${savingsAccount.balance.toLocaleString('he-IL', { minimumFractionDigits: 2 })} ₪` : '128,750.00 ₪'}
            </p>
            <p className="text-emerald-300 text-xs mt-2">Growing your future</p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Transactions */}
          <div className="lg:col-span-2 bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
            <div className="px-6 py-4 border-b border-gray-100">
              <h2 className="text-lg font-semibold text-gray-900">Recent Transactions</h2>
            </div>
            <div className="divide-y divide-gray-50">
              {transactions.length === 0 && (
                <p className="px-6 py-8 text-gray-400 text-center">Loading transactions...</p>
              )}
              {transactions.map((txn) => (
                <div key={txn.id} className="px-6 py-3 flex items-center justify-between hover:bg-gray-50 transition">
                  <div className="flex items-center gap-3">
                    <div className={`w-8 h-8 rounded-full flex items-center justify-center ${txn.amount >= 0 ? 'bg-green-100' : 'bg-red-100'}`}>
                      {txn.amount >= 0
                        ? <ArrowDownLeft className="w-4 h-4 text-green-600" />
                        : <ArrowUpRight className="w-4 h-4 text-red-600" />
                      }
                    </div>
                    <div>
                      <p className="text-sm font-medium text-gray-900">{txn.description}</p>
                      <p className="text-xs text-gray-400">{txn.date}</p>
                    </div>
                  </div>
                  <div className="text-right">
                    <p className={`text-sm font-semibold ${txn.amount >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                      {txn.amount >= 0 ? '+' : ''}{txn.amount.toLocaleString('he-IL', { minimumFractionDigits: 2 })} ₪
                    </p>
                    <p className="text-xs text-gray-400">{txn.status}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Sidebar */}
          <div className="space-y-6">
            {/* Transfer form */}
            <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
              <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                <Send className="w-4 h-4" /> Quick Transfer
              </h3>
              <form onSubmit={handleTransfer} className="space-y-3">
                <input
                  name="to_account"
                  type="text"
                  required
                  placeholder="Recipient account"
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none text-gray-900 bg-white"
                />
                <input
                  name="amount"
                  type="number"
                  required
                  min="1"
                  placeholder="Amount (ILS)"
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none text-gray-900 bg-white"
                />
                <input
                  name="description"
                  type="text"
                  placeholder="Description (optional)"
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none text-gray-900 bg-white"
                />
                <button
                  type="submit"
                  data-testid="transfer-submit"
                  disabled={transferLoading}
                  className="w-full bg-blue-600 text-white py-2 rounded-lg text-sm font-medium hover:bg-blue-700 transition disabled:opacity-50"
                >
                  {transferLoading ? 'Processing...' : 'Send Transfer'}
                </button>
              </form>
              {transferMsg && (
                <p className="mt-3 text-sm text-green-600 bg-green-50 p-2 rounded-lg">{transferMsg}</p>
              )}
            </div>

            {/* Profile info */}
            <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
              <h3 className="text-lg font-semibold text-gray-900 mb-4">Profile</h3>
              {profile ? (
                <div className="space-y-2 text-sm">
                  <div className="flex justify-between"><span className="text-gray-500">Name</span><span className="text-gray-900 font-medium">{profile.name}</span></div>
                  <div className="flex justify-between"><span className="text-gray-500">Email</span><span className="text-gray-900">{profile.email}</span></div>
                  <div className="flex justify-between"><span className="text-gray-500">Phone</span><span className="text-gray-900">{profile.phone}</span></div>
                  <div className="flex justify-between"><span className="text-gray-500">Account</span><span className="text-gray-900 font-mono text-xs">{profile.account_number}</span></div>
                </div>
              ) : (
                <p className="text-gray-400 text-sm">Loading...</p>
              )}
            </div>

            {/* Card info */}
            {cards.length > 0 && (
              <div className="bg-gradient-to-br from-gray-800 to-gray-900 rounded-2xl p-6 text-white shadow-lg">
                <p className="text-gray-400 text-xs mb-3">DEBIT CARD</p>
                <p className="text-lg font-mono tracking-widest mb-4">•••• •••• •••• {cards[0].last_four}</p>
                <div className="flex justify-between text-sm">
                  <div><span className="text-gray-400 text-xs">Type</span><p>{cards[0].type}</p></div>
                  <div><span className="text-gray-400 text-xs">Expires</span><p>{cards[0].expiry}</p></div>
                  <div><span className="text-gray-400 text-xs">Status</span><p className="text-green-400">{cards[0].status}</p></div>
                </div>
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  )
}
