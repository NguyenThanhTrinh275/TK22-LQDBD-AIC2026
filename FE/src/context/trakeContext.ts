import { createContext, useContext } from 'react'
import type { SubmitCandidate } from '../types/submission'

export type TrakeContextValue = {
    frames: SubmitCandidate[]
    addFrame: (frame: SubmitCandidate) => void
    removeFrame: (frameId: number) => void
    clearFrames: () => void
}

export const TrakeContext = createContext<TrakeContextValue | null>(null)

export function useTrake() {
    const value = useContext(TrakeContext)
    if (!value) throw new Error('useTrake phải được dùng bên trong TrakeProvider')
    return value
}