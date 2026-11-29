import type { ReactNode } from 'react'
import { useDres } from '../../context/dresContext'
import './DresLogin.css'

type DresGateProps = {
    children: ReactNode
}

function DresGate({ children }: DresGateProps) {
    const { username, evaluationId, openLogin } = useDres()

    if (evaluationId) return children

    return (
        <button type="button" className="dres-gate" onClick={openLogin}>
            {username ? 'Chọn evaluation để nộp' : 'Đăng nhập DRES để nộp'}
        </button>
    )
}

export default DresGate
