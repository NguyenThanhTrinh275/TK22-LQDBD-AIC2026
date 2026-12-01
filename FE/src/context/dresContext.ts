import { createContext, useContext } from 'react'
import type { DresSessionInfo, DresTask, Evaluation } from '../types/dres'

export type DresContextValue = {
    username: string | null
    evaluations: Evaluation[]
    evaluationId: string | null
    defaultUsername: string
    currentTask: DresTask | null
    isLoginOpen: boolean
    isChecking: boolean
    applySession: (session: DresSessionInfo) => void
    logout: () => Promise<void>
    refreshEvaluations: () => Promise<void>
    selectEvaluation: (evaluationId: string) => Promise<void>
    refreshTask: () => Promise<void>
    // BE báo 401 (phiên hết hạn) -> xoá trạng thái đăng nhập ở FE
    handleSessionExpired: () => void
    openLogin: () => void
    closeLogin: () => void
}

export const DresContext = createContext<DresContextValue | null>(null)

export function useDres() {
    const value = useContext(DresContext)
    if (!value) throw new Error('useDres phải được dùng bên trong DresProvider')
    return value
}
