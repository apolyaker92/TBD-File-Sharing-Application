import type { BackendApi, BackendEvent } from './api.generated'

// Types shared with Python are generated from src/punchdrop/models.py.
export type * from './api.generated'

declare global {
    interface Window {
        pywebview?: { api: BackendApi }
    }
    interface WindowEventMap {
        punchdrop: CustomEvent<BackendEvent>
    }
}

const bridge = new Promise<BackendApi | null>((resolve) => {
    if (window.pywebview?.api?.get_device) return resolve(window.pywebview.api)
    window.addEventListener('pywebviewready', () => resolve(window.pywebview?.api ?? null), { once: true })
    setTimeout(() => {
        if (!window.pywebview) resolve(null)
    }, 1500)
})

export async function call<K extends keyof BackendApi>(
    name: K,
    ...args: Parameters<BackendApi[K]>
): Promise<Awaited<ReturnType<BackendApi[K]>>> {
    const api = await bridge
    if (!api) throw new Error('Not running inside the PunchDrop app')
    const method = api[name] as (...a: Parameters<BackendApi[K]>) => Promise<Awaited<ReturnType<BackendApi[K]>>>
    return method.apply(api, args)
}

export function onBackendEvent(handler: (event: BackendEvent) => void): () => void {
    const listener = (e: CustomEvent<BackendEvent>) => handler(e.detail)
    window.addEventListener('punchdrop', listener)
    return () => window.removeEventListener('punchdrop', listener)
}
