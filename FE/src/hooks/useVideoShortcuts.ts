import { useEffect } from 'react'
import type { RefObject } from 'react'

export function useVideoShortcuts(
    videoRef: RefObject<HTMLVideoElement | null>,
    fps: number,
    onClose: () => void,
) {
    useEffect(() => {
        function handleKeyDown(event: KeyboardEvent) {
            if (event.key === 'Escape') {
                onClose()
                return
            }

            const target = event.target
            if (target instanceof HTMLInputElement || target instanceof HTMLSelectElement) return

            const video = videoRef.current
            if (!video) return

            const isSpace = event.code === 'Space'
            const isArrow = event.key === 'ArrowLeft' || event.key === 'ArrowRight'
            if (!isSpace && !isArrow) return

            event.preventDefault()
            event.stopPropagation()

            if (isSpace) {
                if (video.paused) video.play()
                else video.pause()
                return
            }

            const direction = event.key === 'ArrowRight' ? 1 : -1

            if (video.paused) {
                const step = event.shiftKey ? 5 : 1
                const frame = Math.round(video.currentTime * fps) + direction * step
                video.currentTime = Math.max(0, frame / fps + 0.0001)
            } else {
                const seconds = event.shiftKey ? 2 : 0.5
                video.currentTime = Math.max(0, video.currentTime + direction * seconds)
            }
        }

        window.addEventListener('keydown', handleKeyDown, true)
        return () => window.removeEventListener('keydown', handleKeyDown, true)
    }, [videoRef, fps, onClose])
}