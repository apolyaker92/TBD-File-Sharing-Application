const bridge = new Promise((resolve) => {
  if (window.pywebview?.api?.get_device) return resolve(window.pywebview.api)
  window.addEventListener('pywebviewready', () => resolve(window.pywebview.api), { once: true })
  setTimeout(() => {
    if (!window.pywebview) resolve(null)
  }, 1500)
})

export async function call(name, ...args) {
  const api = await bridge
  if (!api) throw new Error('Not running inside the PunchDrop app')
  return api[name](...args)
}

export function onBackendEvent(handler) {
  const listener = (e) => handler(e.detail)
  window.addEventListener('punchdrop', listener)
  return () => window.removeEventListener('punchdrop', listener)
}
