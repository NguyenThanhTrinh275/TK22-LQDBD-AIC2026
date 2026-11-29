import { createContext, useContext } from 'react'
import type { TaskMode } from '../types/submission'

export type TaskModeContextValue = {
    mode: TaskMode
    setMode: (mode: TaskMode) => void
}

export const TaskModeContext = createContext<TaskModeContextValue | null>(null)

export function useTaskMode() {
    const value = useContext(TaskModeContext)
    if (!value) throw new Error('useTaskMode phải được dùng bên trong TaskModeProvider')
    return value
}