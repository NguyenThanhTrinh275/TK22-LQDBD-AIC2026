import { useState } from 'react'
import type { ReactNode } from 'react'
import type { TaskMode } from '../types/submission'
import { TaskModeContext } from './taskModeContext'

type TaskModeProviderProps = {
    children: ReactNode
}

function TaskModeProvider({ children }: TaskModeProviderProps) {
    const [mode, setMode] = useState<TaskMode>('kis')

    return <TaskModeContext value={{ mode, setMode }}>{children}</TaskModeContext>
}

export default TaskModeProvider