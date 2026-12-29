import { createContext, useContext } from 'react'

export type Theme = 'light' | 'dark'

export type ThemeState = { theme: Theme; setTheme: (theme: Theme) => void }

// Without a provider (e.g. in the tests of a single component) the theme is light.
export const ThemeContext = createContext<ThemeState>({ theme: 'light', setTheme: () => undefined })

export const useTheme = () => useContext(ThemeContext)
