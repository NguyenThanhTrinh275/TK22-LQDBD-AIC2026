import { useState } from 'react'
import type { SubmitEvent } from 'react'
import { errorText } from '../../api/client'
import { loginApi, loginDefaultApi } from '../../api/dres'
import { useDres } from '../../context/dresContext'
import type { DresSessionInfo } from '../../types/dres'
import EvaluationList from './EvaluationList'
import './DresLogin.css'

type DresLoginModalProps = {
    onClose: () => void
}

function DresLoginModal({ onClose }: DresLoginModalProps) {
    const { username, defaultUsername, currentTask, applySession, logout } = useDres()
    const [inputName, setInputName] = useState('')
    const [password, setPassword] = useState('')
    const [isLoading, setIsLoading] = useState(false)
    const [error, setError] = useState('')

    async function runLogin(action: () => Promise<DresSessionInfo>) {
        setIsLoading(true)
        setError('')

        try {
            applySession(await action())
        } catch (reason) {
            setError(errorText(reason))
        } finally {
            setPassword('')
            setIsLoading(false)
        }
    }

    function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
        event.preventDefault()
        runLogin(() => loginApi(inputName, password))
    }

    return (
        <div className="dres-backdrop" onClick={onClose}>
            <div className="dres-box" onClick={(event) => event.stopPropagation()}>
                <div className="dres-box-header">
                    <h2>Kết nối DRES</h2>
                    <button type="button" onClick={onClose}>
                        ✕
                    </button>
                </div>

                {username ? (
                    <>
                        <p>
                            Đã đăng nhập: <strong>{username}</strong>
                        </p>
                        {currentTask?.name && (
                            <p className="dres-task">
                                Task đang chạy: <strong>{currentTask.name}</strong>
                            </p>
                        )}
                        <EvaluationList onSelected={onClose} />
                        <button type="button" onClick={logout}>
                            Đăng xuất
                        </button>
                    </>
                ) : (
                    <>
                        <button
                            type="button"
                            className="dres-primary"
                            disabled={isLoading}
                            onClick={() => runLogin(loginDefaultApi)}
                        >
                            Đăng nhập mặc định ({defaultUsername})
                        </button>

                        <p className="dres-divider">hoặc dùng tài khoản khác</p>

                        <form className="dres-form" onSubmit={handleSubmit}>
                            <input
                                type="text"
                                value={inputName}
                                placeholder="Tên đăng nhập"
                                autoComplete="username"
                                onChange={(event) => setInputName(event.target.value)}
                            />
                            <input
                                type="password"
                                value={password}
                                placeholder="Mật khẩu"
                                autoComplete="current-password"
                                onChange={(event) => setPassword(event.target.value)}
                            />
                            <button type="submit" disabled={isLoading}>
                                Đăng nhập tài khoản này
                            </button>
                        </form>
                    </>
                )}

                {isLoading && <p>Đang đăng nhập...</p>}
                {error && <p className="dres-error">{error}</p>}
            </div>
        </div>
    )
}

export default DresLoginModal
