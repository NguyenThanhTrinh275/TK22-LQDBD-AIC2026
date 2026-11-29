import { useState } from 'react'
import type { SubmitEvent } from 'react'
import { useDres } from '../../context/dresContext'
import { mockDefaultLogin, mockDresLogin } from '../../utils/mockDresLogin'
import EvaluationList from './EvaluationList'
import './DresLogin.css'

type DresLoginModalProps = {
    onClose: () => void
}

function DresLoginModal({ onClose }: DresLoginModalProps) {
    const { username, login, logout } = useDres()
    const [inputName, setInputName] = useState('')
    const [password, setPassword] = useState('')
    const [isLoading, setIsLoading] = useState(false)
    const [error, setError] = useState('')

    async function runLogin(action: () => Promise<string>) {
        setIsLoading(true)
        setError('')

        try {
            const name = await action()
            login(name)
        } catch (reason) {
            setError(reason instanceof Error ? reason.message : 'Đăng nhập thất bại.')
        } finally {
            setPassword('')
            setIsLoading(false)
        }
    }

    function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
        event.preventDefault()
        runLogin(() => mockDresLogin(inputName, password))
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
                            onClick={() => runLogin(mockDefaultLogin)}
                        >
                            Đăng nhập mặc định (team_197)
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