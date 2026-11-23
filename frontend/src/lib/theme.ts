export type Theme = 'light' | 'dark'

const STORAGE_KEY = 'punchdrop-theme'

// pywebview's private mode has no localStorage at all, so treat storage as optional.
function storage(): Storage | null {
    try {
        return globalThis.localStorage ?? null
    } catch {
        return null
    }
}

export function getTheme(): Theme {
    const stored = storage()?.getItem(STORAGE_KEY)
    if (stored === 'light' || stored === 'dark') return stored
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export function applyTheme(theme: Theme) {
    document.documentElement.classList.toggle('dark', theme === 'dark')
}

export function saveTheme(theme: Theme) {
    storage()?.setItem(STORAGE_KEY, theme)
    applyTheme(theme)
}
