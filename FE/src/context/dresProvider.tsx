import { useState } from 'react'
import type { ReactNode } from 'react'
import { DresContext } from './dresContext'
import type { DresContextValue } from './dresContext'

type DresProviderProps = {
    children: ReactNode
}

function DresProvider({ children }: DresProviderProps) {
    const [username, setUsername] = useState<string | null>(null)
    const [evaluationId, setEvaluationId] = useState<string | null>(null)
    const [isLoginOpen, setIsLoginOpen] = useState(false)

    const value: DresContextValue = {
        username,
        evaluationId,
        isLoginOpen,
        login: setUsername,
        logout: () => {
            setUsername(null)
            setEvaluationId(null)
        },
        selectEvaluation: setEvaluationId,
        openLogin: () => setIsLoginOpen(true),
        closeLogin: () => setIsLoginOpen(false),
    }

    return <DresContext value={value}>{children}</DresContext>
}

export default DresProvider
