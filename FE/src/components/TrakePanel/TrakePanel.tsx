import { useState } from 'react'
import { ApiError, errorText } from '../../api/client'
import { describeReceipt, submitApi } from '../../api/dres'
import { useDres } from '../../context/dresContext'
import { useTaskMode } from '../../context/taskModeContext'
import { useTrake } from '../../context/trakeContext'
import { formatTime } from '../../utils/formatTime'
import DresGate from '../DresLogin/DresGate'
import './TrakePanel.css'

type SubmitStatus = { ok: boolean; text: string; key: string }

function TrakePanel() {
    const { evaluationId, handleSessionExpired } = useDres()
    const { mode } = useTaskMode()
    const { frames, removeFrame, clearFrames } = useTrake()
    const [isOpen, setIsOpen] = useState(true)
    const [confirmText, setConfirmText] = useState('')
    const [isSending, setIsSending] = useState(false)
    const [status, setStatus] = useState<SubmitStatus | null>(null)

    if (mode !== 'trake' || frames.length === 0) return null

    const videoId = frames[0].videoId
    const frameIds = frames.map((frame) => frame.frameId)
    const preview = `TR-${videoId}-${frameIds.join(',')}`
    const sendKey = `${evaluationId} ${preview}`
    const isConfirming = confirmText === sendKey
    const isSent = status?.ok === true && status.key === sendKey

    async function handleSubmit() {
        if (!isConfirming) {
            setConfirmText(sendKey)
            return
        }
        if (!evaluationId) return

        setIsSending(true)
        setStatus(null)
        try {
            const receipt = await submitApi({ mode: 'trake', evaluationId, videoId, frameIds })
            setStatus({ ok: true, text: describeReceipt(receipt), key: sendKey })
        } catch (reason) {
            if (reason instanceof ApiError && reason.status === 401) handleSessionExpired()
            setStatus({ ok: false, text: errorText(reason), key: sendKey })
        } finally {
            setIsSending(false)
            setConfirmText('')
        }
    }

    function getSubmitLabel() {
        if (isSending) return 'Đang nộp...'
        if (isSent) return '✓ Đã nộp'
        if (isConfirming) return 'Bấm lần nữa để xác nhận'
        return 'Nộp TRAKE'
    }

    return (
        <aside className="trake-panel">
            <button type="button" className="trake-title" onClick={() => setIsOpen(!isOpen)}>
                <span>TRAKE ({frames.length} mốc)</span>
                <span>{isOpen ? '▼' : '▲'}</span>
            </button>

            {isOpen && (
                <div className="trake-body">
                    <p>Video: {videoId}</p>

                    <ol className="trake-list">
                        {frames.map((frame) => (
                            <li key={frame.frameId}>
                                <span>
                                    Frame {frame.frameId} · {formatTime(frame.timeMs)}
                                </span>
                                <button type="button" onClick={() => removeFrame(frame.frameId)}>
                                    ✕
                                </button>
                            </li>
                        ))}
                    </ol>

                    <code>{preview}</code>

                    {status && (
                        <p className={status.ok ? 'trake-result ok' : 'trake-result error'}>{status.text}</p>
                    )}

                    <div className="trake-actions">
                        <button type="button" onClick={clearFrames}>
                            Xóa chuỗi
                        </button>
                        <DresGate>
                            <button
                                type="button"
                                className="trake-submit"
                                disabled={isSent || isSending}
                                onClick={handleSubmit}
                            >
                                {getSubmitLabel()}
                            </button>
                        </DresGate>
                    </div>
                </div>
            )}
        </aside>
    )
}

export default TrakePanel
