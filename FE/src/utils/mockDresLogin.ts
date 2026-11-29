function wait(milliseconds: number) {
    return new Promise((resolve) => setTimeout(resolve, milliseconds))
}

export async function mockDefaultLogin() {
    await wait(800)
    return 'team_197'
}

export async function mockDresLogin(username: string, password: string) {
    await wait(800)

    if (username.trim() === '' || password.length < 4) {
        throw new Error('Đăng nhập thất bại (giả lập: cần có tên và mật khẩu từ 4 ký tự).')
    }

    return username.trim()
}