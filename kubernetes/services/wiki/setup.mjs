// Wiki.js stores these settings in PostgreSQL after first boot.
let cookie = ''
async function api(path, method = 'GET', body) {
  const response = await fetch(`http://wiki/_api${path}`, {
    method,
    headers: { cookie, ...(body && { 'Content-Type': 'application/json' }) },
    body: JSON.stringify(body),
    redirect: 'error',
    signal: AbortSignal.timeout(30000)
  })
  // Never log a request or response body. Both can contain credentials.
  if (!response.ok) throw new Error(`${method} ${path} failed (HTTP ${response.status})`)
  const session = response.headers.getSetCookie().find(value => value.startsWith('wikiSession='))
  if (session) cookie = session.split(';')[0]
  return response.json()
}

const site = await api('/sites/wiki.brwn.network')
const auth = `/sites/${site.id}/auth`
const strategies = await api(`${auth}/strategies`)
const local = strategies.find(s => s.activeStrategy.strategy.key === 'local')
await api(`${auth}/login`, 'PUT', {
  strategyId: local.id,
  username: 'admin@wiki.brwn.network',
  password: process.env.ADMIN_PASS
})

try {
  await api('/system/security', 'PUT', { trustProxy: true })
  await api('/system/metrics', 'PUT', {
    isEnabled: true,
    path: '/metrics',
    allowAnonymousPrivate: true,
    allowAnonymousExternal: false,
    includeRuntime: true,
    includeWiki: true
  })

  const path = '/authentication/strategies'
  const existing = (await api(path)).find(s => s.module === 'oidc' && s.displayName === 'Authentik')
  const strategy = {
    module: 'oidc',
    displayName: 'Authentik',
    isEnabled: true,
    registration: true,
    config: {
      issuer: 'https://auth.brwn.network/application/o/wiki/',
      clientId: 'wiki',
      clientSecret: process.env.CLIENT_SECRET,
      useDiscovery: true,
      requireVerifiedEmail: true
    }
  }
  // Reuse the callback UUID on retries and credential rotations.
  if (existing) await api(`${path}/${existing.id}`, 'PUT', strategy)
  const { id } = existing ?? await api(path, 'POST', strategy)
  const others = site.authStrategies.filter(s => s.id !== id)
  await api(`/sites/${site.id}`, 'PUT', {
    authStrategies: [
      { id, order: 0, isVisible: true },
      ...others.map((s, index) => ({ ...s, order: index + 1 }))
    ]
  })
} finally {
  await api(`${auth}/logout`, 'POST')
}
