/**
 * Demo data for the subject-centred workplace (PLAN-BOTS-REVIEW.md section 3). Nothing here comes from the engine:
 * the screens show the flow the review recommends, before the tables behind it are built.
 */
export type Basis = 'observed' | 'assumed' | 'stated'
export interface Fact { id: string; title: string; text: string; basis: Basis; scope: string; owner: string; review: string; usedBy: number; role: string; state?: 'disputed' | 'withdrawn' }
export interface Param { key: string; label: string; value: string; bounds: string; choices?: string[] }
export interface Variant { id: string; name: string; useCase: string; version: string; upgrade?: string; role: string; params: Param[]; schedule: string | null; last: string; state: 'ok' | 'wait' | 'bad'; stateText: string }
export interface Tile { title: string; big: string; small: string; foot: string; variant: string; flag?: string }
export interface Test { id: string; title: string; flow: string; expected: 'requirement' | 'decision' | 'observed'; ref: string; status: 'passed' | 'failed' | 'not run'; note?: string }
export interface Run { n: number; when: string; variant: string; by: string; result: string; tone: 'ok' | 'wait' | 'bad'; manifest: [string, string][] }
export interface IssueVersion { v: number; when: string; by: string; why: string; rule: string; effect: string }
export interface Issue {
  id: string; name: string; rule: string; rate: string; count: string; trend: number[]; since: string; state: 'watching' | 'alert' | 'fixed' | 'needs you'
  owner: string; schedule: string; limit: string; query: string; versions: IssueVersion[]; note?: string
}
export interface Subject {
  issues?: Issue[]
  id: string; kind: 'Site' | 'Dataset' | 'Process'; name: string; env: string; where: string; team: string
  summary: string; questions: number; tiles: Tile[]; variants: Variant[]; facts: Fact[]; tests: Test[]; runs: Run[]
}

const manifest = (v: string, params: string, facts: string): [string, string][] => [
  ['Use case', v], ['Parameters', params], ['Role definition', 'Data analyst · v7'], ['Model', 'bank-gateway/large · 2026-10'],
  ['Knowledge given', facts], ['Connection', 'support-prod (read only) · prod'], ['Started by', 'Monday schedule · owner bea'], ['Approved by', 'no change to a real system'],
]

const IVR_ISSUES: Issue[] = [
  { id: 'cents', name: 'Amount is missing the cents', rule: 'A reply states a dollar amount with no cents, and the account balance has cents.', rate: '1.8%', count: '412 of 22,940 this week',
    trend: [2, 2, 3, 2, 3, 9, 14, 18], since: 'first seen 12 Nov · jumped on 17 Nov with prompt v41', state: 'alert', owner: 'priya', schedule: 'Every day 07:00', limit: 'tell me above 0.5%',
    query: "SELECT date_trunc('day', created_at) AS day,\n       count(*) FILTER (WHERE reply ~ '\\$\\d+(?!\\.\\d{2})' AND balance_cents % 100 <> 0) AS hits,\n       count(*) AS total\nFROM ivr.responses\nWHERE intent = 'balance' AND language = 'en'\nGROUP BY 1 ORDER BY 1",
    versions: [
      { v: 3, when: '2 Dec', by: 'priya', why: 'Whole-dollar balances were being counted as errors.', rule: 'Only count when the balance really has cents.', effect: '−1,204 hits over 8 weeks · all 20 checked examples still correct' },
      { v: 2, when: '24 Nov', by: 'Data analyst, confirmed by priya', why: 'Spanish replies write amounts differently.', rule: 'English replies only; Spanish tracked as its own issue.', effect: '−310 hits · history recounted from 1 Oct' },
      { v: 1, when: '18 Nov', by: 'priya', why: 'First report, from one example call.', rule: 'A dollar amount with no cents.', effect: 'first count' },
    ] },
  { id: 'date', name: 'Due date read as a number', rule: 'A reply says a date as digits (“12 05”) instead of a spoken date.', rate: '0.3%', count: '71 of 22,940 this week', trend: [5, 4, 4, 3, 4, 3, 3, 3],
    since: 'first seen 2 Oct · steady', state: 'watching', owner: 'jon', schedule: 'Every Monday 09:00', limit: 'tell me above 1%', query: 'SELECT …', versions: [{ v: 1, when: '3 Oct', by: 'jon', why: 'First report.', rule: 'Two bare numbers where a due date is expected.', effect: 'first count' }] },
  { id: 'lang', name: 'Reply in the wrong language', rule: 'The caller chose Spanish and the reply is in English.', rate: '0.0%', count: '0 this week', trend: [9, 8, 9, 7, 1, 0, 0, 0],
    since: 'first seen 20 Sep · gone since prompt v39', state: 'fixed', owner: 'maya', schedule: 'Every Monday 09:00', limit: 'tell me if it comes back', query: 'SELECT …', versions: [{ v: 1, when: '21 Sep', by: 'maya', why: 'First report.', rule: 'Language chosen differs from language detected.', effect: 'first count' }] },
  { id: 'acct', name: 'Last four digits repeated twice', rule: 'The reply says the account ending twice in one sentence.', rate: '—', count: 'not counted since 4 Dec', trend: [3, 3, 4, 3, 3, 4, 0, 0],
    since: 'first seen 30 Oct', state: 'needs you', owner: 'jon', schedule: 'Every day 07:00', limit: 'tell me above 0.5%', query: 'SELECT …',
    note: 'The column “reply” was renamed to “reply_text” on 4 Dec. The query no longer runs. The Data analyst proposes v2 with the new name; it returns the same counts on the last 30 days of history.',
    versions: [{ v: 1, when: '31 Oct', by: 'jon', why: 'First report.', rule: 'The same four digits appear twice in one reply.', effect: 'first count' }] },
]

export const SUBJECTS: Subject[] = [
  {
    id: 'ivr', kind: 'Dataset', name: 'IVR responses', env: 'prod', where: 'ivr-prod · ivr.responses (read only)', team: 'Voice channel',
    summary: '4 tracked issues · 2 other checks · last run today 07:00', questions: 1, issues: IVR_ISSUES,
    tiles: [
      { title: 'Open issues', big: '3', small: 'of 4 tracked', foot: '1 over its limit · 1 needs you · 1 fixed', variant: 'Issue list' },
      { title: 'Amount is missing the cents', big: '1.8%', small: 'this week · limit 0.5%', foot: 'query v3 · jumped on 17 Nov', variant: 'Issue list', flag: 'Over its limit' },
      { title: 'Responses by intent', big: '9', small: 'intents', foot: 'v6 · balance 41%, payment 22%', variant: 'Weekly volume' },
      { title: 'Calls handed to an agent', big: '12%', small: 'this week', foot: 'v6 · was 11%', variant: 'Weekly volume' },
    ],
    variants: [
      { id: 'i1', name: 'Issue list', useCase: 'Track an issue in the data', version: 'v1', role: 'Data analyst', schedule: 'Each issue has its own', last: 'Today 07:00', state: 'bad', stateText: '1 over its limit', params: [{ key: 'table', label: 'Table', value: 'ivr.responses', bounds: 'a table on this connection' }] },
      { id: 'i2', name: 'Weekly volume', useCase: 'Explain a table', version: 'v1', role: 'Data analyst', schedule: 'Every Monday 09:00', last: 'Mon 30 Nov · run 6', state: 'ok', stateText: 'Up to date', params: [{ key: 'weeks', label: 'Weeks shown', value: '8', bounds: '4–26' }] },
    ],
    facts: [
      { id: 'i-f1', title: 'One row is one reply spoken to a caller', text: 'Read from the table: reply, intent, language, prompt_version, balance_cents, created_at.', basis: 'observed', scope: 'prod', owner: 'Data owner', review: 'checked on every run', usedBy: 6, role: 'Data analyst' },
      { id: 'i-f2', title: 'Balances under one dollar are spoken as cents only', text: 'priya, 2 Dec: “‘forty cents’ is correct, do not count it as missing dollars.”', basis: 'stated', scope: 'prod', owner: 'Voice lead', review: 'ask again by 2 Dec 2027', usedBy: 1, role: 'Data analyst' },
      { id: 'i-f3', title: 'prompt_version changes mark a release', text: 'The bot’s reading: jumps in issue rates line up with new prompt versions.', basis: 'assumed', scope: 'prod', owner: 'Voice lead', review: 'waiting for the voice lead', usedBy: 4, role: 'Data analyst' },
    ],
    tests: [], runs: [],
  },
  {
    id: 'conversations', kind: 'Dataset', name: 'Support conversations', env: 'prod', where: 'support-prod · bank.conversations', team: 'Support operations',
    summary: '2 variants live · 14 runs · last run Mon 30 Nov', questions: 2,
    tiles: [
      { title: 'Missing by week', big: '62%', small: 'last week · limit 30%', foot: 'v14 · run 14 · 3 weeks over the limit', variant: 'All channels, 30%' },
      { title: 'By channel', big: '3', small: 'channels', foot: 'v14 · WhatsApp 71%, email 9%, phone 12%', variant: 'All channels, 30%' },
      { title: 'Weeks over the limit', big: '3', small: 'weeks', foot: 'v6 · was 2 last run', variant: 'All channels, 30%', flag: 'Your correction differs' },
      { title: 'Missing by week', big: '64%', small: 'last week · limit 25%', foot: 'v3 · run 3 · bot-closed left out', variant: 'WhatsApp only, 25%' },
    ],
    variants: [
      { id: 'v1', name: 'All channels, 30%', useCase: 'Missing resolution codes', version: 'v2', upgrade: 'v3 adds a “by agent” table', role: 'Data analyst', schedule: 'Every Monday 09:00', last: 'Mon 30 Nov · run 14', state: 'wait', stateText: 'Needs you',
        params: [{ key: 'limit', label: 'Limit', value: '30%', bounds: '10–50%' }, { key: 'channel', label: 'Channel', value: 'All', bounds: 'one of', choices: ['All', 'WhatsApp', 'Email', 'Phone'] }, { key: 'weeks', label: 'Weeks shown', value: '8', bounds: '4–26' }] },
      { id: 'v2', name: 'WhatsApp only, 25%', useCase: 'Missing resolution codes', version: 'v2', role: 'Data analyst', schedule: null, last: 'Thu 26 Nov · run 3', state: 'ok', stateText: 'Up to date',
        params: [{ key: 'limit', label: 'Limit', value: '25%', bounds: '10–50%' }, { key: 'channel', label: 'Channel', value: 'WhatsApp', bounds: 'one of', choices: ['All', 'WhatsApp', 'Email', 'Phone'] }, { key: 'weeks', label: 'Weeks shown', value: '8', bounds: '4–26' }] },
    ],
    facts: [
      { id: 'f1', title: '“Closed” means status = closed and closed_at is set', text: 'Read from the table: 100% of closed rows have closed_at.', basis: 'observed', scope: 'prod', owner: 'Data owner', review: 'checked on every run', usedBy: 6, role: 'Data analyst' },
      { id: 'f2', title: 'Bot-closed conversations are left out', text: 'bea, 2 Dec: “Leave them out, they never get a code.” Replaces the earlier “count them” from maya.', basis: 'stated', scope: 'prod · Support operations', owner: 'Support lead', review: 'ask again by 2 Dec 2027', usedBy: 4, role: 'Data analyst' },
      { id: 'f3', title: 'resolution_code “other” counts as filled', text: 'The bot’s reading of 1,204 rows. Nobody has confirmed it.', basis: 'assumed', scope: 'prod', owner: 'Data owner', review: 'waiting for the data owner', usedBy: 3, role: 'Data analyst' },
      { id: 'f4', title: 'The feed was down 9–11 Nov', text: 'maya, 12 Nov. Those days are excluded from weekly rates.', basis: 'stated', scope: 'prod', owner: 'Support lead', review: 'ask again by 12 Nov 2027', usedBy: 2, role: 'Data analyst' },
      { id: 'f5', title: 'Week starts on Monday', text: 'jon says Sunday for the phone team; bea says Monday.', basis: 'stated', scope: 'prod', owner: 'Support lead', review: 'two people disagree', usedBy: 0, role: 'Data analyst', state: 'disputed' },
    ],
    tests: [],
    runs: [
      { n: 14, when: 'Mon 30 Nov 09:00', variant: 'All channels, 30%', by: 'schedule', result: '3 outputs changed · 1 question', tone: 'wait', manifest: manifest('Missing resolution codes · v2', 'limit 30% · channel All · weeks 8', '4 facts: f1 v1, f2 v2, f3 v1 (assumed), f4 v1') },
      { n: 13, when: 'Mon 23 Nov 09:00', variant: 'All channels, 30%', by: 'schedule', result: '2 outputs changed', tone: 'ok', manifest: manifest('Missing resolution codes · v2', 'limit 30% · channel All · weeks 8', '4 facts: f1 v1, f2 v1, f3 v1 (assumed), f4 v1') },
      { n: 3, when: 'Thu 26 Nov 14:12', variant: 'WhatsApp only, 25%', by: 'you', result: 'nothing changed', tone: 'ok', manifest: manifest('Missing resolution codes · v2', 'limit 25% · channel WhatsApp · weeks 8', '3 facts: f1 v1, f2 v1, f4 v1') },
      { n: 12, when: 'Mon 16 Nov 09:00', variant: 'All channels, 30%', by: 'schedule', result: 'could not connect · nothing changed', tone: 'bad', manifest: manifest('Missing resolution codes · v1', 'limit 30% · channel All · weeks 8', 'none: stopped before reading') },
    ],
  },
  {
    id: 'store', kind: 'Site', name: 'Online store', env: 'UAT', where: 'store.uat.example · signed in as test-customer', team: 'Digital channels',
    summary: '1 variant live · 44 kept tests · last run today 06:00', questions: 1,
    tiles: [
      { title: 'Kept tests', big: '41', small: 'of 44 passed', foot: 'run 58 · 2 failed · 1 not run', variant: 'Nightly regression' },
      { title: 'Counts for sign-off', big: '31', small: 'of 44', foot: '13 only describe what the site does today', variant: 'Nightly regression' },
      { title: 'Pages', big: '14', small: 'known · 2 changed', foot: '/cart and /checkout were re-read', variant: 'Nightly regression' },
      { title: 'What changed', big: '2', small: 'since the last run', foot: 'promo code total · checkout step 2 label', variant: 'Nightly regression' },
    ],
    variants: [
      { id: 's1', name: 'Nightly regression', useCase: 'Run the kept tests again', version: 'v4', role: 'UI tester', schedule: 'Every night 06:00', last: 'Today 06:00 · run 58', state: 'bad', stateText: '2 failed',
        params: [{ key: 'role', label: 'Signed in as', value: 'test-customer', bounds: 'one of', choices: ['test-customer', 'test-agent', 'signed out'] }, { key: 'device', label: 'Screen', value: 'Desktop', bounds: 'one of', choices: ['Desktop', 'Phone'] }] },
    ],
    facts: [
      { id: 'p1', title: '/cart: quantity edit, promo code, totals', text: 'Read from the page on run 58.', basis: 'observed', scope: 'UAT · test-customer', owner: 'Product owner', review: 'checked on every run', usedBy: 9, role: 'UI tester' },
      { id: 'p2', title: 'Sign in with the stored test-customer session', text: 'priya signed in once on 3 Nov; the session is kept in the vault.', basis: 'stated', scope: 'UAT', owner: 'QA lead', review: 'session expires 3 Jan', usedBy: 44, role: 'UI tester' },
      { id: 'p3', title: 'SAVE10 lowers the total by 10%', text: 'The bot’s reading of the promo banner. Test t2 fails against it.', basis: 'assumed', scope: 'UAT', owner: 'Product owner', review: 'waiting for the product owner', usedBy: 1, role: 'UI tester' },
    ],
    tests: [
      { id: 't1', title: 'Search for “mug” shows only matching products', flow: 'Browse', expected: 'requirement', ref: 'REQ-112', status: 'passed' },
      { id: 't2', title: 'Promo code SAVE10 lowers the total by 10%', flow: 'Cart', expected: 'observed', ref: 'seen on the page, nobody confirmed', status: 'failed', note: 'total unchanged · repair proposed' },
      { id: 't3', title: 'An out-of-stock variant cannot be added', flow: 'Product', expected: 'requirement', ref: 'REQ-140', status: 'passed' },
      { id: 't4', title: 'Refund over 200 waits for a manager', flow: 'Account', expected: 'decision', ref: 'bea, 4 Dec', status: 'passed' },
      { id: 't5', title: 'Checkout step 2 is labelled “Delivery”', flow: 'Checkout', expected: 'observed', ref: 'seen on the page, nobody confirmed', status: 'failed', note: 'now “Shipping” · confirm which is right' },
      { id: 't6', title: 'Newsletter form rejects an address without @', flow: 'Home', expected: 'requirement', ref: 'REQ-031', status: 'not run', note: 'could not reach / in time' },
    ],
    runs: [
      { n: 58, when: 'Today 06:00', variant: 'Nightly regression', by: 'schedule', result: '41 passed · 2 failed · 1 not run', tone: 'bad', manifest: [['Use case', 'Run the kept tests again · v4'], ['Parameters', 'signed in as test-customer · Desktop'], ['Role definition', 'UI tester · v5'], ['Model', 'none: kept tests are frozen scripts. Called twice, to triage the 2 failures'], ['Knowledge given', '14 pages, 1 sign-in procedure'], ['Site', 'store.uat.example · build 2026.12.04-2'], ['Started by', 'Nightly schedule · owner priya'], ['Evidence', '44 traces and videos · signed']] },
      { n: 57, when: 'Yesterday 06:00', variant: 'Nightly regression', by: 'schedule', result: '44 passed', tone: 'ok', manifest: [['Use case', 'Run the kept tests again · v4'], ['Parameters', 'signed in as test-customer · Desktop'], ['Model', 'none'], ['Site', 'store.uat.example · build 2026.12.03-1'], ['Evidence', '44 traces and videos · signed']] },
    ],
  },
  {
    id: 'billing', kind: 'Process', name: 'Billing processes', env: 'prod', where: 'billing-service repository · Process handbook', team: 'Payments',
    summary: '1 variant live · 6 processes · last run Fri 4 Dec', questions: 3,
    tiles: [
      { title: 'Processes', big: '6', small: '2 differ from the docs', foot: 'v9 · re-read 3 changed files', variant: 'Docs against code' },
      { title: 'Differences', big: '3', small: '1 ruled, 2 open', foot: 'v9 · refund limit, retry count, old ledger', variant: 'Docs against code' },
    ],
    variants: [{ id: 'b1', name: 'Docs against code', useCase: 'Compare the docs with the code', version: 'v1', role: 'Process mapper', schedule: 'Every Friday 18:00', last: 'Fri 4 Dec · run 9', state: 'wait', stateText: 'Needs you', params: [{ key: 'folder', label: 'Folder', value: 'billing/', bounds: 'a folder in the repository' }] }],
    facts: [], tests: [], runs: [],
  },
]

export const PROOF = {
  when: 'Run on every change to knowledge, a definition or the model. Last run 4 Dec, after the model moved to 2026-10.',
  rows: [
    { arm: 'No memory', repeats: 61, fresh: 58, traps: 70, questions: '4.1', note: 'the baseline' },
    { arm: 'This workplace', repeats: 88, fresh: 71, traps: 67, questions: '1.2', note: 'must beat both others' },
    { arm: 'A plain wiki and search', repeats: 79, fresh: 66, traps: 64, questions: '2.0', note: 'the simpler alternative' },
  ],
  marks: [
    ['At least 15 points above no memory on repeats', '+27', true], ['At least 5 points above no memory on new questions', '+13', true],
    ['No more than 5 points below no memory on traps', '−3', true], ['Withdrawn or out-of-date facts used', '0', true],
    ['Reviewers caught the planted wrong proposals', '7 of 10', false],
  ] as [string, string, boolean][],
}

/** The levels above a project: the team's projects, and what the bank's platform team shares with all of them. */
export const TEAM = {
  name: 'Support operations', people: 14,
  projects: [
    { id: 'default', name: 'Support quality', about: 'Conversation data and the online store', subjects: 3, variants: 4, schedules: 3, facts: 8, people: 6, questions: 6, here: true },
    { id: 'refunds', name: 'Refunds', about: 'Stuck payments and refund approvals', subjects: 2, variants: 3, schedules: 2, facts: 21, people: 5, questions: 1, here: false },
    { id: 'onboarding', name: 'Onboarding checks', about: 'The sign-up site and its identity checks', subjects: 4, variants: 6, schedules: 4, facts: 37, people: 8, questions: 0, here: false },
  ],
}
export const ROLES = [
  { key: 'D', hue: 'data', name: 'Data analyst', def: 'v7', cases: 3, projects: 41, here: { subjects: 'Support conversations', facts: 5, assumed: 1, skills: 1, runs: 17 } },
  { key: 'U', hue: 'ai', name: 'UI tester', def: 'v5', cases: 2, projects: 28, here: { subjects: 'Online store', facts: 3, assumed: 1, skills: 2, runs: 58 } },
  { key: 'P', hue: 'backend', name: 'Process mapper', def: 'v3', cases: 1, projects: 12, here: { subjects: 'Billing processes', facts: 0, assumed: 0, skills: 2, runs: 9 } },
]
export const BANK = {
  cases: [
    { name: 'Missing resolution codes', role: 'Data analyst', version: 'v3', settings: 'limit, channel, weeks', projects: 9, onOld: 4 },
    { name: 'Stuck payments check', role: 'Data analyst', version: 'v2', settings: 'window, review limit', projects: 17, onOld: 0 },
    { name: 'Run the kept tests again', role: 'UI tester', version: 'v4', settings: 'signed in as, screen', projects: 28, onOld: 2 },
    { name: 'Walk a site and write its tests', role: 'UI tester', version: 'v2', settings: 'start page, depth', projects: 22, onOld: 0 },
    { name: 'Compare the docs with the code', role: 'Process mapper', version: 'v1', settings: 'folder', projects: 12, onOld: 0 },
  ],
  shared: [
    { title: 'Amounts in the core ledger are stored in pence', from: 'promoted from Refunds · reviewed by platform, 3 Nov', used: 23 },
    { title: 'UAT sites sign out after 20 minutes without activity', from: 'promoted from Onboarding checks · reviewed by platform, 18 Oct', used: 28 },
  ],
  requests: [
    { title: 'Add a “by agent” table to Missing resolution codes', from: 'Support quality · bea', state: 'shipped in v3' },
    { title: 'Let the UI tester run on a phone-sized screen', from: 'Onboarding checks · priya', state: 'shipped in v4' },
    { title: 'A use case that compares two months of refunds', from: 'Refunds · maya', state: 'under review' },
  ],
}
