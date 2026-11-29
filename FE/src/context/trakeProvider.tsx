import { useState } from 'react'
import type { ReactNode } from 'react'
import type { SubmitCandidate } from '../types/submission'
import { TrakeContext } from './trakeContext'

type TrakeProviderProps = {
    children: ReactNode
}

function TrakeProvider({ children }: TrakeProviderProps) {
    const [frames, setFrames] = useState<SubmitCandidate[]>([])

    function addFrame(frame: SubmitCandidate) {
        setFrames((current) => {
            const isOtherVideo = current.length > 0 && current[0].videoId !== frame.videoId
            const isDuplicate = current.some((item) => item.frameId === frame.frameId)
            if (isOtherVideo || isDuplicate) return current

            return [...current, frame].toSorted((a, b) => a.frameId - b.frameId)
        })
    }

    function removeFrame(frameId: number) {
        setFrames((current) => current.filter((item) => item.frameId !== frameId))
    }

    function clearFrames() {
        setFrames([])
    }

    return (
        <TrakeContext value={{ frames, addFrame, removeFrame, clearFrames }}>
            {children}
        </TrakeContext>
    )
}

export default TrakeProvider