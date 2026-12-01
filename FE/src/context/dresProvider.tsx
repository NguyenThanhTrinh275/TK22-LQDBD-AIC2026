import { useCallback, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import {
    getCurrentTaskApi,
    getDresSessionApi,
    getEvaluationsApi,
    logoutApi,
    selectEvaluationApi,
} from '../api/dres'
import type { DresSessionInfo, DresTask, Evaluation } from '../types/dres'
import { DresContext } from './dresContext'
import type { DresContextValue } from './dresContext'

type DresProviderProps = {
    children: ReactNode
}

function DresProvider({ children }: DresProviderProps) {
    const [username, setUsername] = useState<string | null>(null)
    const [evaluations, setEvaluations] = useState<Evaluation[]>([])
    const [evaluationId, setEvaluationId] = useState<string | null>(null)
    const [defaultUsername, setDefaultUsername] = useState('team_197')
    const [currentTask, setCurrentTask] = useState<DresTask | null>(null)
    const [isLoginOpen, setIsLoginOpen] = useState(false)
    const [isChecking, setIsChecking] = useState(true)

    const clear = useCallback(() => {
        setUsername(null)
        setEvaluations([])
        setEvaluationId(null)
        setCurrentTask(null)
    }, [])

    const applySession = useCallback(
        (session: DresSessionInfo) => {
            setDefaultUsername(session.defaultUsername)
            if (!session.connected) {
                clear()
                return
            }
            setUsername(session.user?.username ?? session.defaultUsername)
            setEvaluations(session.evaluations ?? [])
            setEvaluationId(session.selectedEvaluationId ?? null)
        },
        [clear],
    )

    // Mở trang: hỏi BE đã có phiên DRES chưa (BE tự đăng nhập nếu .env có mật khẩu)
    useEffect(() => {
        getDresSessionApi()
            .then(applySession)
            .catch(() => clear())
            .finally(() => setIsChecking(false))
    }, [applySession, clear])

    // Đổi evaluation -> lấy task đang chạy
    const refreshTask = useCallback(async () => {
        if (!evaluationId) {
            setCurrentTask(null)
            return
        }
        try {
            setCurrentTask(await getCurrentTaskApi(evaluationId))
        } catch {
            setCurrentTask(null)
        }
    }, [evaluationId])

    useEffect(() => {
        // eslint-disable-next-line react-hooks/set-state-in-effect
        refreshTask()
    }, [refreshTask])

    const value: DresContextValue = {
        username,
        evaluations,
        evaluationId,
        defaultUsername,
        currentTask,
        isLoginOpen,
        isChecking,
        applySession,
        logout: async () => {
            try {
                await logoutApi()
            } finally {
                clear()
            }
        },
        refreshEvaluations: async () => {
            const data = await getEvaluationsApi()
            setEvaluations(data.evaluations)
            setEvaluationId(data.selectedEvaluationId)
        },
        selectEvaluation: async (id: string) => {
            await selectEvaluationApi(id)
            setEvaluationId(id)
        },
        refreshTask,
        handleSessionExpired: () => {
            clear()
            setIsLoginOpen(true)
        },
        openLogin: () => setIsLoginOpen(true),
        closeLogin: () => setIsLoginOpen(false),
    }

    return <DresContext value={value}>{children}</DresContext>
}

export default DresProvider
