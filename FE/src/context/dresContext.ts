import { createContext, useContext } from 'react'

export type DresContextValue = {
    username: string | null
    evaluationId: string | null
    isLoginOpen: boolean
    login: (username: string) => void
    logout: () => void
    selectEvaluation: (evaluationId: string) => void
    openLogin: () => void
    closeLogin: () => void
}

export const DresContext = createContext<DresContextValue | null>(null)

export function useDres() {
    const value = useContext(DresContext)
    if (!value) throw new Error('useDres phải được dùng bên trong DresProvider')
    return value
}
