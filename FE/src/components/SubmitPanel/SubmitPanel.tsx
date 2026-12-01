import { useState } from 'react'
import { ApiError, errorText } from '../../api/client'
import { describeReceipt, submitApi } from '../../api/dres'
import { useDres } from '../../context/dresContext'
import type { SubmitCandidate, SubmitMode } from '../../types/submission'
import { buildDresPayload } from '../../utils/buildDresPayload'
import DresGate from '../DresLogin/DresGate'
import './SubmitPanel.css'

type SubmitPanelProps = {
    mode: SubmitMode
    candidate: SubmitCandidate
    onCancel: () => void
}

type SubmitStatus = { ok: boolean; text: string; key: string }

function SubmitPanel({ mode, candidate, onCancel }: SubmitPanelProps) {
    const { evaluationId, handleSessionExpired } = useDres()
    const [answer, setAnswer] = useState('')
    const [isSending, setIsSending] = useState(false)
    const [status, setStatus] = useState<SubmitStatus | null>(null)

    const payload = JSON.stringify(buildDresPayload(mode, candidate, answer), null, 2)
    const sendKey = `${evaluationId} ${payload}`
    const isMissingAnswer = mode === 'qa' && answer.trim() === ''
    const isSent = status?.ok === true && status.key === sendKey

    async function handleConfirm() {
        if (!evaluationId) return
        setIsSending(true)
        setStatus(null)
        try {
            const receipt = await submitApi(
                mode === 'qa'
                    ? { mode, evaluationId, videoId: candidate.videoId, timeMs: candidate.timeMs, answer: answer.trim() }
                    : { mode, evaluationId, videoId: candidate.videoId, timeMs: candidate.timeMs },
            )
            setStatus({ ok: true, text: describeReceipt(receipt), key: sendKey })
        } catch (reason) {
            if (reason instanceof ApiError && reason.status === 401) handleSessionExpired()
            setStatus({ ok: false, text: errorText(reason), key: sendKey })
        } finally {
            setIsSending(false)
        }
    }

    return (
        <div className="submit-panel">
            <h3>
                Nộp {mode === 'qa' ? 'Q&A' : 'KIS'}: {candidate.videoId} · frame{' '}
                {candidate.frameId} · {candidate.timeMs} ms
            </h3>

            {mode === 'qa' && (
                <label>
                    Câu trả lời
                    <input
                        type="text"
                        value={answer}
                        placeholder="Ví dụ: màu đỏ"
                        onChange={(event) => setAnswer(event.target.value)}
                    />
                </label>
            )}

            <pre>{payload}</pre>

            <p className="submit-warning">Nộp sai bị trừ điểm. Hãy kiểm tra kỹ trước khi xác nhận.</p>

            {status && <p className={status.ok ? 'submit-result ok' : 'submit-result error'}>{status.text}</p>}

            <div className="submit-actions">
                <button type="button" onClick={onCancel}>
                    Hủy
                </button>
                <DresGate>
                    <button
                        type="button"
                        className="submit-confirm"
                        disabled={isMissingAnswer || isSent || isSending}
                        onClick={handleConfirm}
                    >
                        {isSending ? 'Đang nộp...' : isSent ? '✓ Đã nộp' : 'Xác nhận nộp'}
                    </button>
                </DresGate>
            </div>
        </div>
    )
}

export default SubmitPanel
