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

// Elements with their own color transitions would otherwise keep fading after the crossfade ends.
function applyThemeInstantly(theme: Theme) {
    const pause = document.createElement('style')
    pause.textContent = '*, *::before, *::after { transition: none !important; }'
    document.head.appendChild(pause)
    applyTheme(theme)
    void document.body.offsetHeight
    pause.remove()
}

export function saveTheme(theme: Theme) {
    storage()?.setItem(STORAGE_KEY, theme)
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (!document.startViewTransition || reduceMotion) {
        applyThemeInstantly(theme)
        return
    }
    document.startViewTransition(() => applyThemeInstantly(theme))
}
