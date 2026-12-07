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
    query: "SELECT date_trunc('day', created_at) AS day,\n       count(*) FILTER (WHERE spoken_cents IS NULL AND balance_cents % 100 <> 0) AS hits,\n       count(*) AS total\nFROM ivr.responses\nWHERE intent = 'balance' AND language = 'en'\nGROUP BY 1 ORDER BY 1",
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
    variants: [{ id: 'b1', name: 'Docs against code', useCase: 'Compare the docs with the code', version: 'v1', role: 'Process analyst', schedule: 'Every Friday 18:00', last: 'Fri 4 Dec · run 9', state: 'wait', stateText: 'Needs you', params: [{ key: 'folder', label: 'Folder', value: 'billing/', bounds: 'a folder in the repository' }] }],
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
  { key: 'P', hue: 'backend', name: 'Process analyst', def: 'v3', cases: 1, projects: 12, here: { subjects: 'Billing processes', facts: 0, assumed: 0, skills: 2, runs: 9 } },
]
export const BANK = {
  cases: [
    { name: 'Missing resolution codes', role: 'Data analyst', version: 'v3', settings: 'limit, channel, weeks', projects: 9, onOld: 4 },
    { name: 'Stuck payments check', role: 'Data analyst', version: 'v2', settings: 'window, review limit', projects: 17, onOld: 0 },
    { name: 'Run the kept tests again', role: 'UI tester', version: 'v4', settings: 'signed in as, screen', projects: 28, onOld: 2 },
    { name: 'Walk a site and write its tests', role: 'UI tester', version: 'v2', settings: 'start page, depth', projects: 22, onOld: 0 },
    { name: 'Compare the docs with the code', role: 'Process analyst', version: 'v1', settings: 'folder', projects: 12, onOld: 0 },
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

/** What the Ask bar does with a typed request: always one of six outcomes, shown before anything runs or is saved. */
export type AskKind = 'open' | 'answer' | 'run' | 'track' | 'build' | 'clarify' | 'refuse'
/** One tool call a role made for a request: the tool, what it was called with, and whether it only read, proposed a draft, or asked a person. */
export type Call = [tool: string, arg: string, effect: 'read' | 'draft' | 'none']
export interface AskCard {
  text: string; match: RegExp; kind: AskKind; title: string; body: string
  rows?: [string, string, string][]; cols?: [string, string, string]; slots?: [string, string][]; options?: string[]; foot?: string
  steps?: [node: string, does: string][]; makes?: string; calls?: Call[]; changed?: number[]
}
export const ASKS: Record<string, AskCard[]> = {
  ivr: [
    { text: 'Every morning, check the missing cents and tell priya when it is above 0.5%', match: /every morning|workflow/i, kind: 'build', makes: 'workflow', title: 'Build a workflow: Missing cents daily alert', body: 'Here is the plan. Nothing is built until you approve it. It is then built as a draft workflow, test-run once on yesterday’s data, and stays off until you switch it on.',
      steps: [['Schedule', 'every day 07:00'], ['Run saved query', 'Amount is missing the cents · pinned to v3'], ['If', 'rate above 0.5%'], ['Add row', 'table “Alerts sent”'], ['Send email', 'priya, voice-channel leads'], ['Approval', 'priya: open a ticket for the prompt team?'], ['HTTP request', 'ticket system · create ticket']],
      calls: [['table.read', 'Issues · “missing cents”', 'read'], ['query.get', 'Amount is missing the cents → v3', 'read'], ['workflow.nodes', 'steps this role may use → 9', 'read'], ['workflow.plan', '7 steps', 'draft']] },
    { text: 'Make an app the team can open that shows these issues', match: /\bapp\b|team can open/i, kind: 'build', makes: 'app', title: 'Build an app: IVR quality', body: 'A small app on top of what this subject already keeps. It reads tables and workflow results; it never runs its own queries. Built as a draft you can open before anyone else sees it.',
      steps: [['Tiles', '2 numbers: missing cents, due date · from workflow results'], ['Table view', 'table “Issues” · trend, owner, status'], ['Table view', 'table “Alerts sent” · last 30 days'], ['Button', '“I saw something” → adds a draft row to Issues']],
      calls: [['table.list', 'IVR responses → 3 tables', 'read'], ['workflow.list', 'IVR responses → 2 workflows', 'read'], ['app.plan', '1 page, 4 parts', 'draft']] },
    { text: 'Break the missing cents down by prompt version', match: /prompt|break/i, kind: 'answer', title: 'Missing cents by prompt version, last 8 weeks', body: 'Answered with one read-only query on the tracked issue (query v3). Nothing was saved.',
      cols: ['Prompt version', 'Replies', 'Missing cents'], rows: [['v39', '61,204', '0.2%'], ['v40', '48,117', '0.3%'], ['v41 · from 17 Nov', '70,366', '1.7%']], foot: 'query v3 · 8 weeks · run just now',
      calls: [['table.read', 'Issues · “missing cents” → 1 row', 'read'], ['query.get', 'Amount is missing the cents → v3', 'read'], ['query.run', 'v3 grouped by prompt_version · 8 weeks → 3 rows', 'read']] },
    { text: 'I heard “forty two dollars” for a balance of 42.17', match: /heard|forty|balance of/i, kind: 'open', title: 'This is already tracked: Amount is missing the cents', body: '412 replies this week, 1.8%, over its limit. Tracked since 18 Nov, owner priya. Your call can be added to it as an example.',
      calls: [['table.read', 'Issues · “forty two dollars, balance 42.17” → 1 match', 'read'], ['fact.search', 'cents → 1 fact', 'read']] },
    { text: 'How often is the due date wrong? Last 12 weeks', match: /due date|how often/i, kind: 'run', title: 'Run “Track an issue in the data”', body: 'It will write a query for this, show you 20 examples to confirm, then count 12 weeks. About 2 minutes. Nothing is kept unless you keep it.',
      slots: [['Table', 'ivr.responses'], ['What to count', 'the due date in the reply differs from the due date on the account'], ['Weeks', '12 (allowed 4–26)'], ['Role', 'Data analyst']],
      calls: [['table.read', 'Issues · “due date” → 1 near match (Due date read as a number)', 'read'], ['usecase.propose', 'Track an issue in the data · weeks 12', 'draft']] },
    { text: 'Tell me if calls handed to an agent go above 15%', match: /tell me|above|alert/i, kind: 'track', title: 'Track this as a watch', body: 'Checks the weekly volume output every Monday and tells you when the share is above 15%. Ends on 6 March unless renewed.',
      slots: [['Watch', 'Calls handed to an agent, weekly'], ['Tell me when', 'above 15% (now 12%)'], ['Until', '6 Mar 2027'], ['Owner', 'you']],
      calls: [['query.search', '“handed to an agent” → Weekly volume by outcome', 'read'], ['query.run', 'last week → 12%', 'read'], ['table.add_row', 'Watches · draft row', 'draft']] },
    { text: 'Keep an eye on Spanish replies', match: /spanish|keep an eye/i, kind: 'clarify', title: 'What about Spanish replies?', body: 'Pick one and I will set it up for you to confirm.', options: ['The missing cents issue, Spanish only', 'How many replies are in Spanish each week', 'Replies in the wrong language (already tracked)'],
      calls: [['table.read', 'Issues · “spanish” → 2 rows', 'read'], ['ask.clarify', '3 options', 'none']] },
    { text: 'Delete the test calls from the table', match: /delete|remove|update/i, kind: 'refuse', title: 'Not something a role here can do', body: 'This subject is read only, and no role changes production data. You can send a request to the data owner, or ask me to leave test calls out of every count instead.',
      calls: [['ask.refuse', 'no tool can write to a source', 'none']] },
  ],
  store: [
    { text: 'Walk the returns flow and write tests for it', match: /walk|returns/i, kind: 'run', title: 'Run “Walk a part of the site and write its tests”', body: 'The UI tester opens a browser signed in as test-customer and goes through the flow. You can watch it. Pages it finds are added to the site map. Tests it writes are drafts until you confirm them.', slots: [['Start at', '/account → Returns'], ['Signed in as', 'test-customer'], ['May submit forms', 'yes, on test orders only'], ['Stops after', '40 steps or 10 minutes']],
      calls: [['site.pages', 'Online store → 10 pages, none under /returns', 'read'], ['usecase.propose', 'Walk a part of the site · start /account', 'draft']] },
    { text: 'Why did the promo code test fail?', match: /why|fail/i, kind: 'answer', title: 'Promo code SAVE10 lowers the total by 10%: failed on run 58', body: 'The total stayed at 48.00 after the code was applied. The test passed on runs 12 to 57. Build 2026.12.04-2 changed the cart page. The expected result of this test was only observed, never confirmed.',
      cols: ['Step', 'Expected', 'Seen'], rows: [['Add a mug to the cart', 'total 48.00', 'total 48.00'], ['Enter SAVE10', 'code accepted', 'code accepted'], ['Read the total', '43.20', '48.00']], foot: 'run 58 · trace, video and 3 screenshots attached' },
    { text: 'Add a test: a locked account cannot use a promo code', match: /add a test|locked/i, kind: 'track', title: 'Add this as a kept test', body: 'The UI tester writes the steps once and shows them to you. After that it runs as a frozen script.',
      slots: [['Flow', 'Cart'], ['Expected result', 'the code is refused with “account locked”'], ['Expected comes from', 'you, today (a decision). Counts for sign-off once a second person confirms'], ['Signed in as', 'test-locked-customer']] },
    { text: 'Run only the checkout tests on a phone screen', match: /checkout|phone|only/i, kind: 'run', title: 'Run “Run the kept tests again”', body: '7 of 44 kept tests match. About 3 minutes. No model is used to run them.', slots: [['Tests', 'flow is Checkout · 7 tests'], ['Screen', 'Phone'], ['Signed in as', 'test-customer'], ['Save this selection as', 'Checkout on phone']] },
    { text: 'Which pages have a date picker?', match: /which pages|date picker/i, kind: 'answer', title: '2 of 14 known pages have a date picker', body: 'Answered from what the UI tester read on run 58. Nothing was run.', cols: ['Page', 'Where', 'Tests covering it'], rows: [['/checkout', 'delivery date', '2'], ['/orders', 'filter by date', '0']], foot: 'pages last read today 06:00' },
    { text: 'Watch the login page until Friday', match: /watch|login/i, kind: 'track', title: 'Track this as a watch', body: 'Re-reads /login every hour and tells you if the page or its 3 kept tests change.', slots: [['Watch', '/login · page and 3 tests'], ['How often', 'every hour'], ['Until', 'Fri 11 Dec'], ['Owner', 'you']] },
    { text: 'Fix the checkout label on the site', match: /fix|change the site/i, kind: 'refuse', title: 'Not something a role here can do', body: 'The UI tester reads and tests the site; it does not change it. You can keep this as an issue for the site team, with the screenshot from run 58.' },
  ],
}
ASKS.conversations = [
  { text: 'How many conversations had no reason code last week?', match: /how many|reason code|last week/i, kind: 'answer', title: 'Conversations with no reason code, week of 30 Nov', body: 'Answered with one read-only query, using the kept definition of “missing reason code”. Nothing was saved.',
    cols: ['Channel', 'Missing', 'Share'], rows: [['Email', '1,204', '31%'], ['WhatsApp', '388', '22%'], ['Phone', '97', '6%']], foot: 'data as of today 06:00',
    calls: [['catalog.search', '“no reason code”', 'read'], ['schema.describe', 'bank.conversations', 'read'], ['query.run', 'saved query “Missing by week” v4, last week', 'read']] },
  { text: 'Tell me when email goes above 35%', match: /tell me|above|alert/i, kind: 'track', title: 'Alert: email missing reason code above 35%', body: 'Uses the same saved query. Checked every Monday 09:00. You are told, and nothing else happens.', slots: [['Counts with', 'Missing by week · v4'], ['When', 'Email share above 35%'], ['Tell', 'you']],
    calls: [['catalog.get', 'saved query “Missing by week”', 'read'], ['check.plan', 'share > 35%, weekly, notify you', 'draft']] },
  { text: 'Is this getting worse?', match: /worse|trend/i, kind: 'clarify', title: 'Worse compared with what?', body: 'Pick one and I will answer it.', options: ['Last week against the week before', 'This month against last month', 'Since the reason code list changed on 12 Nov'] },
]
ASKS.billing = [
  { text: 'Explain the refund process step by step', match: /explain|step/i, kind: 'answer', title: 'Refund process, from the handbook', body: 'Read from the kept process map. Each step is quoted from the Process handbook, section 4.2. Nothing was saved.',
    cols: ['Step', 'Who', 'Source'], rows: [['Customer asks for a refund', 'Customer', 'Handbook 4.2.1'], ['Clerk checks the order and amount', 'Clerk', 'Handbook 4.2.2'], ['Over 500: supervisor approves', 'Supervisor', 'Handbook 4.2.3']], foot: 'handbook v7',
    calls: [['process.get', 'Refunds', 'read'], ['read', 'Handbook 4.2', 'read']] },
  { text: 'Does the code do what the handbook says about refunds?', match: /code|handbook|match|differ/i, kind: 'run', title: 'Compare handbook and code: refunds', body: 'Reads the handbook section and the refund module, pulls out each rule with its exact wording, and lets the platform compare the values. Takes a few minutes.', slots: [['Handbook', 'Process handbook v7, section 4.2'], ['Code', 'billing-service at a41c9e, refunds module'], ['Reports', 'differences, and what was not read']],
    calls: [['source.list', 'Billing processes', 'read'], ['find', '“refund” in handbook and code', 'read']] },
  { text: 'Change the refund limit to 750', match: /change|set|update/i, kind: 'refuse', title: 'This role reads the handbook and the code. It cannot change either.', body: 'It can show every place the limit of 500 appears, so the people who own them can change it.' },
]

ASKS.store.push({ text: 'What changed on the store since the last release?', match: /what changed|since the last/i, kind: 'answer', title: 'Changes since build 2026.12.01-4', body: 'Compared with what was recorded before the release. Computed by the platform from the site map; no test was run.',
  cols: ['Screen', 'Change', 'Tests affected'], rows: [['/cart', 'Promo banner text changed', '1'], ['/checkout', 'Step 2 renamed “Delivery” to “Shipping”', '2'], ['/returns', 'New screen', '0']], foot: 'build 2026.12.04-2',
  calls: [['diff.get', 'since build 2026.12.01-4', 'read'], ['site.get', '/checkout', 'read']] })

export const ACTIVITY: Record<string, [string, string, string, string][]> = {
  ivr: [['you', 'Today 09:12', 'Break the missing cents down by prompt version', 'answered · not kept'], ['priya', 'Yesterday 16:40', 'Only count when the balance really has cents', 'changed what counts · query v3'], ['jon', 'Yesterday 11:05', 'Is the date issue worse on Mondays?', 'answered · kept as a note'], ['you', 'Mon 08:50', 'I heard “forty two dollars” for 42.17', 'opened Amount is missing the cents']],
  store: [['priya', 'Today 08:30', 'Why did the promo code test fail?', 'answered · not kept'], ['you', 'Yesterday 15:02', 'Run only the checkout tests on a phone screen', 'ran 7 tests · saved as Checkout on phone']],
}
export const FINDINGS = [
  { subject: 'IVR responses', kind: 'Issue', title: 'Amount is missing the cents', detail: '1.8% this week · over its limit', by: 'Data analyst', when: 'today 07:00', state: 'bad', kept: true },
  { subject: 'Online store', kind: 'Test', title: 'Promo code SAVE10 lowers the total by 10%', detail: 'failed on run 58 · expected result never confirmed', by: 'UI tester', when: 'today 06:00', state: 'bad', kept: true },
  { subject: 'Billing processes', kind: 'Difference', title: 'Refund auto-approval limit: doc says 500, code says 200', detail: 'waiting for a ruling from bea', by: 'Process analyst', when: 'Fri 4 Dec', state: 'wait', kept: true },
  { subject: 'IVR responses', kind: 'Answer', title: 'Missing cents by prompt version', detail: 'draft · expires in 7 days', by: 'you asked', when: 'today 09:12', state: 'neutral', kept: false },
  { subject: 'Support conversations', kind: 'Table', title: 'Weeks over the limit', detail: 'your correction differs from the new result', by: 'Data analyst', when: 'Mon 30 Nov', state: 'wait', kept: true },
  { subject: 'Online store', kind: 'Page', title: '/cart and /checkout changed', detail: 're-read on run 58', by: 'UI tester', when: 'today 06:00', state: 'neutral', kept: true },
]
/** Workflows in the engine that were built from what subjects keep. `steps` is the node chain. */
export const CHECKS = [
  { name: 'Missing cents above 0.5%', subject: 'ivr', focus: 'wf-cents' as string | null, steps: ['Schedule', 'Run saved query', 'If', 'Add row', 'Send email', 'Approval', 'HTTP request'], by: 'Data analyst, from priya’s request', template: 'Check with alert and approval', from: 'Issue · Amount is missing the cents', pin: 'query v2', newer: 'v3 available', schedule: 'Every day 07:00', last: 'today 07:00 · alert sent to priya', state: 'bad', stateText: 'over its limit' },
  { name: 'Due date read as a number', subject: 'ivr', focus: 'wf-due' as string | null, steps: ['Schedule', 'Run saved query', 'If', 'Send email'], by: 'Data analyst, from jon’s request', template: 'Scheduled check', from: 'Issue · Due date read as a number', pin: 'query v1', newer: null, schedule: 'Every Monday 09:00', last: 'Mon 30 Nov · 0.3%', state: 'ok', stateText: 'within limit' },
  { name: 'Online store release gate', subject: 'store', focus: null as string | null, steps: ['Webhook', 'Run kept tests', 'If', 'Respond'], by: 'UI tester, from a platform recipe', template: 'Release gate', from: '31 kept tests that count for sign-off', pin: 'suite v12', newer: 'v13 available · 1 test added', schedule: 'Before every UAT release', last: 'today 06:00 · blocked build 2026.12.04-2', state: 'bad', stateText: 'blocking' },
  { name: 'Handbook: refund limit', subject: 'billing', focus: null as string | null, steps: ['Start', 'Approval', 'Send email'], by: 'Process analyst, from a platform recipe', template: 'Doc-change task', from: 'Difference · refund auto-approval limit', pin: 'ruling pending', newer: null, schedule: 'opens when ruled', last: 'not started', state: 'wait', stateText: 'waiting' },
]
export const TASKS = [
  { what: 'Approve the follow-up: open a ticket for the prompt team about missing cents', from: 'Check · Missing cents above 0.5%', who: 'priya', kind: 'Approval', due: 'today' },
  { what: 'Which is intended, a refund limit of 200 or 500?', from: 'Billing processes · Differences', who: 'bea', kind: 'Question', due: 'Mon 7 Dec' },
  { what: 'Confirm the expected result: checkout step 2 says “Shipping” or “Delivery”?', from: 'Online store · Tests', who: 'you', kind: 'Confirm', due: 'before the release' },
  { what: 'Second approver: “bot-closed conversations are left out”', from: 'Support conversations · Knowledge', who: 'maya', kind: 'Second approval', due: 'Wed 9 Dec' },
  { what: 'Accept query v2 for “Last four digits repeated twice” (a column was renamed)', from: 'IVR responses · Issues', who: 'jon', kind: 'Approval', due: 'today' },
  { what: 'Is “other” a filled resolution code?', from: 'Support conversations · Knowledge', who: 'Data owner', kind: 'Question', due: 'no date' },
]
export const SOURCES = {
  databases: [['ivr-prod', 'prod · read only', 'IVR responses'], ['support-prod', 'prod · read only', 'Support conversations']],
  sites: [['store.uat.example', 'UAT · sign-in: test-customer, test-agent', 'Online store']],
  repos: [['billing-service', 'folder billing/ · read only', 'Billing processes']],
  files: [['Process handbook 2026.pdf', 'handbook · uploaded by bea, 2 Nov', 'Billing processes'], ['Store requirements v8.xlsx', 'requirements · uploaded by priya, 20 Nov', 'Online store'], ['IVR prompt changelog.md', 'release notes · uploaded by jon, 1 Dec', 'IVR responses']],
}

/** Tables a subject keeps. One component draws them all; a column has one of a fixed set of types. Issues is the first of them. */
export interface KeptTable { name: string; by: string; note: string; cols: [name: string, type: string][]; rows: string[][]; draftCol?: string }
export const TABLES: Record<string, KeptTable[]> = {
  ivr: [
    { name: 'Prompt changes', by: 'jon · filled from “IVR prompt changelog.md”', note: 'kept 1 Dec · 3 rows', cols: [['Version', 'text'], ['Released', 'date'], ['What changed', 'text'], ['Missing cents after', 'query']],
      rows: [['v41', '17 Nov', 'Shorter balance sentence', '1.7%'], ['v40', '3 Nov', 'Spanish greeting fixed', '0.3%'], ['v39', '20 Oct', 'New due-date wording', '0.2%']], draftCol: 'Owner · person' },
    { name: 'Alerts sent', by: 'workflow “Missing cents daily alert”', note: 'written by a workflow step · 6 rows', cols: [['Day', 'date'], ['Rate', 'number'], ['Told', 'person'], ['Ticket', 'text']],
      rows: [['Sat 5 Dec', '1.8%', 'priya', 'waiting for approval'], ['Fri 4 Dec', '1.9%', 'priya', 'VOICE-2214'], ['Thu 3 Dec', '1.6%', 'priya', 'VOICE-2214']] },
  ],
}

/** Things on a subject that can be loaded into the Ask bar. Loading one makes it what “it” means; the subject itself is always known. */
export interface Loadable { id: string; kind: 'Workflow' | 'App' | 'Table' | 'Query'; name: string; state: string; loaded: [string, string][]; asks?: AskCard[] }
const WF_STEPS: [string, string][] = [['Schedule', 'every day 07:00'], ['Run saved query', 'Amount is missing the cents · pinned to v2'], ['If', 'rate above 0.5%'], ['Add row', 'table “Alerts sent”'], ['Send email', 'priya, voice-channel leads'], ['Approval', 'priya: open a ticket for the prompt team?'], ['HTTP request', 'ticket system · create ticket']]
export const LOADABLE: Record<string, Loadable[]> = {
  ivr: [
    { id: 'wf-cents', kind: 'Workflow', name: 'Missing cents above 0.5%', state: 'on · every day 07:00',
      loaded: [['Steps', '7 · Schedule → Run saved query → If → Add row → Send email → Approval → HTTP request'], ['Built on', 'query “Amount is missing the cents” v2 (v3 available) · table “Alerts sent”'], ['Last 3 runs', 'today 1.8% alert sent · Fri 1.9% alert sent · Thu 1.6% alert sent'], ['Earlier requests about it', '2 · priya, 18 Nov and 24 Nov']],
      asks: [
        { text: 'Also send it to jon', match: /jon|also send/i, kind: 'build', makes: 'workflow', title: 'Change the workflow: 1 step changes', body: 'This is a draft copy. The live workflow keeps running as it is until you apply the change.',
          steps: WF_STEPS.map(([n, x], i) => [n, i === 4 ? 'priya, jon, voice-channel leads' : x] as [string, string]), changed: [4],
          calls: [['workflow.get', 'Missing cents above 0.5% → 7 steps', 'read'], ['workflow.revise', 'step 5 · add recipient jon', 'draft']] },
        { text: 'Move it to query v3', match: /v3|move/i, kind: 'build', makes: 'workflow', title: 'Change the workflow: use query v3', body: 'v3 only counts replies where the balance really has cents. Recounted over the last 14 days: 14 alerts under v2, 13 under v3. Thursday 26 Nov would not have alerted. Draft copy; the live one keeps running on v2.',
          steps: WF_STEPS.map(([n, x], i) => [n, i === 1 ? 'Amount is missing the cents · pinned to v3' : x] as [string, string]), changed: [1],
          calls: [['workflow.get', 'Missing cents above 0.5% → pinned to v2', 'read'], ['query.run', 'v2 and v3 · last 14 days → 14 and 13 days over', 'read'], ['workflow.revise', 'step 2 · pin v3', 'draft']] },
        { text: 'Why did it alert yesterday?', match: /why|yesterday/i, kind: 'answer', title: 'Friday 4 Dec: 1.9%, above the 0.5% limit', body: 'Answered from the workflow’s own run record. Nothing was run again.',
          cols: ['Step', 'Result', 'When'], rows: [['Run saved query v2', '436 of 22,810 · 1.9%', '07:00:04'], ['If above 0.5%', 'yes', '07:00:04'], ['Send email', 'priya + 3', '07:00:06'], ['Approval', 'priya approved · ticket VOICE-2214', '09:41']], foot: 'run of Fri 4 Dec',
          calls: [['workflow.get', 'Missing cents above 0.5% · run of 4 Dec', 'read']] },
        { text: 'Turn it off', match: /turn|off|delete/i, kind: 'refuse', title: 'That one is yours to do', body: 'A role cannot switch a workflow on or off. Use the switch on the Workflows page; it takes effect at once and is recorded under your name.',
          calls: [['ask.refuse', 'no tool switches a workflow', 'none']] },
      ] },
    { id: 'wf-due', kind: 'Workflow', name: 'Due date read as a number', state: 'on · every Monday 09:00', loaded: [['Steps', '4 · Schedule → Run saved query → If → Send email'], ['Built on', 'query “Due date read as a number” v1'], ['Last run', 'Mon 30 Nov · 0.3% · no alert']] },
    { id: 'app-ivr', kind: 'App', name: 'IVR quality', state: 'shared with the team', loaded: [['Parts', '3 tiles · 1 table view'], ['Reads', '2 workflows · table “Issues”'], ['Opened', '31 times this week']] },
    { id: 'tb-issues', kind: 'Table', name: 'Issues', state: '4 rows', loaded: [['Columns', 'issue, this week, trend, query, owner, status'], ['Rows', '4'], ['Used by', '1 app · 2 workflows']] },
    { id: 'tb-prompts', kind: 'Table', name: 'Prompt changes', state: '3 rows', loaded: [['Columns', 'version, released, what changed, missing cents after'], ['Rows', '3'], ['Used by', 'nothing yet']] },
    { id: 'q-cents', kind: 'Query', name: 'Amount is missing the cents', state: 'v3', loaded: [['Versions', '3 · latest 2 Dec by priya'], ['Used by', 'workflow “Missing cents above 0.5%” (still on v2) · table “Issues”'], ['Checked against', '20 examples']] },
  ],
}
export const RECENT = [
  { subject: 'ivr', focus: 'wf-cents', kind: 'Workflow', name: 'Missing cents above 0.5%', state: 'you changed it yesterday · v3 of its query is available', when: 'yesterday 16:40' },
  { subject: 'ivr', focus: null, kind: 'Answer', name: 'Missing cents by prompt version', state: 'draft · gone in 7 days unless kept', when: 'today 09:12' },
  { subject: 'store', focus: null, kind: 'Test', name: 'A locked account cannot use a promo code', state: 'draft · waiting for you to confirm the steps', when: 'yesterday 15:02' },
]

/** What the UI tester knows about a site: pages, what is on them, and how you get from one to the next. Recorded by the platform as the browser moves. */
export interface SitePage { path: string; title: string; depth: number; via: string; has: string; tests: number; read: string; state: 'same' | 'changed' | 'new' | 'unreached'; purpose?: string
  elements?: [name: string, kind: string, foundBy: string, tests: string][]; goes?: [action: string, to: string][]; change?: string }
export const SITE: SitePage[] = [
  { path: '/', title: 'Home', depth: 0, via: 'start page', has: '1 form · 6 links', tests: 3, read: 'today 06:00', state: 'same' },
  { path: '/login', title: 'Sign in', depth: 1, via: 'link “Sign in”', has: '1 form · 2 links', tests: 3, read: 'today 06:00', state: 'same' },
  { path: '/products', title: 'Products', depth: 1, via: 'link “Shop”', has: '1 filter · 24 product cards', tests: 4, read: 'today 06:00', state: 'same' },
  { path: '/product/:id', title: 'Product', depth: 2, via: 'click a product card', has: '1 form · 1 button', tests: 5, read: 'today 06:00', state: 'same' },
  { path: '/cart', title: 'Cart', depth: 2, via: 'button “Add to cart”, or the cart icon', has: '1 form · 3 buttons · 1 table', tests: 9, read: 'today 06:00', state: 'changed', purpose: 'Shows what is in the cart, takes a promo code, leads to checkout.',
    elements: [['Promo code', 'text field', 'label “Promo code”', '3'], ['Apply', 'button', 'role button, name “Apply”', '3'], ['Total', 'text', 'test id cart-total', '7'], ['Checkout', 'button', 'role button, name “Checkout”', '6'], ['Remove', 'button, one per row', 'role button, name “Remove”', '2']],
    goes: [['click “Checkout”', '/checkout'], ['click a product name', '/product/:id'], ['click “Continue shopping”', '/products']],
    change: 'Build 2026.12.04-2: “Total” moved under a new “Summary” heading and is now filled in after a short delay. 1 kept test failed after this change (Promo code SAVE10).' },
  { path: '/checkout', title: 'Checkout', depth: 3, via: 'button “Checkout” on /cart', has: '3 steps · 2 forms · 1 date picker', tests: 7, read: 'today 06:00', state: 'changed' },
  { path: '/checkout/done', title: 'Order placed', depth: 4, via: 'button “Place order”', has: '1 link', tests: 2, read: 'today 06:00', state: 'same' },
  { path: '/account', title: 'Account', depth: 1, via: 'link “Account” (signed in)', has: '5 links', tests: 2, read: 'today 06:00', state: 'same' },
  { path: '/orders', title: 'Orders', depth: 2, via: 'link “Orders”', has: '1 date filter · 1 table', tests: 4, read: 'today 06:00', state: 'same' },
  { path: '/returns', title: 'Returns', depth: 2, via: 'link “Returns”', has: '1 table · 1 button per row', tests: 0, read: 'now', state: 'new' },
  { path: '/returns/new', title: 'Start a return', depth: 3, via: 'button “Return this”', has: '1 form, 3 fields', tests: 0, read: 'now', state: 'new' },
  { path: '/admin', title: 'Admin', depth: 1, via: 'link in the footer', has: 'not read', tests: 0, read: 'never', state: 'unreached' },
]
export interface LiveStep { tool: string; arg: string; found: string; url: string; title: string; wire: [kind: 'nav' | 'h' | 'field' | 'button' | 'table' | 'text', label: string, hot?: boolean][]; learned: [text: string, basis: 'observed' | 'assumed'][] }
export const LIVE = {
  title: 'Walk the returns flow and write its tests', by: 'UI tester · started by you, 2 minutes ago', signedIn: 'test-customer', left: ['Read the confirmation page', 'Try to submit with no reason chosen', 'Try an order older than 30 days', 'Write the tests and show them to you'],
  steps: [
    { tool: 'browser.open', arg: '/account', found: 'Known page. Same as on run 58.', url: 'store.uat.example/account', title: 'Account',
      wire: [['nav', 'Shop · Cart · Account · Sign out'], ['h', 'Your account'], ['button', 'Orders'], ['button', 'Returns', true], ['button', 'Addresses'], ['button', 'Payment methods']], learned: [['Nothing new on this page', 'observed']] },
    { tool: 'browser.act', arg: 'click link “Returns”', found: 'New page: /returns', url: 'store.uat.example/returns', title: 'Returns',
      wire: [['nav', 'Shop · Cart · Account · Sign out'], ['h', 'Returns'], ['text', 'Orders you can still return'], ['table', 'Order · Date · Total · (Return this)', true]], learned: [['Page /returns, reached from /account by link “Returns”', 'observed'], ['It lists orders that can be returned', 'assumed']] },
    { tool: 'browser.read', arg: '/returns', found: '1 table with 3 rows, 1 button in each row', url: 'store.uat.example/returns', title: 'Returns',
      wire: [['nav', 'Shop · Cart · Account · Sign out'], ['h', 'Returns'], ['table', '10432 · 28 Nov · 48.00 · (Return this)'], ['table', '10418 · 21 Nov · 19.50 · (Return this)'], ['table', '10377 · 2 Nov · 72.00 · (Return this)', true]], learned: [['Table “orders”: order, date, total', 'observed'], ['Button “Return this”, one per row', 'observed'], ['Orders older than 30 days may not be returnable: 10377 is listed but 34 days old', 'assumed']] },
    { tool: 'browser.act', arg: 'click “Return this” on order 10432', found: 'New page: /returns/new', url: 'store.uat.example/returns/new?order=10432', title: 'Start a return',
      wire: [['nav', 'Shop · Cart · Account · Sign out'], ['h', 'Return order 10432'], ['field', 'Reason (choose one)'], ['field', 'Comment'], ['field', 'Refund to: card / store credit'], ['button', 'Send return', true]], learned: [['Page /returns/new, reached from /returns by button “Return this”', 'observed'], ['The page takes the order number from the address', 'observed']] },
    { tool: 'browser.read', arg: '/returns/new', found: '1 form: 3 fields, 1 button', url: 'store.uat.example/returns/new?order=10432', title: 'Start a return',
      wire: [['nav', 'Shop · Cart · Account · Sign out'], ['h', 'Return order 10432'], ['field', 'Reason: Damaged / Wrong item / Too late / Changed my mind / Other', true], ['field', 'Comment (optional)'], ['field', 'Refund to: card / store credit'], ['button', 'Send return']], learned: [['Field “Reason”: 5 choices, required', 'observed'], ['Field “Comment”: optional text', 'observed'], ['Field “Refund to”: card or store credit, card chosen', 'observed']] },
    { tool: 'browser.act', arg: 'choose “Damaged”, click “Send return”', found: 'Waiting for the next page…', url: 'store.uat.example/returns/new?order=10432', title: 'Start a return',
      wire: [['nav', 'Shop · Cart · Account · Sign out'], ['h', 'Return order 10432'], ['field', 'Reason: Damaged'], ['field', 'Comment (optional)'], ['field', 'Refund to: card'], ['button', 'Send return', true]], learned: [['This sends a real return in UAT for test order 10432', 'observed']] },
  ] as LiveStep[],
}

/** Asking across the project: one role, or several working in a planned order. */
export type RoleName = 'Data analyst' | 'UI tester' | 'Process analyst'
export interface PlanStep { role: RoleName; subject: string; does: string; gets: string; makes: string; adds: string }
export interface CrossAsk { text: string; match: RegExp; roles: RoleName[]; subject?: string; why: string; steps?: PlanStep[]; terms?: [term: string, where: string, state: 'known' | 'missing'][] }
export const CROSS: CrossAsk[] = [
  { text: 'Refunds over 500 need approval. Is that true in the data and on screen?', match: /refund|approval|500/i, roles: ['Process analyst', 'Data analyst', 'UI tester'],
    why: 'This needs the rule from the handbook, a count from the data and a test on the site, so three roles work in order. Each hands a kept result to the next.',
    steps: [
      { role: 'Process analyst', subject: 'billing', does: 'Find the rule in the handbook and in the code, with the exact wording', gets: 'your request', makes: 'Rule · “refund over 500 needs a supervisor”', adds: '1 rule, 2 quoted claims' },
      { role: 'Data analyst', subject: 'conversations', does: 'Count refunds over 500 with no approval, for the last 90 days', gets: 'the kept rule', makes: 'Saved query and a result', adds: '1 saved query, 1 definition' },
      { role: 'UI tester', subject: 'store', does: 'Sign in as clerk and supervisor, try 499, 500 and 501', gets: 'the kept rule and its edge values', makes: '3 tests on the refund flow', adds: '3 tests, 1 flow, 2 screens' },
    ],
    terms: [['Refund amount', 'conversations.refund_amount · “Amount” on /refund · handbook “refund value”', 'known'], ['Approval', 'conversations.approved_by · “Approve” on /refund/review', 'known'], ['Supervisor', 'handbook “team lead or above” · sign-in for this role on the site', 'missing']] },
  { text: 'A customer says Export does nothing on Statements. Reproduce it and count who is affected.', match: /export|reproduce|affected/i, roles: ['UI tester', 'Data analyst'],
    why: 'Two roles: the UI tester reproduces it on the site, then the Data analyst counts the customers who hit the same thing.',
    steps: [
      { role: 'UI tester', subject: 'store', does: 'Open Statements as a joint-account customer and press Export', gets: 'your request', makes: 'Finding with steps, screenshot and the error seen', adds: '1 finding, 1 screen state' },
      { role: 'Data analyst', subject: 'conversations', does: 'Count customers with the same error today and this week', gets: 'the kept finding', makes: 'A result, and an alert if you want one', adds: '1 saved query' },
    ],
    terms: [['Statement export', '“Export” on /statements · conversations.topic = export', 'known']] },
  { text: 'How many conversations had no reason code last week?', match: /how many|reason code|last week/i, roles: ['Data analyst'], subject: 'conversations',
    why: 'One role is enough. This is a question about one dataset.' },
  { text: 'What changed on the store since the last release?', match: /changed|release|store/i, roles: ['UI tester'], subject: 'store',
    why: 'One role is enough. The UI tester compares the site with what it recorded before.' },
]

/** How the workspace has grown: what each role has learned and kept here, week by week. */
export const GROWTH = {
  weeks: [['wk 1', 6], ['wk 2', 19], ['wk 3', 41], ['wk 4', 77], ['wk 5', 118], ['now', 163]] as [string, number][],
  now: [
    ['Data analyst', 'data', [['Definitions', 14, 3], ['Saved queries', 11, 2], ['Workflows and alerts', 5, 1]]],
    ['UI tester', 'ai', [['Screens mapped', 12, 2], ['Flows', 6, 1], ['Kept tests', 44, 5]]],
    ['Process analyst', 'backend', [['Rules', 9, 1], ['Quoted claims', 38, 4], ['Processes mapped', 2, 0]]],
    ['Shared by all', 'neutral', [['Business terms', 17, 3], ['Jobs across roles', 3, 1], ['Apps', 1, 0]]],
  ] as [string, string, [string, number, number][]][],
  recent: [
    ['today 09:12', 'Data analyst', 'learned what “missing cents” means from priya’s correction', 'IVR responses'],
    ['yesterday', 'UI tester', 'mapped 2 new screens while walking the returns flow', 'Online store'],
    ['yesterday', 'Process analyst', 'kept the rule “refund over 500 needs a supervisor”', 'Billing processes'],
    ['2 Dec', 'Shared', 'linked “Refund amount” to its column, its screen field and its handbook phrase', 'project'],
  ] as [string, string, string, string][],
}

/** Sessions: the way in. A session is one request and what came of it; it can be picked up again later. */
export interface Session { id: string; title: string; when: string; group: 'Today' | 'Yesterday' | 'Earlier'; roles: RoleName[]; state: 'needs you' | 'running' | 'done' | 'draft'; note: string
  subject?: string; ask?: string; focus?: string; live?: boolean; cross?: number; at?: number; adds: string[] }
export const SESSIONS: Session[] = [
  { id: 'ses-refund', title: 'Refunds over 500: handbook, data and screen', when: '10:05', group: 'Today', roles: ['Process analyst', 'Data analyst', 'UI tester'], state: 'needs you', note: 'step 2 of 3 waits for you', cross: 0, at: 1, adds: ['Rule “refund over 500 needs a supervisor” · kept', '2 quoted claims from the handbook · kept'] },
  { id: 'ses-walk', title: 'Walk the returns flow and write tests', when: '09:40', group: 'Today', roles: ['UI tester'], state: 'running', note: 'step 6 of 9', subject: 'store', ask: 'Walk the returns flow and write tests for it', live: true, adds: ['2 new screens on the site map', '1 flow: Returns'] },
  { id: 'ses-prompt', title: 'Missing cents by prompt version', when: '09:12', group: 'Today', roles: ['Data analyst'], state: 'draft', note: 'answer · gone in 7 days unless kept', subject: 'ivr', ask: 'Break the missing cents down by prompt version', adds: [] },
  { id: 'ses-jon', title: 'Also send the missing cents alert to jon', when: '16:40', group: 'Yesterday', roles: ['Data analyst'], state: 'done', note: 'workflow changed', subject: 'ivr', focus: 'wf-cents', ask: 'Also send it to jon', adds: ['Workflow “Missing cents above 0.5%” · new version'] },
  { id: 'ses-promo', title: 'Why did the promo code test fail?', when: '08:30', group: 'Yesterday', roles: ['UI tester'], state: 'done', note: 'answered · not kept', subject: 'store', ask: 'Why did the promo code test fail?', adds: [] },
  { id: 'ses-export', title: 'Export does nothing on Statements', when: '2 Dec', group: 'Earlier', roles: ['UI tester', 'Data analyst'], state: 'done', note: '2 of 2 kept', cross: 1, at: 2, adds: ['Finding with steps and screenshot · kept', 'Saved query “Export errors by day” · kept'] },
  { id: 'ses-reason', title: 'Conversations with no reason code', when: '30 Nov', group: 'Earlier', roles: ['Data analyst'], state: 'done', note: 'kept as a saved query', subject: 'conversations', ask: 'How many conversations had no reason code last week?', adds: ['Saved query “Missing by week” · v4', 'Definition “missing reason code” · confirmed by bea'] },
]
